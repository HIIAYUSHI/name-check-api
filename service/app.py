
"""Name check service with customer idempotency and provider repeat protection."""

import hashlib
import logging
import os
import re
import threading
import time
import uuid

import httpx
from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

PROVIDER_URL = os.environ.get("PROVIDER_URL", "http://127.0.0.1:9000")
PRICE_PER_CHECK = 2.50

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("namecheck")

app = FastAPI(title="Name check service v1")
http = httpx.Client(timeout=2)

LEDGER: list[dict] = []
IDEMPOTENCY: dict[tuple[str, str], tuple[dict, dict]] = {}

IDEMPOTENCY_LOCK = threading.RLock()
REQUEST_LOCKS = {}

ACCOUNT_REF_PATTERN = re.compile(r"^[0-9]{11}[A-Z]{4}$")


class NameCheckRequest(BaseModel):
    account_ref: str
    expected_name: str | None = None


def error_response(
    error_code: str,
    message: str,
    status_code: int,
) -> JSONResponse:
    return JSONResponse(
        {
            "status": "error",
            "error_code": error_code,
            "message": message,
            "data": None,
            "billed": False,
        },
        status_code=status_code,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    return error_response(
        "REQUEST_REJECTED",
        "The request is invalid or required information is missing.",
        400,
    )


def vendor_failure(billed: bool = False) -> JSONResponse:
    return JSONResponse(
        {
            "status": "error",
            "error_code": "FEED_FAULT",
            "message": "The bank source did not give a usable answer.",
            "data": None,
            "billed": billed,
        },
        status_code=502,
    )


def add_charge(account_id: str, txn_ref: str | None) -> None:
    with IDEMPOTENCY_LOCK:
        LEDGER.append({
            "account_id": account_id,
            "txn_ref": txn_ref,
            "amount": PRICE_PER_CHECK,
        })

    log.info("charge_added amount=%.2f", PRICE_PER_CHECK)


def first_names_match(expected: str, actual: str) -> bool:
    expected_parts = expected.strip().split()
    actual_parts = actual.strip().split()

    if not expected_parts or not actual_parts:
        return False

    return expected_parts[0].upper() == actual_parts[0].upper()


def provider_repeat_guard(account_id: str, txn_ref: str | None) -> str:
    if txn_ref:
        raw_key = f"{account_id}:{txn_ref}"
        digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        return f"namecheck-{digest}"

    return f"namecheck-{uuid.uuid4().hex}"


def call_provider_with_retry(account_ref: str, repeat_guard: str):
    """Call the provider within an 8-second total budget."""

    total_budget = 8.0
    attempt_timeout = 2.0
    retry_delay = 0.2
    started = time.monotonic()
    last_error = None

    while True:
        remaining = total_budget - (time.monotonic() - started)

        if remaining <= 0:
            break

        try:
            response = http.post(
                f"{PROVIDER_URL}/v3/holder/resolve",
                json={"acctRef": account_ref},
                headers={"X-Replay-Token": repeat_guard},
                timeout=min(attempt_timeout, remaining),
            )

            if response.status_code == 429:
                return response, "throttled"

            if response.status_code >= 500:
                last_error = "provider_error"
            else:
                try:
                    response.json()
                except ValueError:
                    return response, "invalid_response"

                return response, None

        except httpx.TimeoutException:
            last_error = "timeout"

        except httpx.RequestError:
            last_error = "connection_error"

        remaining = total_budget - (time.monotonic() - started)

        if remaining <= retry_delay:
            break

        time.sleep(retry_delay)

    if last_error == "timeout":
        return None, "timeout"

    if last_error == "connection_error":
        return None, "connection_error"

    return None, "provider_error"


@app.post("/name-check")
def name_check(
    req: NameCheckRequest,
    x_account_id: str = Header(...),
    x_txn_ref: str | None = Header(None),
):
    x_account_id = x_account_id.strip()

    if not x_account_id:
        return error_response(
            "REQUEST_REJECTED",
            "X-Account-Id must not be blank.",
            400,
        )

    if x_txn_ref is not None:
        x_txn_ref = x_txn_ref.strip()
        if not x_txn_ref:
            return error_response(
                "REQUEST_REJECTED",
                "X-Txn-Ref must not be blank.",
                400,
            )

    account_ref = req.account_ref.strip().upper()

    if not ACCOUNT_REF_PATTERN.fullmatch(account_ref):
        return error_response(
            "REQUEST_REJECTED",
            "The account reference format is invalid.",
            400,
        )

    request_body = {
        "account_ref": account_ref,
        "expected_name": req.expected_name,
    }

    # Do not log customer identifiers or account details.
    log.info("incoming name-check request")

    cache_key = (x_account_id, x_txn_ref) if x_txn_ref else None

    with IDEMPOTENCY_LOCK:
        request_lock = (
            REQUEST_LOCKS.setdefault(cache_key, threading.Lock())
            if cache_key
            else threading.Lock()
        )

    with request_lock:
        with IDEMPOTENCY_LOCK:
            if cache_key and cache_key in IDEMPOTENCY:
                previous_request, previous_response = IDEMPOTENCY[cache_key]

                if previous_request != request_body:
                    return error_response(
                        "KEY_MISMATCH",
                        "This transaction reference was already used with a different request.",
                        409,
                    )

                replay = dict(previous_response)
                replay["billed"] = False
                replay["replayed"] = True
                return replay

        started = time.monotonic()
        repeat_guard = provider_repeat_guard(x_account_id, x_txn_ref)

        resp, provider_error = call_provider_with_retry(
            account_ref,
            repeat_guard,
        )

        if provider_error == "timeout":
            log.warning("provider_timeout")
            return error_response(
                "FEED_TIMEOUT",
                "The bank source timed out.",
                504,
            )

        if provider_error == "connection_error":
            log.warning("provider_offline")
            return error_response(
                "FEED_OFFLINE",
                "The bank source is unavailable.",
                503,
            )

        if provider_error == "throttled":
            return error_response(
                "SLOW_DOWN",
                "The bank source is temporarily throttling requests.",
                429,
            )

        if provider_error is not None or resp is None:
            return vendor_failure()

        log.info(
            "vendor_reply http=%s ms=%d",
            resp.status_code,
            int((time.monotonic() - started) * 1000),
        )

        if resp.status_code == 429:
            return error_response(
                "SLOW_DOWN",
                "The bank source is temporarily throttling requests.",
                429,
            )

        if resp.status_code != 200:
            return vendor_failure()

        try:
            reply = resp.json()

            if not isinstance(reply, dict):
                return vendor_failure()

            if reply.get("verdict") == "FAIL":
                if reply.get("reason") == "M17":
                    return error_response(
                        "REQUEST_REJECTED",
                        "The account reference was rejected.",
                        400,
                    )

                if reply.get("reason") == "M93":
                    return error_response(
                        "REQUEST_REJECTED",
                        "The provider rejected the account reference.",
                        400,
                    )

                log.warning(
                    "provider_rejected reason=%s",
                    reply.get("reason"),
                )
                return vendor_failure()

            if reply.get("verdict") != "DONE":
                return vendor_failure()

            if "holder" not in reply:
                return vendor_failure()

            holder = reply["holder"]

            if holder is None:
                result = {
                    "status": "success",
                    "error_code": "HOLDER_UNKNOWN",
                    "message": "No holder found for this account.",
                    "data": None,
                    "billed": True,
                }
            else:
                if not isinstance(holder, dict):
                    return vendor_failure()

                name = (
                    holder.get("HolderName")
                    or holder.get("accountHolder")
                    or ""
                )

                if not isinstance(name, str) or not name.strip():
                    return vendor_failure()

                name = name.strip()
                expected = req.expected_name or ""

                match = (
                    first_names_match(expected, name)
                    if expected.strip()
                    else None
                )

                opened_on = holder.get("OpenedOn")
                account_status = holder.get("AcctState")

                if not isinstance(opened_on, str) or not opened_on.strip():
                    return vendor_failure()

                if not isinstance(account_status, str) or not account_status.strip():
                    return vendor_failure()

                result = {
                    "status": "success",
                    "error_code": None,
                    "message": "Holder found.",
                    "data": {
                        "account_ref": account_ref,
                        "holder_name": name,
                        "name_match": match,
                        "opened_on": opened_on,
                        "account_status": account_status,
                    },
                    "billed": True,
                }

            add_charge(x_account_id, x_txn_ref)

            if cache_key:
                with IDEMPOTENCY_LOCK:
                    IDEMPOTENCY[cache_key] = (
                        request_body,
                        dict(result),
                    )

            return result

        except (ValueError, TypeError, KeyError):
            log.warning("invalid_provider_response")
            return vendor_failure()


@app.get("/fees")
def fees(x_account_id: str = Header(...)):
    x_account_id = x_account_id.strip()

    if not x_account_id:
        return error_response(
            "REQUEST_REJECTED",
            "X-Account-Id must not be blank.",
            400,
        )

    with IDEMPOTENCY_LOCK:
        return [
            row.copy()
            for row in LEDGER
            if row["account_id"] == x_account_id
        ]
