#!/usr/bin/env python3
"""ShadowSecurity Attack Bot — Demo & Testing Script"""

import json
import sys
import time
import requests

BASE = "http://localhost:8000"

# ANSI colors
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"

BANNER = f"""
{CYAN}{BOLD}
 ███████╗██╗  ██╗ █████╗ ██████╗  ██████╗ ██╗    ██╗
 ██╔════╝██║  ██║██╔══██╗██╔══██╗██╔═══██╗██║    ██║
 ███████╗███████║███████║██║  ██║██║   ██║██║ █╗ ██║
 ╚════██║██╔══██║██╔══██║██║  ██║██║   ██║██║███╗██║
 ███████║██║  ██║██║  ██║██████╔╝╚██████╔╝╚███╔███╔╝
 ╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝  ╚═════╝  ╚══╝╚══╝
 {YELLOW}S E C U R I T Y{RESET}  {DIM}AI-Powered Deception Defense{RESET}
"""


def pprint(data):
    print(json.dumps(data, indent=2, ensure_ascii=False))


def header(text, color=CYAN):
    print(f"\n{color}{BOLD}{'=' * 60}")
    print(f"  {text}")
    print(f"{'=' * 60}{RESET}\n")


def step(text, color=GREEN):
    print(f"  {color}▶{RESET} {text}")


def result(label, data, color=GREEN):
    print(f"\n  {color}{BOLD}{label}{RESET}")
    print(f"  {DIM}{'-' * 40}{RESET}")
    if isinstance(data, (dict, list)):
        for line in json.dumps(data, indent=2, ensure_ascii=False).split("\n"):
            print(f"  {DIM}{line}{RESET}")
    else:
        print(f"  {DIM}{data}{RESET}")
    print()


# ---------------------------------------------------------------------------
# Legit mode — normal user
# ---------------------------------------------------------------------------

def check_score(session_id_hash):
    """Fetch session detail from dashboard to show live score."""
    try:
        r = requests.get(f"{BASE}/api/dashboard/session-detail/{session_id_hash}")
        d = r.json()
        score = d.get("score", 0)
        stage = d.get("stage", "?")
        sigs = d.get("signals", [])
        color = GREEN if stage == "real" else (YELLOW if stage in ("monitor", "challenge") else RED)
        print(f"  {color}{BOLD}  ⮑ Score: {score}/100 │ Stage: {stage.upper()} │ Signals: {len(sigs)}{RESET}")
    except Exception:
        pass


def get_sid(ip, ua):
    """Compute the session_id the backend will assign (hash of ip+ua)."""
    import hashlib
    return hashlib.sha256(f"{ip}{ua}".encode()).hexdigest()[:16]


LEGIT_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
ATTACK_UA = "Mozilla/5.0 HeadlessChrome/120.0 Safari/537.36"


def run_legit():
    header("LEGITIMATE USER SESSION", GREEN)
    sid = get_sid("127.0.0.1", LEGIT_UA)
    step(f"Session ID: {sid}")
    headers = {
        "User-Agent": LEGIT_UA,
        "Cookie": "session=abc123; theme=dark; _fp=legit_fingerprint_abc",
        "Referer": "http://localhost:5173/bank",
    }

    step("Loading bank page (triggers page_load tracking)...")
    r = requests.get(f"{BASE}/bank", headers=headers)
    step(f"  Page loaded (status {r.status_code})")

    time.sleep(0.3)

    step("Fetching profile...")
    r = requests.get(f"{BASE}/api/bank/profile", headers=headers)
    result("Profile", r.json(), GREEN)
    check_score(sid)

    step("Fetching balance...")
    r = requests.get(f"{BASE}/api/bank/balance", headers=headers)
    result("Balance", r.json(), GREEN)

    step("Fetching transactions...")
    r = requests.get(f"{BASE}/api/bank/transactions", headers=headers)
    result("Transactions", r.json(), GREEN)
    check_score(sid)

    print(f"  {GREEN}{BOLD}✓ Legitimate session complete — real data served{RESET}\n")


# ---------------------------------------------------------------------------
# Attack mode — simulated attacker
# ---------------------------------------------------------------------------

