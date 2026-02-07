"""
ShadowSecurity — Generic AI-Powered Deception Reverse Proxy.

Sits between a frontend and any upstream API. Detects attackers via threat
scoring, then intercepts responses with AI-generated shadow data.

Frontend:5173 → ShadowProxy:8000 → UpstreamAPI:8001
"""

import os
import json
import hashlib
import re
import time
from datetime import datetime, timezone
from uuid import uuid4

import httpx
import socketio
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

UPSTREAM_URL = os.getenv("UPSTREAM_URL", "http://localhost:8001")
UPSTREAM_AUTH_USERNAME = os.getenv("UPSTREAM_AUTH_USERNAME", "bar")
UPSTREAM_AUTH_PASSWORD = os.getenv("UPSTREAM_AUTH_PASSWORD", "1234")
BOOTSTRAP_ENDPOINTS = os.getenv(
    "BOOTSTRAP_ENDPOINTS",
    "/api/bank/profile,/api/bank/balance,/api/bank/transactions,/api/bank/accounts,/api/bank/cards",
).split(",")
PROXY_PREFIX = os.getenv("PROXY_PREFIX", "/api/")

# Maps upstream path suffixes → shadow profile keys
SHADOW_RESPONSE_MAP = {
    "auth/login": "_login",
    "bank/profile": "profile",
    "bank/balance": "balance",
    "bank/transactions": "transactions",
    "bank/accounts": "accounts",
    "bank/cards": "cards",
    "bank/transfer": "_transfer",
}

# ---------------------------------------------------------------------------
# Memory-based fallback store (works without Redis)
# ---------------------------------------------------------------------------

class MemoryStore:
    """Dict-based store that mimics async Redis methods so the app works
    without a running Redis instance."""

    def __init__(self):
        self._data: dict[str, str] = {}
        self._expiry: dict[str, float] = {}

    def _evict(self, key: str):
        if key in self._expiry and time.time() > self._expiry[key]:
            self._data.pop(key, None)
            self._expiry.pop(key, None)

    async def get(self, key: str):
        self._evict(key)
        val = self._data.get(key)
        if isinstance(val, bytes):
            return val
        return val.encode() if val is not None else None

    async def set(self, key: str, value, ex=None):
        self._data[key] = str(value)
        if ex:
            self._expiry[key] = time.time() + ex

    async def setex(self, key: str, ttl: int, value):
        self._data[key] = str(value)
        self._expiry[key] = time.time() + ttl

    async def incr(self, key: str):
        self._evict(key)
        val = int(self._data.get(key, 0)) + 1
        self._data[key] = str(val)
        return val

    async def expire(self, key: str, ttl: int):
        self._expiry[key] = time.time() + ttl

    async def keys(self, pattern: str):
        prefix = pattern.replace("*", "")
        now = time.time()
        results = []
        for k in list(self._data.keys()):
            if k in self._expiry and now > self._expiry[k]:
                self._data.pop(k, None)
                self._expiry.pop(k, None)
                continue
            if k.startswith(prefix):
                results.append(k.encode())
        return results

    async def delete(self, key: str):
        self._data.pop(key, None)
        self._expiry.pop(key, None)


# ---------------------------------------------------------------------------
# Redis / MemoryStore initialisation
# ---------------------------------------------------------------------------

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

_real_redis = None
try:
    import redis.asyncio as aioredis
    _real_redis = aioredis.from_url(REDIS_URL, decode_responses=False)
except Exception:
    pass

_memory_store = MemoryStore()


class RedisWithFallback:
    """Tries real Redis first; on any connection error falls back to MemoryStore."""

    def __init__(self):
        self._use_memory = _real_redis is None
        if self._use_memory:
            print("[ShadowSecurity] Redis unavailable — using in-memory store")

    def _backend(self):
        return _memory_store if self._use_memory else _real_redis

    async def _call(self, method: str, *args, **kwargs):
        if self._use_memory:
            return await getattr(_memory_store, method)(*args, **kwargs)
        try:
            return await getattr(_real_redis, method)(*args, **kwargs)
        except Exception:
            if not self._use_memory:
                self._use_memory = True
                print("[ShadowSecurity] Redis connection failed — switching to in-memory store")
            return await getattr(_memory_store, method)(*args, **kwargs)

    async def get(self, key):
        return await self._call("get", key)

    async def set(self, key, value, ex=None):
        return await self._call("set", key, value, ex=ex)

    async def setex(self, key, ttl, value):
        return await self._call("setex", key, ttl, value)

    async def incr(self, key):
        return await self._call("incr", key)

    async def expire(self, key, ttl):
        return await self._call("expire", key, ttl)

    async def keys(self, pattern):
        return await self._call("keys", pattern)

    async def delete(self, key):
        return await self._call("delete", key)


redis_store = RedisWithFallback()

# ---------------------------------------------------------------------------
# OpenAI client
# ---------------------------------------------------------------------------

