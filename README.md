# ShadowSecurity

**AI-Powered Deception Defense System**

Instead of blocking attackers, ShadowSecurity transparently diverts them into a fake "Shadow Mode" environment. Attackers interact with AI-generated fake data while real assets remain completely protected.

> Built for **The Radware Hack 2025**

---

## Architecture

```
                    ┌──────────────┐
                    │   Client     │
                    │  (Browser)   │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │   Sentinel   │
                    │  Middleware   │
                    │  (Scoring)   │
                    └──┬───────┬───┘
                       │       │
              Score < 3│       │Score >= 3
                       │       │
                ┌──────▼──┐ ┌──▼──────────┐
                │  REAL    │ │   SHADOW    │
                │  DATA    │ │   MODE      │
                │          │ │             │
                │ Bar Cohen│ │ AI Engine   │
                │ ₪42,350  │ │ (OpenAI)    │
                └──────────┘ │      │      │
                             │ ┌────▼────┐ │
                             │ │  Redis  │ │
                             │ │ (Cache) │ │
                             │ └─────────┘ │
                             └─────────────┘
```

## Detection Signals

| Signal | Score | How It's Detected |
|--------|------:|-------------------|
| HoneyToken Fields | +3 | `ssn_backup`, `hidden_field`, `debug_token`, `_shadow_trap` in query/body |
| Bot User-Agent | +2 | UA contains: python, curl, wget, scrapy, bot, spider |
| X-Attack-Mode Header | +5 | `X-Attack-Mode: true` header (demo convenience) |
| Rate Limiting | +2 | >20 requests from same IP in 10 seconds |
| No Cookies | +1 | Request has zero cookies |
| Injection Patterns | +3 | URL contains `../`, `<script`, `DROP TABLE`, `UNION SELECT`, `' OR '1'='1` |

**Threshold:** Score >= 3 triggers Shadow Mode. Once marked, a session stays in shadow permanently.

## AI Shadow Engine

When an attacker is detected:

1. **Real data structure** is sent to OpenAI (GPT-4o-mini)
2. OpenAI generates a **completely different but realistic** fake profile (Israeli names, ILS balances, local merchants)
3. Fake profile is **cached in Redis** with 1hr TTL for consistency
4. Every subsequent request from that session returns the **same fake data**
5. Transfers "work" — balance decreases, fake transactions appear
6. **Fallback:** If OpenAI is unavailable, Faker generates the data

## Quick Start

### Docker Compose (recommended)

```bash
# Create .env file
cp backend/.env.example backend/.env
# Edit backend/.env and add your OpenAI API key

# Start all services
docker compose up
```

### Manual Setup

**Backend:**
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your OPENAI_API_KEY
python app.py
```

**Frontend:**
```bash
cd frontend
bun install
bun run dev
```

**Redis (optional):**
```bash
# If you have Docker:
docker run -d -p 6379:6379 redis:7-alpine

# Or skip it — the app works without Redis (in-memory fallback)
```

## Demo Script (3 minutes)

### Minute 1 — Show the Dashboard
1. Open `http://localhost:5173`
2. Dashboard loads with green "LIVE" indicator
3. Run: `python scripts/attack_bot.py legit`
4. See green entries — real Bar Cohen data served

### Minute 2 — Launch the Attack
1. Run: `python scripts/attack_bot.py attack`
2. Watch the dashboard light up with red entries
3. Shadow session appears in the sidebar
4. Attacker sees AI-generated fake name, fake balance, fake transactions
5. Transfer "succeeds" — balance decreases in shadow world

### Minute 3 — Reveal the Deception
1. Click the shadow session in the dashboard
2. Compare panel shows side-by-side: real vs. what attacker sees
3. Real data: Bar Cohen, ₪42,350 — completely untouched
4. Shadow data: Different person, different balance — all fake

**Full demo:** `python scripts/attack_bot.py full`

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | FastAPI, python-socketio, uvicorn |
| AI Engine | OpenAI GPT-4o-mini (+ Faker fallback) |
| Cache | Redis 7 (+ in-memory fallback) |
| Frontend | React 19, Vite 7, TypeScript |
| Styling | Tailwind CSS v4 |
| State | Zustand |
| Charts | Recharts |
| Icons | Lucide React |
| Runtime | Python 3.13 (backend), Bun 1.3 (frontend) |
| Containers | Docker Compose |

## Limitations & Roadmap

**Current limitations:**
- In-memory log storage (resets on restart)
- Single-instance only (no horizontal scaling)
- Detection signals are demonstration-focused

**Potential roadmap:**
- ML-based behavioral analysis for detection
- Persistent attack session database
- Network fingerprinting (TLS, TCP patterns)
- Multi-tenant shadow environments
- Integration with SIEM/SOAR platforms

---

*ShadowSecurity v1.0 — The Radware Hack 2025*
