
import json
import httpx
import threading

from concurrent.futures import ThreadPoolExecutor
from service import app as service_app
from common.envelope import envelope
from tests.helpers import assert_envelope
from provider import mock_provider

HEADERS = {"X-Account-Id": "cust_demo", "X-Txn-Ref": "TXN-1"}


def test_name_check_happy_path(service):
    response = service.post("/name-check", json={"account_ref": "30560018246KTPA"}, headers=HEADERS)
    body = assert_envelope(response, http_status=200, error_code=None, billed=True)
    assert body["data"]["holder_name"] == "ISHA VARGHESE"
    assert len(service.get("/fees", headers=HEADERS).json()) == 1


def test_provider_mode_switch(provider):
    provider.post("/_mode/outage")
    assert provider.post("/v3/holder/resolve", json={"acctRef": "30560018246KTPA"}).status_code == 503


def test_envelope_billed_and_replayed():
    first = envelope(None, "Found.", {"k": "v"})
    replay = envelope(None, "Found.", {"k": "v"}, billed=False, replayed=True)
    assert first.status_code == replay.status_code == 200
    assert json.loads(first.body) == {
        "status": "success",
        "error_code": None,
        "message": "Found.",
        "data": {"k": "v"},
        "billed": True,
    }
    assert json.loads(replay.body) == {
        **json.loads(first.body),
        "billed": False,
        "replayed": True,
    }