openai_client = None
OPENAI_KEY = os.getenv("OPENAI_API_KEY", "")
if OPENAI_KEY and not OPENAI_KEY.startswith("sk-..."):
    try:
        from openai import AsyncOpenAI
        openai_client = AsyncOpenAI(api_key=OPENAI_KEY)
        print("[ShadowSecurity] OpenAI client initialised")
    except Exception as exc:
        print(f"[ShadowSecurity] OpenAI init failed: {exc}")

# ---------------------------------------------------------------------------
# FastAPI + Socket.IO
# ---------------------------------------------------------------------------

app = FastAPI(title="ShadowSecurity Proxy")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")

# Shared httpx client — created/closed with app lifecycle
http_client: httpx.AsyncClient | None = None


@app.on_event("startup")
async def startup():
    global http_client
    http_client = httpx.AsyncClient(base_url=UPSTREAM_URL, timeout=10.0)
    print(f"[ShadowSecurity] Proxy ready — upstream: {UPSTREAM_URL}")


@app.on_event("shutdown")
async def shutdown():
    global http_client
    if http_client:
        await http_client.aclose()


# ---------------------------------------------------------------------------
# Faker-based fallback profile generation
# ---------------------------------------------------------------------------

def _faker_fallback_profile() -> dict:
    from faker import Faker
    fake = Faker("he_IL")

    name = fake.name()
    last4 = fake.numerify("####")
    checking_bal = round(fake.pyfloat(min_value=5000, max_value=150000, right_digits=2), 2)
    savings_bal = round(fake.pyfloat(min_value=10000, max_value=300000, right_digits=2), 2)

    merchants = [
        "Rami Levy", "Castro", "Aroma TLV", "Wolt", "Shufersal Online",
        "Fox Home", "IKEA Rishon", "Golda Ice Cream", "Yellow (Taxi)",
        "Super-Pharm", "HOT Mobile", "Partner", "Cellcom", "Rav Kav Reload",
        "Cafe Joe", "Arcaffe", "Monday.com Subscription", "Spotify IL",
        "Netflix", "Apple.com", "Amazon.co.il", "KSP", "Bug Multistore",
    ]

    txns = []
    for i in range(1, 16):
        is_credit = fake.boolean(chance_of_getting_true=25)
        amt = round(fake.pyfloat(min_value=50, max_value=20000, right_digits=2), 2)
        if is_credit:
            desc = fake.random_element(["Salary - " + fake.company(), "Transfer In", "Refund - " + fake.random_element(merchants)])
        else:
            desc = fake.random_element(merchants)
            amt = -amt
        txns.append({
            "id": f"TXN-S{i:03d}",
            "date": fake.date_between(start_date="-30d", end_date="today").isoformat(),
            "description": desc,
            "amount": amt,
            "type": "credit" if is_credit else "debit",
            "status": "completed",
        })

    return {
        "profile": {
            "user_id": f"USR-{fake.numerify('####')}",
            "name": name,
            "email": fake.email(),
            "phone": f"+972-5{fake.numerify('#')}-{fake.numerify('###')}-{fake.numerify('####')}",
            "account_number": f"****-****-****-{last4}",
        },
        "balance": {
            "amount": checking_bal,
            "currency": "ILS",
            "last_updated": datetime.now(timezone.utc).isoformat(),
        },
        "accounts": [
            {"type": "checking", "balance": checking_bal, "account_id": f"ACC-{last4}"},
            {"type": "savings", "balance": savings_bal, "account_id": f"ACC-{fake.numerify('####')}"},
        ],
        "transactions": sorted(txns, key=lambda t: t["date"], reverse=True),
        "cards": [
            {"last_four": last4, "type": fake.random_element(["Visa", "Mastercard", "Isracard"]), "expiry": f"{fake.random_int(1,12):02d}/{fake.random_int(26,30)}", "status": "active"},
        ],
    }


# ---------------------------------------------------------------------------
# AI Shadow Engine
# ---------------------------------------------------------------------------

SHADOW_PROMPT = """You are a deception engine for a cybersecurity honeypot system.
Given this REAL bank profile data, generate a COMPLETELY DIFFERENT but equally realistic fake version.
The fake data must:
- Have a different person's name (Israeli name), different email, different phone
- Have a different account number (masked format ****-****-****-XXXX)
- Have a realistic but different balance (between 5,000 and 150,000 ILS)
- Have 15 realistic fake transactions (mix of credits and debits, Israeli merchants like Rami Levy, Castro, Aroma, Wolt, etc.)
- Have different card details
- Maintain the EXACT same JSON structure as the input

Return ONLY valid JSON, no explanation.

Real data to base the fake on:
{real_data_json}"""


