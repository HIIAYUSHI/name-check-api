"""Current production integration (v1): POST /name-check, one charge per check."""

import logging
import os
import time

import httpx
from fastapi import FastAPI, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel

PROVIDER_URL = os.environ.get("PROVIDER_URL", "http://127.0.0.1:9000")
PRICE_PER_CHECK = 2.50

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("namecheck")

app = FastAPI(title="Name check service v1")
http = httpx.Client(timeout=25)
LEDGER: list[dict] = []


class NameCheckRequest(BaseModel):
    account_ref: str
    expected_name: str | None = None


def add_charge(account_id: str, txn_ref: str | None) -> None:
    LEDGER.append({"account_id": account_id, "txn_ref": txn_ref, "amount": PRICE_PER_CHECK})
    log.info("charge_added account=%s txn_ref=%s amount=%.2f", account_id, txn_ref, PRICE_PER_CHECK)


def vendor_failure(billed: bool) -> JSONResponse:
    return JSONResponse(
        {"status": "error", "error_code": "FEED_FAULT", "message": "The bank source did not give a usable answer.",
         "data": None, "billed": billed},
        status_code=502,
    )


def first_names_match(expected: str, actual: str) -> bool:
    return expected.split()[0].upper() == actual.split()[0].upper()


@app.post("/name-check")
def name_check(req: NameCheckRequest, x_account_id: str = Header(...), x_txn_ref: str | None = Header(None)):
    log.info("incoming account=%s txn_ref=%s account_ref=%s expected_name=%s",
             x_account_id, x_txn_ref, req.account_ref, req.expected_name)
    started = time.monotonic()
    resp = http.post(f"{PROVIDER_URL}/v3/holder/resolve", json={"acctRef": req.account_ref})
    log.info("vendor_reply http=%s ms=%d payload=%s", resp.status_code, (time.monotonic() - started) * 1000, resp.text)
    if resp.status_code != 200:
        return vendor_failure(billed=False)
    try:
        reply = resp.json()
        if reply.get("verdict") == "FAIL":
            return vendor_failure(billed=True)
        holder = reply.get("holder")
        if holder is None:
            return {"status": "success", "error_code": "HOLDER_UNKNOWN", "message": "No holder found for this account.",
                    "data": None, "billed": True}
        name = holder.get("HolderName", "")
        match = first_names_match(req.expected_name, name) if req.expected_name else None
        return {
            "status": "success",
            "error_code": None,
            "message": "Holder found.",
            "data": {"account_ref": req.account_ref, "holder_name": name, "name_match": match,
                     "opened_on": holder["OpenedOn"], "account_status": holder["AcctState"]},
            "billed": True,
        }
    finally:
        add_charge(x_account_id, x_txn_ref)


@app.get("/fees")
def fees(x_account_id: str = Header(...)):
    return [row for row in LEDGER if row["account_id"] == x_account_id]