def test_alternate_provider_name_field(service):
    response = service.post(
        "/name-check",
        json={"account_ref": "30550012784KTPA"},
        headers={"X-Account-Id": "cust_demo", "X-Txn-Ref": "TXN-ALT"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["holder_name"] == "ISHA VARGHESE"


def test_m93_does_not_charge_customer(service):
    response = service.post(
        "/name-check",
        json={"account_ref": "80000000000HVLB"},
        headers={"X-Account-Id": "cust_demo", "X-Txn-Ref": "TXN-M93"},
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "REQUEST_REJECTED"
    assert response.json()["billed"] is False
    assert service.get("/fees", headers=HEADERS).json() == []


def test_duplicate_transaction_is_not_charged_twice(service, provider):
    headers = {"X-Account-Id": "cust_demo", "X-Txn-Ref": "TXN-DUP"}
    payload = {"account_ref": "30560018246KTPA"}

    first = service.post("/name-check", json=payload, headers=headers)
    second = service.post("/name-check", json=payload, headers=headers)

    assert first.status_code == second.status_code == 200
    assert len(service.get("/fees", headers=HEADERS).json()) == 1
    assert provider.get("/_usage").json()["billable_calls"] == 1

def test_same_transaction_different_body_returns_409(service):
    headers = {"X-Account-Id": "cust_demo", "X-Txn-Ref": "TXN-MISMATCH"}

    first = service.post(
        "/name-check",
        json={"account_ref": "30560018246KTPA"},
        headers=headers,
    )

    second = service.post(
        "/name-check",
        json={"account_ref": "30550012784KTPA"},
        headers=headers,
    )

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["error_code"] == "KEY_MISMATCH"

def test_provider_server_error_is_retried_once(service, monkeypatch):
    calls = {"count": 0}

    def fake_post(*args, **kwargs):
        calls["count"] += 1

        request = httpx.Request("POST", "http://provider/v3/holder/resolve")

        if calls["count"] == 1:
            return httpx.Response(500, request=request)

        return httpx.Response(
            200,
            request=request,
            json={
                "verdict": "DONE",
                "holder": {
                    "HolderName": "ISHA VARGHESE",
                    "OpenedOn": "14/08/2012",
                    "AcctState": "ACTIVE",
                },
            },
        )

    monkeypatch.setattr(service_app.http, "post", fake_post)

    response = service.post(
        "/name-check",
        json={"account_ref": "30560018246KTPA"},
        headers={
            "X-Account-Id": "cust_demo",
            "X-Txn-Ref": "TXN-RETRY",
        },
    )

    body = assert_envelope(
    response,
    http_status=200,
    error_code=None,
    billed=True,
)
    assert body["data"]["holder_name"] == "ISHA VARGHESE"
    assert calls["count"] == 2
    assert len(service.get("/fees", headers=HEADERS).json()) == 1

def test_provider_timeout_does_not_charge_customer(service, monkeypatch):
    def fake_post(*args, **kwargs):
        raise httpx.TimeoutException("Provider timed out")

    monkeypatch.setattr(service_app.http, "post", fake_post)

    response = service.post(
        "/name-check",
        json={"account_ref": "30560018246KTPA"},
        headers={
            "X-Account-Id": "cust_demo",
            "X-Txn-Ref": "TXN-TIMEOUT",
        },
    )

    assert response.status_code == 504
    assert response.json()["error_code"] == "FEED_TIMEOUT"
    assert response.json()["billed"] is False
    assert service.get("/fees", headers=HEADERS).json() == []

def test_missing_holder_field_is_not_billable(service, monkeypatch):
    class FakeResponse:
        status_code = 200

        def json(self):
            return {"verdict": "DONE"}

    monkeypatch.setattr(
        service_app,
        "call_provider_with_retry",
        lambda account_ref, repeat_guard: (FakeResponse(), None),
    )

    response = service.post(
        "/name-check",
        json={"account_ref": "30560018246KTPA"},
        headers={
            "X-Account-Id": "cust_demo",
            "X-Txn-Ref": "TXN-MISSING-HOLDER",
        },
    )

    assert response.status_code == 502
    assert response.json()["error_code"] == "FEED_FAULT"
    assert response.json()["billed"] is False
    assert service.get("/fees", headers=HEADERS).json() == []

def test_service_invalid_account_ref_returns_400(service):
    response = service.post(
        "/name-check",
        json={"account_ref": "INVALID"},
        headers=HEADERS,
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "REQUEST_REJECTED"
    assert response.json()["billed"] is False


def test_service_missing_account_id_returns_400(service):
    response = service.post(
        "/name-check",
        json={"account_ref": "30560018246KTPA"},
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "REQUEST_REJECTED"
    assert response.json()["billed"] is False


def test_service_invalid_json_returns_400(service):
    response = service.post(
        "/name-check",
        content="{invalid json",
        headers=HEADERS,
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "REQUEST_REJECTED"
    assert response.json()["billed"] is False

def test_real_provider_retry_charges_only_once(service, provider):
    class DeterministicRng:
        def __init__(self):
            self.values = iter([0.0, 0.9])

        def random(self):
            return next(self.values)

        def uniform(self, a, b):
            return a

    provider.post("/_mode/flaky")
    mock_provider.state["rng"] = DeterministicRng()

    response = service.post(
        "/name-check",
        json={"account_ref": "30560018246KTPA"},
        headers={
            "X-Account-Id": "cust_retry_real",
            "X-Txn-Ref": "TXN-REAL-RETRY",
        },
    )

    assert response.status_code == 200
    assert response.json()["billed"] is True
    assert provider.get("/_usage").json()["billable_calls"] == 1
    assert len(service.get(
        "/fees",
        headers={"X-Account-Id": "cust_retry_real"},
    ).json()) == 1

def test_different_customers_are_not_blocked_by_provider_call(service, monkeypatch):
    first_started = threading.Event()
    release_first = threading.Event()

    def fake_post(*args, **kwargs):
        account_ref = kwargs["json"]["acctRef"]

        if account_ref == "30560018246KTPA":
            first_started.set()
            release_first.wait(timeout=4)

        request = httpx.Request("POST", "http://provider/v3/holder/resolve")
        return httpx.Response(
            200,
            request=request,
            json={
                "verdict": "DONE",
                "holder": {
                    "HolderName": "ISHA VARGHESE",
                    "OpenedOn": "14/08/2012",
                    "AcctState": "ACTIVE",
                },
            },
        )

    monkeypatch.setattr(service_app.http, "post", fake_post)

    def send_request(account_id, txn_ref, account_ref):
        return service.post(
            "/name-check",
            json={"account_ref": account_ref},
            headers={"X-Account-Id": account_id, "X-Txn-Ref": txn_ref},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(
            send_request, "customer_one", "TXN-ONE", "30560018246KTPA"
        )

        assert first_started.wait(timeout=2)

        try:
            second = pool.submit(
                send_request, "customer_two", "TXN-TWO", "30560018247KTPA"
            )
            second_response = second.result(timeout=2)
        finally:
            release_first.set()

        first_response = first.result(timeout=3)

    assert first_response.status_code == 200
    assert second_response.status_code == 200

def test_service_rejects_whitespace_account_id(service):
    response = service.post(
        "/name-check",
        json={"account_ref": "30560018246KTPA"},
        headers={"X-Account-Id": "   ", "X-Txn-Ref": "TXN-BLANK-ID"},
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "REQUEST_REJECTED"
    assert response.json()["billed"] is False


def test_service_rejects_whitespace_transaction_ref(service):
    response = service.post(
        "/name-check",
        json={"account_ref": "30560018246KTPA"},
        headers={"X-Account-Id": "cust_blank_txn", "X-Txn-Ref": "   "},
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "REQUEST_REJECTED"
    assert response.json()["billed"] is False


def test_service_blank_holder_name_is_not_billable(service, monkeypatch):
    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "verdict": "DONE",
                "holder": {
                    "HolderName": "   ",
                    "OpenedOn": "14/08/2012",
                    "AcctState": "ACTIVE",
                },
            }

    monkeypatch.setattr(
        service_app,
        "call_provider_with_retry",
        lambda account_ref, repeat_guard: (FakeResponse(), None),
    )

    response = service.post(
        "/name-check",
        json={"account_ref": "30560018246KTPA"},
        headers={
            "X-Account-Id": "cust_blank_name",
            "X-Txn-Ref": "TXN-BLANK-NAME",
        },
    )

    assert response.status_code == 502
    assert response.json()["error_code"] == "FEED_FAULT"
    assert response.json()["billed"] is False
    assert service.get(
        "/fees",
        headers={"X-Account-Id": "cust_blank_name"},
    ).json() == []