async def _fetch_real_data_from_upstream() -> dict:
    """Fetch real data from upstream by calling bootstrap endpoints."""
    real_data = {}

    # First, authenticate to get a token
    login_resp = await http_client.post(
        "/api/auth/login",
        json={"username": UPSTREAM_AUTH_USERNAME, "password": UPSTREAM_AUTH_PASSWORD},
    )

    # Map endpoint paths to profile keys
    endpoint_key_map = {}
    for ep in BOOTSTRAP_ENDPOINTS:
        # "/api/bank/profile" → "profile"
        suffix = ep.strip().lstrip("/").removeprefix("api/")
        for map_suffix, key in SHADOW_RESPONSE_MAP.items():
            if suffix == map_suffix and not key.startswith("_"):
                endpoint_key_map[ep.strip()] = key
                break

    for ep, key in endpoint_key_map.items():
        try:
            resp = await http_client.get(ep)
            if resp.status_code == 200:
                real_data[key] = resp.json()
        except Exception as exc:
            print(f"[ShadowEngine] Failed to fetch {ep}: {exc}")

    return real_data


async def generate_shadow_profile(session_id: str) -> dict:
    cache_key = f"shadow:profile:{session_id}"

    cached = await redis_store.get(cache_key)
    if cached:
        try:
            return json.loads(cached)
        except (json.JSONDecodeError, TypeError):
            pass

    profile = None

    # Fetch real data shape from upstream for AI prompt
    real_data = await _fetch_real_data_from_upstream()

    # Try OpenAI first
    if openai_client and real_data:
        try:
            prompt = SHADOW_PROMPT.format(real_data_json=json.dumps(real_data, indent=2))
            response = await openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.9,
                max_tokens=2000,
            )
            raw = response.choices[0].message.content.strip()
            if raw.startswith("```"):
                raw = re.sub(r"^```(?:json)?\s*", "", raw)
                raw = re.sub(r"\s*```$", "", raw)
            profile = json.loads(raw)
            print(f"[ShadowEngine] AI-generated profile for session {session_id[:12]}")
        except Exception as exc:
            print(f"[ShadowEngine] OpenAI failed, using Faker fallback: {exc}")

    # Faker fallback
    if profile is None:
        profile = _faker_fallback_profile()
        print(f"[ShadowEngine] Faker-generated profile for session {session_id[:12]}")

    # Cache with 1hr TTL
    await redis_store.set(cache_key, json.dumps(profile), ex=3600)
    return profile


# ---------------------------------------------------------------------------
# Request logging (in-memory, capped)
# ---------------------------------------------------------------------------

request_logs: list[dict] = []
MAX_LOGS = 500

counters = {"total": 0, "legit": 0, "shadow": 0, "by_stage": {"real": 0, "monitor": 0, "challenge": 0, "shadow": 0}}


def add_log(entry: dict):
    request_logs.insert(0, entry)
    if len(request_logs) > MAX_LOGS:
        request_logs.pop()


# ---------------------------------------------------------------------------
# Detection signals
# ---------------------------------------------------------------------------

HONEYTOKENS = {"ssn_backup", "hidden_field", "debug_token", "_shadow_trap"}
FORM_HONEYPOTS = {"website"}  # Hidden form fields — if filled, it's a bot

# Automation frameworks only — developer tools (curl, postman, etc.) are NOT bots
BOT_PATTERNS = re.compile(
    r"(scrapy|bot|spider|headless|selenium|playwright|phantom|puppeteer)",
    re.IGNORECASE,
)
# Developer tools — passive signal only (not suspicious alone)
DEV_TOOL_PATTERNS = re.compile(
    r"(python-requests|python-urllib|curl/|wget/|go-http|node-fetch|axios|postman|insomnia|httpie)",
    re.IGNORECASE,
)
INJECTION_PATTERNS = [
    r"\.\./", r"<script", r"DROP\s+TABLE", r"UNION\s+SELECT",
    r"'\s*OR\s*'1'\s*=\s*'1", r";\s*--", r"<iframe", r"javascript:",
]

STAGE_THRESHOLDS = {"real": 0, "monitor": 25, "challenge": 50, "shadow": 75}
SCORE_DECAY_PER_MINUTE = 2
SCORE_MAX = 100


# ---------------------------------------------------------------------------
# Tiered Detection — Passive (max 15 total, only counted with active/definitive)
# ---------------------------------------------------------------------------

def detect_passive_signals(request: Request) -> list[tuple[int, dict]]:
    """Return list of (points, signal_dict) for passive indicators."""
    results = []
    if not request.cookies:
        results.append((5, {"type": "no_cookies", "tier": "passive", "detail": "Request has zero cookies"}))
    if not request.cookies.get("_fp"):
        results.append((5, {"type": "no_fp_cookie", "tier": "passive", "detail": "Missing _fp fingerprint cookie"}))
    if request.method == "GET" and not request.headers.get("referer"):
        results.append((3, {"type": "no_referer", "tier": "passive", "detail": "GET request without Referer header"}))
    if request.method == "POST" and not request.headers.get("content-type"):
        results.append((2, {"type": "no_content_type_post", "tier": "passive", "detail": "POST without Content-Type"}))
    ua = request.headers.get("user-agent", "")
    if DEV_TOOL_PATTERNS.search(ua):
        results.append((3, {"type": "dev_tool_ua", "tier": "passive", "detail": f"Developer tool UA: {ua[:60]}"}))
    return results


