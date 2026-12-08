"""Mock third-party bank account holder provider. Run: uvicorn provider.mock_provider:app --port 9000"""

import asyncio
import json
import os
import random
import re

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response

MODES = ("normal", "slow", "ratelimit", "malformed", "outage", "flaky")
SLOW_SECONDS = float(os.environ.get("MOCK_SLOW_SECONDS", "13"))
SEED = int(os.environ.get("MOCK_SEED", "1729"))
ACCOUNT_PATTERN = re.compile(r"^[0-9]{11}[A-Z]{4}$")
VENDOR = "MeridianLedgerworks"

app = FastAPI(title="Meridian Ledgerworks Holder API (mock)")
state: dict = {}


def reset_state() -> None:
    state.update(mode="normal", rng=random.Random(SEED), billable_calls=0, seen={})


reset_state()


def record_for(acct_ref: str) -> dict:
    if not ACCOUNT_PATTERN.match(acct_ref) or acct_ref[11] == "Q":
        return {"verdict": "FAIL", "reason": "M17", "note": "Account reference rejected", "vendor": VENDOR}
    block, branch = acct_ref[:4], acct_ref[11:]
    if block == "7000":
        return {"verdict": "DONE", "holder": None, "note": "No holder on file", "vendor": VENDOR}
    if block == "8000":
        return {"verdict": "FAIL", "reason": "M93", "note": "Partner credentials invalid for this branch",
                "vendor": VENDOR}
    acct_state = "DORMANT" if block == "6000" else "ACTIVE"
    name_key = "accountHolder" if int(block) % 2 else "HolderName"
    holder = {name_key: "ISHA VARGHESE", "OpenedOn": "14/08/2012", "AcctState": acct_state}
    return {"verdict": "DONE", "holder": holder, "traceNo": f"MLW-{block}{branch}", "vendor": VENDOR}


@app.post("/v3/holder/resolve")
async def resolve(request: Request, x_mock_mode: str | None = Header(None),
                  x_replay_token: str | None = Header(None)):
    mode = x_mock_mode or state["mode"]
    if mode == "outage":
        return Response("<html><body><h1>503 Gateway offline</h1></body></html>",
                        status_code=503, media_type="text/html")
    if mode == "ratelimit":
        state["billable_calls"] += 1
        return JSONResponse({"verdict": "FAIL", "reason": "M29", "note": "Too many requests"},
                            status_code=429, headers={"Retry-After": "1"})
    if mode == "flaky" and state["rng"].random() < 0.4:
        return JSONResponse({"fault": "transient"}, status_code=500)
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    acct_ref = str(payload.get("acctRef") or "").strip().upper() if isinstance(payload, dict) else ""
    if x_replay_token and x_replay_token in state["seen"]:
        body = state["seen"][x_replay_token]
    else:
        body = record_for(acct_ref)
        if body["verdict"] == "DONE" and mode != "malformed":
            state["billable_calls"] += 1
        if x_replay_token:
            state["seen"][x_replay_token] = body
    await asyncio.sleep(SLOW_SECONDS if mode == "slow" else state["rng"].uniform(0.05, 0.3))
    if mode == "malformed":
        return Response(json.dumps(body)[:33], status_code=200, media_type="application/json")
    return JSONResponse(body)


@app.post("/_mode/{mode}")
def set_mode(mode: str):
    if mode not in MODES:
        raise HTTPException(400, f"mode must be one of {MODES}")
    state["mode"] = mode
    return {"mode": mode}


@app.get("/_usage")
def usage():
    return {"billable_calls": state["billable_calls"], "mode": state["mode"]}


@app.post("/_reset")
def reset():
    reset_state()
    return {"ok": True}
