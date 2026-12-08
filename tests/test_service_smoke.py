
import json
import httpx

from service import app as service_app
from common.envelope import envelope
from tests.helpers import assert_envelope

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