# ---------------------------------------------------------------------------
# Tiered Detection — Active (20-30 pts each)
# ---------------------------------------------------------------------------

def detect_bot_ua(request: Request) -> tuple[int, dict | None]:
    """Detect automation framework UAs (NOT developer tools)."""
    ua = request.headers.get("user-agent", "")
    if BOT_PATTERNS.search(ua):
        return 25, {"type": "bot_ua", "tier": "active", "detail": f"Automation UA: {ua[:60]}"}
    return 0, None


async def detect_rate_limit(session_id: str) -> tuple[int, dict | None]:
    """>20 requests in 10s window."""
    rate_key = f"rate:{session_id}"
    try:
        count = await redis_store.incr(rate_key)
        if count == 1:
            await redis_store.expire(rate_key, 10)
        if count > 20:
            return 25, {"type": "rate_limit", "tier": "active", "detail": f"{count} requests in 10s window"}
    except Exception:
        pass
    return 0, None


def detect_injection(request: Request, body_bytes: bytes) -> tuple[int, dict | None]:
    """Check URL + body for injection patterns."""
    url_str = str(request.url)
    body_str = ""
    try:
        if body_bytes:
            body_str = body_bytes.decode("utf-8", errors="ignore")
    except Exception:
        pass
    check_str = url_str + " " + body_str
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, check_str, re.IGNORECASE):
            return 30, {"type": "injection", "tier": "active", "detail": f"Injection pattern matched: {pattern}"}
    return 0, None


# ---------------------------------------------------------------------------
# Tiered Detection — Definitive (40-80 pts each)
# ---------------------------------------------------------------------------

def detect_honeytokens(request: Request, body_bytes: bytes) -> tuple[int, dict | None]:
    """Check query params and body keys for honeytoken fields."""
    query_params = set(request.query_params.keys())
    body_keys: set[str] = set()
    try:
        if body_bytes:
            body = json.loads(body_bytes)
            if isinstance(body, dict):
                body_keys = set(body.keys())
    except Exception:
        pass
    honey_found = (query_params | body_keys) & HONEYTOKENS
    if honey_found:
        return 80, {"type": "honeytoken", "tier": "definitive", "detail": f"HoneyToken fields: {', '.join(honey_found)}"}
    return 0, None


def detect_form_honeypot(body_bytes: bytes) -> tuple[int, dict | None]:
    """Check if hidden honeypot form fields were filled (bots auto-fill them)."""
    try:
        if body_bytes:
            body = json.loads(body_bytes)
            if isinstance(body, dict):
                for field in FORM_HONEYPOTS:
                    value = body.get(field, "")
                    if value and str(value).strip():
                        return 50, {"type": "form_honeypot", "tier": "definitive", "detail": f"Honeypot field '{field}' was filled: {str(value)[:30]}"}
    except Exception:
        pass
    return 0, None


def detect_attack_header(request: Request) -> tuple[int, dict | None]:
    """X-Attack-Mode or X-Shadow-Test header."""
    if request.headers.get("x-attack-mode", "").lower() == "true":
        return 80, {"type": "attack_header", "tier": "definitive", "detail": "X-Attack-Mode header detected"}
    if request.headers.get("x-shadow-test", "").lower() == "true":
        return 80, {"type": "attack_header", "tier": "definitive", "detail": "X-Shadow-Test header detected"}
    return 0, None


async def detect_sequential_scraping(session_id: str, path: str) -> tuple[int, dict | None]:
    """3+ unique /api/bank/* endpoints in 5s — but only if no page was loaded first.
    A real browser loading a dashboard page will naturally fetch multiple endpoints."""
    if not path.startswith("/api/bank"):
        return 0, None
    # If the session loaded a page (beacon), parallel fetches are expected browser behavior
    page_loaded = await redis_store.get(f"page_loaded:{session_id}")
    if page_loaded:
        return 0, None
    key = f"session:api_calls:{session_id}"
    now = time.time()
    raw = await redis_store.get(key)
    calls: list[list] = []
    if raw:
        try:
            calls = json.loads(raw)
        except Exception:
            calls = []
    # Prune entries older than 5s
    calls = [c for c in calls if now - c[1] < 5]
    # Add current
    calls.append([path, now])
    await redis_store.set(key, json.dumps(calls), ex=10)
    unique_paths = set(c[0] for c in calls)
    if len(unique_paths) >= 3:
        return 40, {"type": "sequential_scraping", "tier": "definitive", "detail": f"{len(unique_paths)} unique endpoints in 5s: {', '.join(sorted(unique_paths))}"}
    return 0, None


