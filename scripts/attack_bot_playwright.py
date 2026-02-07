#!/usr/bin/env python3
"""ShadowSecurity Playwright Attack Bot — Visual Browser-Based Demo"""

import asyncio
from playwright.async_api import async_playwright

BANK_URL = "http://localhost:5173"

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
    print(f"  {RED}{BOLD}Launching attack browser...{RESET}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, slow_mo=800)
        context = await browser.new_context()
        page = await context.new_page()

        # 1. Navigate to bank login
        step("Navigating to bank login page...")
        await page.goto(BANK_URL)
        await page.wait_for_selector('input[name="username"]')
        print(f"    {DIM}Login page loaded{RESET}")

        # 2. Enter REAL credentials (bot uses legitimate stolen creds)
        step("Entering stolen credentials (real ones!)...")
        await page.fill('input[name="username"]', "bar")
        await page.fill('input[name="password"]', "1234")

        # 3. Click login
        step("Submitting login...")
        await page.click('button[type="submit"]')
        await page.wait_for_url("**/bank")
        print(f"    {GREEN}Logged in! Redirected to dashboard{RESET}")

        # 4. Observe the fake dashboard
        await page.wait_for_selector('[data-testid="profile-name"]')
        name = await page.text_content('[data-testid="profile-name"]')
        step(f"Dashboard shows identity: {YELLOW}{name}{RESET}")

        await page.wait_for_selector('[data-testid="balance-amount"]')
        balance = await page.text_content('[data-testid="balance-amount"]')
        step(f"Dashboard shows balance: {YELLOW}{balance}{RESET}")

        await asyncio.sleep(2)

        # 5. Fill transfer form and submit
        step("Initiating fraudulent transfer...")
        await page.fill('input[name="to_account"]', "ATTACKER-9999")
        await page.fill('input[name="amount"]', "25000")
        await page.fill('input[name="description"]', "Emergency Transfer")

        step("Submitting transfer of 25,000 ILS...")
        await page.click('[data-testid="transfer-submit"]')
        await asyncio.sleep(2)

        # 6. Verify balance decreased
        new_balance = await page.text_content('[data-testid="balance-amount"]')
        step(f"New balance after theft: {YELLOW}{new_balance}{RESET}")

        # 7. Refresh page — same fake data persists
        step("Refreshing page to verify persistence...")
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

        print(f"  {CYAN}Browser will stay open for side-by-side comparison.{RESET}")
        print(f"  {DIM}Press Ctrl+C to close.{RESET}\n")

        # 8. Keep browser open for presenter
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            pass

        await browser.close()


if __name__ == "__main__":
    asyncio.run(run_attack())
