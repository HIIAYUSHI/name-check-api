import os
import re
import hashlib
import threading
import uuid
import logging
import time

import httpx
from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from common.envelope import envelope

PROVIDER_URL = os.environ.get(
    "PROVIDER_URL",
    "http://127.0.0.1:9000"
)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("wrapper")

app = FastAPI(title="Account Holder Verification API")

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    return envelope(
        "REQUEST_REJECTED",
        "The request is invalid or required information is missing.",
        billed=False,
    )

http = httpx.Client(timeout=2)

PRICE_PER_CHECK = 2.50

LEDGER = []
IDEMPOTENCY = {}

LOCK = threading.RLock()

ACCOUNT_REF_PATTERN = re.compile(r"^[0-9]{11}[A-Z]{4}$")


def provider_repeat_guard(account_id, idempotency_key):
    raw = f"{account_id}:{idempotency_key or uuid.uuid4().hex}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"wrapper-{digest}"


def call_provider_with_retry(account_ref, repeat_guard):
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
                headers={"X-Repeat-Guard": repeat_guard},
                timeout=min(attempt_timeout, remaining),
            )

            if response.status_code == 429:
                return response, "throttled"

            if response.status_code >= 500:
                last_error = "provider_error"

            else:
                try:
                    body = response.json()
                except ValueError:
                    return response, "invalid_response"

                if (
                    isinstance(body, dict)
                    and body.get("verdict") == "FAIL"
                    and body.get("reason") == "M17"
                ):
                    last_error = "provider_error"
                else:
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

def add_charge(account_id):
    LEDGER.append({
        "account_id": account_id,
        "amount": "2.50",
    })


def error_response(code, message):
    return envelope(
        code,
        message,
        billed=False,
    )


@app.post("/v1/check")
def check_account(
    payload: dict,
    x_account_id: str = Header(...),
    idempotency_key: str | None = Header(None),
):
    account_ref = payload.get("account_ref")

    if not isinstance(account_ref, str):
        return error_response(
            "REQUEST_REJECTED",
            "A valid account reference is required.",
        )

    account_ref = account_ref.strip().upper()

    if not ACCOUNT_REF_PATTERN.fullmatch(account_ref):
        return error_response(
            "REQUEST_REJECTED",
            "The account reference format is invalid.",
        )

    request_body = dict(payload)
    request_body["account_ref"] = account_ref

    cache_key = (
        (x_account_id, idempotency_key)
        if idempotency_key
        else None
    )

    with LOCK:
        if cache_key and cache_key in IDEMPOTENCY:
            old_request, old_response = IDEMPOTENCY[cache_key]

            if old_request != request_body:
                return error_response(
                    "KEY_MISMATCH",
                    "The idempotency key was used with a different request.",
                )

            replay = dict(old_response)
            replay["billed"] = False
            replay["replayed"] = True

            return JSONResponse(
                replay,
                status_code=200,
            )

        repeat_guard = provider_repeat_guard(
            x_account_id,
            idempotency_key,
        )

        response, provider_error = call_provider_with_retry(
            account_ref,
            repeat_guard,
        )

        if provider_error == "timeout":
            return error_response(
                "FEED_TIMEOUT",
                "The bank source timed out.",
            )

        if provider_error == "connection_error":
            return error_response(
                "FEED_OFFLINE",
                "The bank source is unavailable.",
            )

        if provider_error == "throttled":
            return error_response(
                "SLOW_DOWN",
                "The bank source is temporarily throttling requests.",
            )

        if provider_error is not None or response is None:
            return error_response(
                "FEED_FAULT",
                "The bank source returned an error.",
            )




        if response.status_code >= 500:
            return error_response(
                "FEED_FAULT",
                "The bank source returned an error.",
            )

        if response.status_code != 200:
            return error_response(
                "FEED_FAULT",
                "The bank source returned an unusable response.",
            )

        try:
            result = response.json()

            if not isinstance(result, dict):
                raise ValueError("Invalid provider response")

            if result.get("verdict") == "FAIL":
                if result.get("reason") == "M93":
                    return error_response(
                        "REQUEST_REJECTED",
                        "The provider rejected the account reference.",
                    )

                return error_response(
                    "FEED_FAULT",
                    "The bank source could not process the request.",
                )

            if result.get("verdict") != "DONE":
                raise ValueError("Unexpected provider verdict")

            if "holder" not in result:
                raise ValueError("Missing holder field") 
            holder = result["holder"]

            if holder is None:
                answer = envelope(
                    "HOLDER_UNKNOWN",
                    "No holder found for this account.",
                    billed=True,
                )
            else:
                if not isinstance(holder, dict):
                    raise ValueError("Invalid holder data")

                name = holder.get("HolderName") or holder.get("accountHolder")
                opened_on = holder.get("OpenedOn")
                account_status = holder.get("AcctState")

                if not all(isinstance(value, str) and value for value in (
                    name,
                    opened_on,
                    account_status,
                )):
                    raise ValueError("Incomplete holder data")

                from datetime import datetime

                opened_on = datetime.strptime(
                    opened_on,
                    "%d/%m/%Y",
                ).strftime("%Y-%m-%d")

                answer = envelope(
                    None,
                    "Holder found.",
                    {
                        "account_ref": account_ref[-4:].rjust(15, "*"),
                        "holder_name": name,
                        "opened_on": opened_on,
                        "account_status": account_status,
                    },
                    billed=True,
                )

            body = answer.body
            import json
            answer_body = json.loads(body)

            add_charge(x_account_id)

            if cache_key:
                IDEMPOTENCY[cache_key] = (
                    request_body,
                    dict(answer_body),
                )

            return answer

        except (ValueError, TypeError, KeyError):
            log.exception("Invalid provider response")
            return error_response(
                "FEED_FAULT",
                "The bank source returned an unusable response.",
            )


@app.get("/v1/usage")
def usage(x_account_id: str = Header(...)):
    with LOCK:
        return [
            row.copy()
            for row in LEDGER
            if row["account_id"] == x_account_id
        ]