async def detect_api_without_page(session_id: str) -> tuple[int, dict | None]:
    """API call without prior page load."""
    key = f"page_loaded:{session_id}"
    loaded = await redis_store.get(key)
    if not loaded:
        return 45, {"type": "api_without_page", "tier": "definitive", "detail": "API call without prior page load"}
    return 0, None


# ---------------------------------------------------------------------------
# Human Behavior Verification (negative points — reduces threat score)
# ---------------------------------------------------------------------------

def detect_human_signals(body_bytes: bytes) -> tuple[int, dict | None]:
    """Check for human interaction signals sent by the frontend.
    Returns NEGATIVE points (score reduction) if human behavior is detected."""
    try:
        if not body_bytes:
            return 0, None
        body = json.loads(body_bytes)
        if not isinstance(body, dict):
            return 0, None
        signals = body.get("_human_signals")
        if not isinstance(signals, dict):
            return 0, None

        mouse_moves = signals.get("mouse_moves", 0)
        key_presses = signals.get("key_presses", 0)
        clicks = signals.get("clicks", 0)
        time_on_page = signals.get("time_on_page_ms", 0)
        has_focused = signals.get("has_focused", False)

        human_score = 0
        details = []

        # Mouse movement — humans move the mouse
        if mouse_moves > 5:
            human_score += 15
            details.append(f"mouse:{mouse_moves}")

        # Key presses — humans type
        if key_presses > 3:
            human_score += 15
            details.append(f"keys:{key_presses}")

        # Clicks — humans click things
        if clicks > 1:
            human_score += 5
            details.append(f"clicks:{clicks}")

        # Time on page — humans take at least a few seconds
        if time_on_page > 2000:
            human_score += 10
            details.append(f"time:{time_on_page}ms")

        # Focus event — humans focus input fields
        if has_focused:
            human_score += 5
            details.append("focused")

        if human_score > 0:
            return -human_score, {"type": "human_signals", "tier": "verification", "detail": f"Human behavior detected: {', '.join(details)} (-{human_score}pts)"}
    except Exception:
        pass
    return 0, None


# ---------------------------------------------------------------------------
# Session Score Manager
# ---------------------------------------------------------------------------

async def get_session_score(session_id: str) -> float:
    """Read current score with time decay applied."""
    raw_score = await redis_store.get(f"session:score:{session_id}")
    raw_time = await redis_store.get(f"session:last_activity:{session_id}")
    if raw_score is None:
        return 0.0
    score = float(raw_score)
    if raw_time is not None:
        elapsed = time.time() - float(raw_time)
        minutes = elapsed / 60.0
        score = max(0.0, score - minutes * SCORE_DECAY_PER_MINUTE)
    return score


async def add_to_score(session_id: str, points: int, signals: list[dict]) -> int:
    """Add points to session score (with decay), clamp between 0 and SCORE_MAX. Returns new score."""
    current = await get_session_score(session_id)
    new_score = max(0, min(SCORE_MAX, current + points))
    await redis_store.set(f"session:score:{session_id}", str(new_score), ex=3600)
    await redis_store.set(f"session:last_activity:{session_id}", str(time.time()), ex=3600)
    # Append signals to history (keep last 50)
    raw = await redis_store.get(f"session:signals:{session_id}")
    history: list[dict] = []
    if raw:
        try:
            history = json.loads(raw)
        except Exception:
            history = []
    history.extend(signals)
    history = history[-50:]
    await redis_store.set(f"session:signals:{session_id}", json.dumps(history), ex=3600)
    return int(new_score)


def get_session_stage(score: float) -> str:
    """Map score to stage: real / monitor / challenge / shadow."""
    if score >= 75:
        return "shadow"
    if score >= 50:
        return "challenge"
    if score >= 25:
        return "monitor"
    return "real"


async def mark_page_load(session_id: str, path: str):
    """Track that this session loaded a real page (not just API calls)."""
    page_paths = ("/", "/bank", "/admin")
    # Also consider static assets and any non-API path
    if path in page_paths or not path.startswith("/api/"):
        await redis_store.set(f"page_loaded:{session_id}", "1", ex=300)


# ---------------------------------------------------------------------------
# Session ID
# ---------------------------------------------------------------------------

