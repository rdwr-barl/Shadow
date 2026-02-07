"""
Real Bank API — standalone upstream server for ShadowSecurity proxy.

Runs on port 8001. Hardcoded in-memory data, no shadow logic.
"""

import hashlib
from datetime import datetime, timezone
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

app = FastAPI(title="Real Bank API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Hardcoded bank data
# ---------------------------------------------------------------------------

PASSWORD_HASH = hashlib.sha256("1234".encode()).hexdigest()

USERS = {
    "bar": {
        "id": "USR-0001",
        "username": "bar",
        "password_hash": PASSWORD_HASH,
        "name": "Bar Cohen",
        "email": "bar@example.com",
        "phone": "+972-50-123-4567",
        "account_number": "****-****-****-7890",
    },
}

ACCOUNTS = [
    {"type": "checking", "balance": 42350.00, "account_id": "ACC-7890", "user_id": "USR-0001"},
    {"type": "savings", "balance": 128750.00, "account_id": "ACC-7891", "user_id": "USR-0001"},
]

TRANSACTIONS = [
    {"id": "TXN-R001", "date": "2025-02-05", "description": "Salary - Radware", "amount": 18500, "type": "credit", "status": "completed"},
    {"id": "TXN-R002", "date": "2025-02-04", "description": "Shufersal", "amount": -320.50, "type": "debit", "status": "completed"},
    {"id": "TXN-R003", "date": "2025-02-03", "description": "HOT Mobile", "amount": -89.90, "type": "debit", "status": "completed"},
    {"id": "TXN-R004", "date": "2025-02-01", "description": "Transfer from Savings", "amount": 5000, "type": "credit", "status": "completed"},
    {"id": "TXN-R005", "date": "2025-01-30", "description": "IKEA", "amount": -1250, "type": "debit", "status": "completed"},
]

CARDS = [
    {"last_four": "7890", "type": "Visa", "expiry": "12/27", "status": "active"},
]

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

@app.post("/api/auth/login")
async def auth_login(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}

    username = body.get("username", "")
    password = body.get("password", "")

    if not username or not password:
        return JSONResponse({"status": "error", "message": "Username and password required"}, status_code=400)

    user = USERS.get(username)
    if not user:
        return JSONResponse({"status": "error", "message": "Invalid credentials"}, status_code=401)

    password_hash = hashlib.sha256(password.encode()).hexdigest()
    if password_hash != user["password_hash"]:
        return JSONResponse({"status": "error", "message": "Invalid credentials"}, status_code=401)

    return JSONResponse({
        "status": "success",
        "token": f"real-{user['id']}",
        "user": {
            "user_id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "phone": user["phone"],
            "account_number": user["account_number"],
        },
    })

# ---------------------------------------------------------------------------
# Bank endpoints
# ---------------------------------------------------------------------------

@app.get("/api/bank/profile")
async def bank_profile():
    user = USERS["bar"]
    return JSONResponse({
        "user_id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "phone": user["phone"],
        "account_number": user["account_number"],
    })


@app.get("/api/bank/balance")
async def bank_balance():
    checking = next(a for a in ACCOUNTS if a["type"] == "checking")
    return JSONResponse({
        "amount": checking["balance"],
        "currency": "ILS",
        "last_updated": datetime.now(timezone.utc).isoformat(),
    })


@app.get("/api/bank/transactions")
async def bank_transactions():
    return JSONResponse(TRANSACTIONS)


@app.get("/api/bank/accounts")
async def bank_accounts():
    return JSONResponse([
        {"type": a["type"], "balance": a["balance"], "account_id": a["account_id"]}
        for a in ACCOUNTS
    ])


@app.get("/api/bank/cards")
async def bank_cards():
    return JSONResponse(CARDS)


@app.post("/api/bank/transfer")
async def bank_transfer(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}

    amount = body.get("amount", 0)
    to_account = body.get("to_account", "unknown")

    checking = next(a for a in ACCOUNTS if a["type"] == "checking")
    return JSONResponse({
        "status": "success",
        "message": f"Transfer of {amount} ILS to {to_account} completed",
        "new_balance": checking["balance"],
        "transaction_id": f"TXN-R{str(uuid4())[:4].upper()}",
    })


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "RealBankAPI", "version": "1.0"}


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  Real Bank API — Upstream server")
    print("  Running on http://0.0.0.0:8001")
    print("=" * 60 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8001)