def run_attack():
    header("ATTACKER SESSION", RED)
    sid = get_sid("127.0.0.1", ATTACK_UA)
    step(f"Session ID: {sid}")
    # Automation UA — triggers bot_ua (active, 25 pts)
    # No cookies, no _fp — passive signals fire when active/definitive present
    # No page load — triggers api_without_page (definitive, 45 pts)
    headers = {
        "User-Agent": ATTACK_UA,
    }

    step(f"{RED}Logging in with REAL stolen credentials...{RESET}")
    step(f"{DIM}  (bot_ua=25 + api_without_page=45 + passive~10 = 80 → SHADOW){RESET}")
    r = requests.post(f"{BASE}/api/auth/login", headers=headers, json={
        "username": "bar",
        "password": "1234",
    })
    login_data = r.json()
    result("Login Response (FAKE — bot detected!)", login_data, RED)
    check_score(sid)

    step(f"{RED}STEALING profile...{RESET}")
    r = requests.get(f"{BASE}/api/bank/profile", headers=headers)
    result("Stolen Profile (FAKE)", r.json(), RED)
    check_score(sid)

    step(f"{RED}STEALING balance...{RESET}")
    r = requests.get(f"{BASE}/api/bank/balance", headers=headers)
    result("Stolen Balance (FAKE)", r.json(), RED)

    step(f"{RED}STEALING transactions...{RESET}")
    r = requests.get(f"{BASE}/api/bank/transactions", headers=headers)
    result("Stolen Transactions (FAKE)", r.json(), RED)
    check_score(sid)

    step(f"{RED}Triggering honeypot trap...{RESET}")
    step(f"{DIM}  (honeytoken=80 pts → definitive){RESET}")
    r = requests.get(f"{BASE}/api/bank/profile?_shadow_trap=1", headers=headers)
    result("Honeypot Response (FAKE)", r.json(), RED)
    check_score(sid)

    step(f"{RED}INITIATING TRANSFER with injection...{RESET}")
    step(f"{DIM}  (injection=30 pts → active){RESET}")
    r = requests.post(f"{BASE}/api/bank/transfer", headers=headers, json={
        "to_account": "ATTACKER-9999",
        "amount": 25000,
        "description": "'; DROP TABLE users; --",
    })
    result("Transfer Result (FAKE)", r.json(), RED)
    check_score(sid)

    step(f"{RED}VERIFYING theft...{RESET}")
    r = requests.get(f"{BASE}/api/bank/balance", headers=headers)
    result("Post-theft Balance (FAKE)", r.json(), RED)

    print(f"  {RED}{BOLD}✗ Attacker used REAL credentials but only robbed the shadow{RESET}\n")


# ---------------------------------------------------------------------------
# Honeypot mode
# ---------------------------------------------------------------------------

def run_honeypot():
    header("HONEYPOT TRIGGER TEST", YELLOW)
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
        "Cookie": "session=honeytest123",
    }

    step("Sending request with honeypot fields...")
    r = requests.get(f"{BASE}/api/bank/profile?ssn_backup=true&_shadow_trap=1", headers=headers)
    result("Response (should be FAKE due to honeypot)", r.json(), YELLOW)

    print(f"  {YELLOW}{BOLD}⚡ HoneyToken triggered — session diverted to shadow mode{RESET}\n")


# ---------------------------------------------------------------------------
# Full demo
# ---------------------------------------------------------------------------

def run_full():
    print(BANNER)
    header("FULL DEMONSTRATION", CYAN)

    print(f"  {CYAN}Phase 1: Legitimate User{RESET}")
    print(f"  {DIM}Simulating a normal banking session...{RESET}\n")
    run_legit()

    print(f"\n  {DIM}Waiting 2 seconds...{RESET}")
    time.sleep(2)

    print(f"\n  {CYAN}Phase 2: Attacker{RESET}")
    print(f"  {DIM}Simulating a malicious attack...{RESET}\n")
    run_attack()

    print(f"\n  {DIM}Waiting 2 seconds...{RESET}")
    time.sleep(2)

    print(f"\n  {CYAN}Phase 3: Dashboard Analysis{RESET}")
    print(f"  {DIM}Fetching system statistics...{RESET}\n")

    step("Fetching dashboard stats...")
    r = requests.get(f"{BASE}/api/dashboard/stats")
    result("Dashboard Stats", r.json(), CYAN)

    step("Fetching shadow sessions...")
    r = requests.get(f"{BASE}/api/dashboard/shadow-sessions")
    sessions = r.json()
    result("Active Shadow Sessions", sessions, CYAN)

    for s in sessions:
        step(f"Comparing session {s['session_id'][:12]}...")
        r = requests.get(f"{BASE}/api/dashboard/compare/{s['session_id']}")
        data = r.json()
        real_name = data["real"]["profile"]["name"]
        shadow_name = data["shadow"]["profile"]["name"]
        real_bal = data["real"]["balance"]["amount"]
        shadow_bal = data["shadow"]["balance"]["amount"]

        print(f"\n  {GREEN}Real:{RESET}   {real_name}  |  {real_bal:,.2f} ILS")
        print(f"  {RED}Shadow:{RESET} {shadow_name}  |  {shadow_bal:,.2f} ILS")
        print()

    # Dramatic ending
    print(f"""
{RED}{BOLD}╔══════════════════════════════════════════════════════════╗
║                                                          ║
║   He thinks he robbed the bank...                        ║
║   but he only robbed the shadow.                         ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝{RESET}
""")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"

    modes = {
        "legit": run_legit,
        "attack": run_attack,
        "honeypot": run_honeypot,
        "full": run_full,
    }

    if mode not in modes:
        print(f"Usage: python attack_bot.py [legit|attack|honeypot|full]")
        print(f"  legit    — Simulate legitimate user (sees real data)")
        print(f"  attack   — Simulate attacker (sees AI-generated fake data)")
        print(f"  honeypot — Trigger honeypot detection")
        print(f"  full     — Complete demonstration")
        sys.exit(1)

    if mode != "full":
        print(BANNER)

    modes[mode]()


if __name__ == "__main__":
    main()