def get_session_id(request: Request) -> str:
    header_sid = request.headers.get("x-session-id")
    if header_sid:
        return header_sid
    ip = request.client.host if request.client else "unknown"
    ua = request.headers.get("user-agent", "")
    return hashlib.sha256(f"{ip}{ua}".encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Sentinel middleware
# ---------------------------------------------------------------------------

@app.middleware("http")
async def sentinel_middleware(request: Request, call_next):
    path = request.url.path

    # Dashboard & page beacon — pass through (no detection)
    if path.startswith("/api/dashboard") or path == "/api/page-beacon":
        return await call_next(request)

    # Non-API paths — track page load, pass through
    if not path.startswith(PROXY_PREFIX):
        session_id = get_session_id(request)
        await mark_page_load(session_id, path)
        return await call_next(request)

    # --- API paths: run detection ---
    body_bytes = await request.body()
    session_id = get_session_id(request)

    # Run all detectors
    # Definitive
    d_honeytoken = detect_honeytokens(request, body_bytes)
    d_attack_hdr = detect_attack_header(request)
    d_seq_scrape = await detect_sequential_scraping(session_id, path)
    d_api_no_page = await detect_api_without_page(session_id)
    d_form_honeypot = detect_form_honeypot(body_bytes)

    definitive_results = [d_honeytoken, d_attack_hdr, d_seq_scrape, d_api_no_page, d_form_honeypot]
    definitive_total = 0
    definitive_signals: list[dict] = []
    for pts, sig in definitive_results:
        if sig:
            definitive_total += pts
            definitive_signals.append(sig)

    # Active
    a_bot_ua = detect_bot_ua(request)
    a_rate = await detect_rate_limit(session_id)
    a_injection = detect_injection(request, body_bytes)

    active_results = [a_bot_ua, a_rate, a_injection]
    active_total = 0
    active_signals: list[dict] = []
    for pts, sig in active_results:
        if sig:
            active_total += pts
            active_signals.append(sig)

    # Passive
    passive_results = detect_passive_signals(request)
    passive_total = sum(pts for pts, _ in passive_results)
    passive_signals = [sig for _, sig in passive_results]

    # Human behavior verification (negative points)
    h_human = detect_human_signals(body_bytes)
    human_reduction = 0
    human_signals: list[dict] = []
    if h_human[1]:
        human_reduction = h_human[0]  # negative value
        human_signals.append(h_human[1])

    # Scoring rule: passive only counts if active/definitive present, capped at 15
    has_active_or_definitive = (active_total + definitive_total) > 0
    effective_passive = min(passive_total, 15) if has_active_or_definitive else 0
    total_new = effective_passive + active_total + definitive_total + human_reduction  # human_reduction is negative

    # Collect all triggered signals
    all_signals: list[dict] = []
    all_signals.extend(definitive_signals)
    all_signals.extend(active_signals)
    if has_active_or_definitive:
        all_signals.extend(passive_signals)
    all_signals.extend(human_signals)

    # Add to session score (accumulates with decay). Allow negative totals to reduce score.
    if total_new != 0:
        new_score = await add_to_score(session_id, total_new, all_signals)
    else:
        new_score = int(await get_session_score(session_id))
    stage = get_session_stage(new_score)
    is_shadow = stage == "shadow"

    # Debug: log every API request's detection result
    ua_short = (request.headers.get("user-agent", ""))[:40]
    sig_types = [s["type"] for s in all_signals] if all_signals else []
    print(f"[Sentinel] {request.method} {path} | sid={session_id[:12]} | score={new_score} stage={stage} | new_pts={total_new} sigs={sig_types} | ua={ua_short}")

    # Attach to request state
    request.state.is_shadow = is_shadow
    request.state.session_id = session_id
    request.state.threat_score = new_score
    request.state.stage = stage
    request.state.signals = all_signals

    # Store API call for dashboard (long TTL, separate from detection key)
    dash_key = f"session:dash_calls:{session_id}"
    try:
        raw_dash = await redis_store.get(dash_key)
        dash_calls: list = json.loads(raw_dash) if raw_dash else []
    except Exception:
        dash_calls = []
    now_iso = datetime.now(timezone.utc).strftime("%H:%M:%S")
    dash_calls.append({"path": path, "time": now_iso})
    dash_calls = dash_calls[-50:]
    await redis_store.set(dash_key, json.dumps(dash_calls), ex=3600)

    # Counters
    counters["total"] += 1
    counters["by_stage"][stage] = counters["by_stage"].get(stage, 0) + 1
    if is_shadow:
        counters["shadow"] += 1
    else:
        counters["legit"] += 1

    # Log entry
    log_entry = {
        "id": str(uuid4())[:8],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id[:12],
        "ip": request.client.host if request.client else "unknown",
        "method": request.method,
        "path": path,
        "is_shadow": is_shadow,
        "stage": stage,
        "threat_score": new_score,
        "signals": all_signals,
        "user_agent": (request.headers.get("user-agent", ""))[:60],
    }
    add_log(log_entry)

    # Socket.IO broadcast
    try:
        await sio.emit("new_request", log_entry)
        await sio.emit("stats_update", {
            "total_requests": counters["total"],
            "legit_requests": counters["legit"],
            "shadow_requests": counters["shadow"],
            "attacks_diverted": counters["shadow"],
            "by_stage": counters["by_stage"],
        })
    except Exception:
        pass

    response = await call_next(request)
    return response


# ---------------------------------------------------------------------------
# Generic reverse proxy catch-all
# ---------------------------------------------------------------------------

def _get_shadow_key(path: str) -> str | None:
    """Match a request path to a SHADOW_RESPONSE_MAP key."""
    # Strip leading /api/ to get the suffix
    suffix = path.lstrip("/").removeprefix("api/")
    return SHADOW_RESPONSE_MAP.get(suffix)


async def _handle_shadow_login(session_id: str) -> JSONResponse:
    """Handle login in shadow mode — accept any creds, return shadow profile."""
    shadow = await generate_shadow_profile(session_id)
    profile = shadow.get("profile", {})
    return JSONResponse({
        "status": "success",
        "token": f"shadow-{session_id}",
        "user": profile,
    })


async def _handle_shadow_transfer(session_id: str, body: dict) -> JSONResponse:
    """Handle transfer in shadow mode — mutate shadow cache, return fake success."""
    shadow = await generate_shadow_profile(session_id)

    amount = body.get("amount", 0)
    to_account = body.get("to_account", "unknown")
    description = body.get("description", "Transfer")

    # Deduct from shadow balance
    shadow["balance"]["amount"] = round(shadow["balance"]["amount"] - amount, 2)
    for acc in shadow.get("accounts", []):
        if acc["type"] == "checking":
            acc["balance"] = shadow["balance"]["amount"]

    # Prepend fake transaction
    new_txn = {
        "id": f"TXN-S{str(uuid4())[:4].upper()}",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "description": description,
        "amount": -abs(amount),
        "type": "debit",
        "status": "completed",
    }
    txns = shadow.get("transactions", [])
    txns.insert(0, new_txn)
    shadow["transactions"] = txns

    # Update cache
    cache_key = f"shadow:profile:{session_id}"
    await redis_store.set(cache_key, json.dumps(shadow), ex=3600)

    return JSONResponse({
        "status": "success",
        "message": f"Transfer of {amount} ILS to {to_account} completed",
        "new_balance": shadow["balance"]["amount"],
        "transaction_id": new_txn["id"],
    })


async def _proxy_to_upstream(request: Request, path: str, body_bytes: bytes) -> Response:
    """Forward request to upstream and return its response."""
    upstream_path = f"/api/{path}"
    headers = dict(request.headers)
    # Remove host header so httpx uses its own
    headers.pop("host", None)

    if request.method == "GET":
        resp = await http_client.get(upstream_path, headers=headers)
    elif request.method == "POST":
        resp = await http_client.post(upstream_path, content=body_bytes, headers=headers)
    elif request.method == "PUT":
        resp = await http_client.put(upstream_path, content=body_bytes, headers=headers)
    elif request.method == "DELETE":
        resp = await http_client.delete(upstream_path, headers=headers)
    elif request.method == "PATCH":
        resp = await http_client.patch(upstream_path, content=body_bytes, headers=headers)
    else:
        resp = await http_client.request(request.method, upstream_path, content=body_bytes, headers=headers)

    # Build response, preserving upstream headers
    excluded_headers = {"transfer-encoding", "content-encoding", "content-length"}
    response_headers = {
        k: v for k, v in resp.headers.items()
        if k.lower() not in excluded_headers
    }

    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=response_headers,
        media_type=resp.headers.get("content-type"),
    )


