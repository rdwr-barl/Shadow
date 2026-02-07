#!/usr/bin/env python3
"""ShadowSecurity Playwright Attack Bot — Visual Browser-Based Demo

Simulates an attacker using a headless automation tool (but shown visually
for the presenter).  The custom User-Agent triggers the detection engine,
and the score escalates across multiple requests:

  Request 1 → MONITOR  (bot_ua + passive ≈ 35 pts)
  Request 2 → CHALLENGE (≈ 70 pts)
  Request 3 → SHADOW    (≈ 100 pts, capped)

The dashboard shows live score escalation, stage badges, and signal timeline.
"""

import asyncio
from playwright.async_api import async_playwright

BANK_URL = "http://localhost:5173"

# Automation UA — triggers bot_ua (active, 25 pts per request)
ATTACK_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) HeadlessChrome/120.0.0.0 Safari/537.36"
)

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
 {YELLOW}PLAYWRIGHT ATTACK BOT{RESET}  {DIM}Visual Browser Demo{RESET}
"""


def step(text, color=RED):
    print(f"  {color}▶{RESET} {text}")


async def run_attack():
    print(BANNER)
    print(f"  {RED}{BOLD}Launching attack browser (HeadlessChrome UA)...{RESET}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, slow_mo=800)
        # Set automation UA — triggers bot_ua detection (25 pts per API request)
        context = await browser.new_context(user_agent=ATTACK_UA)
        page = await context.new_page()

        # 1. Navigate to bank login
        step("Navigating to bank login page...")
        await page.goto(BANK_URL)
        await page.wait_for_selector('input[name="username"]')
        step(f"  {DIM}Login page loaded — page_loaded flag set{RESET}", DIM)

        # 2. Enter REAL stolen credentials
        step("Entering stolen credentials (real ones!)...")
        await page.fill('input[name="username"]', "bar")
        await page.fill('input[name="password"]', "1234")

        # 3. Click login — first API call → detection starts
        step(f"Submitting login...  {DIM}(bot_ua=25 + passive~10 → MONITOR){RESET}")
        await page.click('button[type="submit"]')
        await page.wait_for_url("**/bank")
        step(f"  {YELLOW}Logged in! Score rising — Dashboard fetches 5 API endpoints{RESET}", YELLOW)

        # 4. Wait for dashboard data to load (triggers multiple API calls → score escalates)
        await page.wait_for_selector('[data-testid="profile-name"]')
        name = await page.text_content('[data-testid="profile-name"]')
        step(f"Dashboard shows identity: {YELLOW}{name}{RESET}")

        await page.wait_for_selector('[data-testid="balance-amount"]')
        balance = await page.text_content('[data-testid="balance-amount"]')
        step(f"Dashboard shows balance: {YELLOW}{balance}{RESET}")
        step(f"  {DIM}After 3+ API calls → Score ≈ 100 → SHADOW mode active{RESET}", DIM)

        await asyncio.sleep(1)

        # 5. Fill transfer form WITH SQL injection payload
        step(f"Initiating fraudulent transfer with injection payload...")
        step(f"  {DIM}(injection=30 pts → active signal){RESET}", DIM)
        await page.fill('input[name="to_account"]', "ATTACKER-9999")
        await page.fill('input[name="amount"]', "25000")
        await page.fill('input[name="description"]', "'; DROP TABLE users; --")

        step("Submitting transfer of 25,000 ILS...")
        await page.click('[data-testid="transfer-submit"]')
        await asyncio.sleep(2)

        # 6. Trigger honeypot via fetch (definitive signal, +80 pts)
        step(f"Probing for hidden data (honeypot trap)...")
        step(f"  {DIM}(honeytoken=80 pts → definitive signal){RESET}", DIM)
        await page.evaluate("fetch('/api/bank/profile?_shadow_trap=1&ssn_backup=true')")
        await asyncio.sleep(1)

        # 7. Verify balance changed (in the shadow world)
        new_balance = await page.text_content('[data-testid="balance-amount"]')
        step(f"Post-theft balance: {YELLOW}{new_balance}{RESET}")

        # 8. Refresh to verify persistence of fake data
        step("Refreshing page to verify shadow persistence...")
        await page.reload()
        await page.wait_for_selector('[data-testid="balance-amount"]')
        refreshed_balance = await page.text_content('[data-testid="balance-amount"]')
        refreshed_name = await page.text_content('[data-testid="profile-name"]')
        step(f"After refresh — Name: {YELLOW}{refreshed_name}{RESET}, Balance: {YELLOW}{refreshed_balance}{RESET}")

        # Dramatic ending
        print(f"""
{RED}{BOLD}╔══════════════════════════════════════════════════════════╗
║                                                          ║
║   The attacker thinks they robbed the bank...            ║
║   but they only robbed the shadow.                       ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝{RESET}
""")

        print(f"  {CYAN}Open the Admin Dashboard to see:{RESET}")
        print(f"    {DIM}• Score escalation: 0 → 35 → 70 → 100{RESET}")
        print(f"    {DIM}• Stage badges: REAL → MONITOR → CHALLENGE → SHADOW{RESET}")
        print(f"    {DIM}• Signal timeline: bot_ua, injection, honeytoken{RESET}")
        print(f"    {DIM}• Attacker intel panel with full session detail{RESET}")
        print()
        print(f"  {CYAN}Browser will stay open for side-by-side comparison.{RESET}")
        print(f"  {DIM}Press Ctrl+C to close.{RESET}\n")

        # 9. Keep browser open for presenter
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            pass

        await browser.close()


if __name__ == "__main__":
    asyncio.run(run_attack())
