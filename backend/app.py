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

counters = {"total": 0, "legit": 0, "shadow": 0}


def add_log(entry: dict):
    request_logs.insert(0, entry)
    if len(request_logs) > MAX_LOGS:
        request_logs.pop()


# ---------------------------------------------------------------------------
# Detection signals
# ---------------------------------------------------------------------------

HONEYTOKENS = {"ssn_backup", "hidden_field", "debug_token", "_shadow_trap"}
BOT_PATTERNS = re.compile(r"(python|curl|wget|scrapy|bot|spider)", re.IGNORECASE)
INJECTION_PATTERNS = [r"\.\./", r"<script", r"DROP\s+TABLE", r"UNION\s+SELECT", r"'\s*OR\s*'1'\s*=\s*'1"]


async def score_request(request: Request, body_bytes: bytes) -> tuple[int, list[dict]]:
    score = 0
    signals: list[dict] = []

    # HoneyToken detection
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
        score += 3
        signals.append({"type": "honeypot", "detail": f"HoneyToken fields: {', '.join(honey_found)}"})

    # Bot User-Agent
    ua = request.headers.get("user-agent", "")
    if BOT_PATTERNS.search(ua):
        score += 2
        signals.append({"type": "bot-ua", "detail": f"Suspicious UA: {ua[:60]}"})

    # X-Attack-Mode header
    if request.headers.get("x-attack-mode", "").lower() == "true":
        score += 5
        signals.append({"type": "attack-mode", "detail": "X-Attack-Mode header detected"})

    # Rate limiting
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"rate:{client_ip}"
    try:
        count = await redis_store.incr(rate_key)
        if count == 1:
            await redis_store.expire(rate_key, 10)
        if count > 20:
            score += 2
            signals.append({"type": "rate-limit", "detail": f"{count} requests in 10s window"})
    except Exception:
        pass

    # No cookies
    if not request.cookies:
        score += 1
        signals.append({"type": "no-cookies", "detail": "Request has zero cookies"})

    # Missing browser fingerprint (automation detection)
    # Real browsers set _fp cookie via JS; automated browsers (navigator.webdriver=true) don't
    if not request.cookies.get("_fp"):
        score += 2
        signals.append({"type": "no-fingerprint", "detail": "Missing browser fingerprint cookie (possible automation)"})

    # Injection patterns
    url_str = str(request.url)
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, url_str, re.IGNORECASE):
            score += 3
            signals.append({"type": "injection", "detail": f"Injection pattern in URL: {pattern}"})
            break

    return score, signals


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

    # Only score proxied /api/* paths, skip dashboard and non-API
    if not path.startswith(PROXY_PREFIX) or path.startswith("/api/dashboard"):
        return await call_next(request)

    # Read body once so we can inspect it without consuming the stream
    body_bytes = await request.body()

    session_id = get_session_id(request)

    # Check if already marked as shadow
    marked_key = f"shadow:marked:{session_id}"
    already_marked = await redis_store.get(marked_key)
    is_shadow = already_marked is not None

    threat_score = 0
    signals: list[dict] = []

    if not is_shadow:
        threat_score, signals = await score_request(request, body_bytes)
        if threat_score >= 3:
            is_shadow = True
            await redis_store.set(marked_key, "1", ex=3600)
            print(f"[Sentinel] Session {session_id[:12]} marked as SHADOW (score={threat_score})")

    # Attach to request state
    request.state.is_shadow = is_shadow
    request.state.session_id = session_id
    request.state.threat_score = threat_score
    request.state.signals = signals

    # Counters
    counters["total"] += 1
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
        "threat_score": threat_score,
        "signals": signals,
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
            raw = await redis_store.get(key)
            if not raw:
                continue
            data = json.loads(raw)
            sid = key.decode().replace("shadow:profile:", "") if isinstance(key, bytes) else key.replace("shadow:profile:", "")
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