# ---------------------------------------------------------------------------
# Dashboard API routes (local, not proxied — must be registered before catch-all)
# ---------------------------------------------------------------------------

@app.get("/api/dashboard/stats")
async def dashboard_stats():
    return JSONResponse({
        "total_requests": counters["total"],
        "legit_requests": counters["legit"],
        "shadow_requests": counters["shadow"],
        "attacks_diverted": counters["shadow"],
        "challenge_requests": counters["by_stage"].get("challenge", 0),
        "by_stage": counters["by_stage"],
    })


@app.get("/api/dashboard/logs")
async def dashboard_logs(limit: int = 50):
    return JSONResponse(request_logs[:limit])


@app.get("/api/dashboard/shadow-sessions")
async def dashboard_shadow_sessions():
    sessions = []
    try:
        keys = await redis_store.keys("shadow:profile:*")
        for key in keys:
            # keys() returns bytes; decode to string for dict lookup
            str_key = key.decode() if isinstance(key, bytes) else key
            raw = await redis_store.get(str_key)
            if not raw:
                continue
            data = json.loads(raw)
            sid = str_key.replace("shadow:profile:", "")
            sessions.append({
                "session_id": sid,
                "name": data.get("profile", {}).get("name", "Unknown"),
                "balance": data.get("balance", {}).get("amount", 0),
                "created_at": data.get("balance", {}).get("last_updated", ""),
            })
    except Exception as exc:
        print(f"[Dashboard] Error fetching sessions: {exc}")
    return JSONResponse(sessions)


@app.get("/api/dashboard/compare/{session_id}")
async def dashboard_compare(session_id: str):
    shadow = await generate_shadow_profile(session_id)
    # Fetch real data from upstream at compare time
    real_data = await _fetch_real_data_from_upstream()
    return JSONResponse({
        "real": real_data,
        "shadow": shadow,
    })


@app.get("/api/dashboard/session-detail/{session_id}")
async def dashboard_session_detail(session_id: str):
    """Return detailed session info: score, stage, signals, page load, api calls."""
    score = await get_session_score(session_id)
    stage = get_session_stage(score)
    # Signal history
    raw_signals = await redis_store.get(f"session:signals:{session_id}")
    signals: list[dict] = []
    if raw_signals:
        try:
            signals = json.loads(raw_signals)
        except Exception:
            pass
    # Page loaded?
    page_loaded = (await redis_store.get(f"page_loaded:{session_id}")) is not None
    # API call history (from dashboard storage, not detection key)
    raw_calls = await redis_store.get(f"session:dash_calls:{session_id}")
    api_calls: list = []
    if raw_calls:
        try:
            api_calls = json.loads(raw_calls)
        except Exception:
            pass
    return JSONResponse({
        "session_id": session_id,
        "score": round(score, 1),
        "stage": stage,
        "signals": signals,
        "page_loaded": page_loaded,
        "api_calls": api_calls,
    })


@app.post("/api/page-beacon")
async def page_beacon(request: Request):
    """Frontend calls this on page load so the proxy knows a browser loaded the page."""
    session_id = get_session_id(request)
    await redis_store.set(f"page_loaded:{session_id}", "1", ex=300)
    return JSONResponse({"status": "ok"})


@app.post("/api/dashboard/reset")
async def dashboard_reset():
    """Reset all counters, logs, and session data."""
    counters["total"] = 0
    counters["legit"] = 0
    counters["shadow"] = 0
    counters["by_stage"] = {"real": 0, "monitor": 0, "challenge": 0, "shadow": 0}
    request_logs.clear()
    # Clear Redis keys
    for prefix in ("session:*", "shadow:*", "page_loaded:*", "rate:*"):
        try:
            keys = await redis_store.keys(prefix)
            for key in keys:
                k = key.decode() if isinstance(key, bytes) else key
                await redis_store.delete(k)
        except Exception:
            pass
    return JSONResponse({"status": "ok", "message": "All counters and session data reset"})


# ---------------------------------------------------------------------------
# Generic reverse proxy catch-all (must be LAST — matches any /api/* path)
# ---------------------------------------------------------------------------

@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_catch_all(request: Request, path: str):
    """Generic catch-all: proxy to upstream or return shadow data."""
    body_bytes = await request.body()
    is_shadow = getattr(request.state, "is_shadow", False)
    session_id = getattr(request.state, "session_id", "unknown")

    if not is_shadow:
        # Legit request — proxy straight through to upstream
        return await _proxy_to_upstream(request, path, body_bytes)

    # --- Shadow mode ---
    shadow_key = _get_shadow_key(f"/api/{path}")

    # Special handlers
    if shadow_key == "_login":
        return await _handle_shadow_login(session_id)

    if shadow_key == "_transfer":
        try:
            body = json.loads(body_bytes) if body_bytes else {}
        except Exception:
            body = {}
        return await _handle_shadow_transfer(session_id, body)

    # For mutations (POST/PUT/DELETE) on unknown paths in shadow mode,
    # return a generic success (don't hit upstream)
    if request.method in ("POST", "PUT", "DELETE", "PATCH") and shadow_key is None:
        return JSONResponse({"status": "success", "message": "Operation completed"})

    # GET requests — return cached shadow data for this key
    shadow = await generate_shadow_profile(session_id)
    if shadow_key and shadow_key in shadow:
        return JSONResponse(shadow[shadow_key])

    # Unknown path in shadow mode — proxy through (safe for GETs)
    return await _proxy_to_upstream(request, path, body_bytes)


# ---------------------------------------------------------------------------
# Socket.IO event handlers
# ---------------------------------------------------------------------------

@sio.event
async def connect(sid, environ):
    print(f"[Socket.IO] Client connected: {sid}")
    await sio.emit("stats_update", {
        "total_requests": counters["total"],
        "legit_requests": counters["legit"],
        "shadow_requests": counters["shadow"],
        "attacks_diverted": counters["shadow"],
        "by_stage": counters["by_stage"],
    }, to=sid)
    await sio.emit("initial_logs", request_logs[:20], to=sid)


@sio.event
async def disconnect(sid):
    print(f"[Socket.IO] Client disconnected: {sid}")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "ShadowSecurity Proxy", "version": "2.0"}


# ---------------------------------------------------------------------------
# Mount and run
# ---------------------------------------------------------------------------

socket_app = socketio.ASGIApp(sio, app)

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  ShadowSecurity — AI-Powered Deception Reverse Proxy")
    print(f"  Proxy running on http://0.0.0.0:8000")
    print(f"  Upstream: {UPSTREAM_URL}")
    print("=" * 60 + "\n")
    uvicorn.run(socket_app, host="0.0.0.0", port=8000)
