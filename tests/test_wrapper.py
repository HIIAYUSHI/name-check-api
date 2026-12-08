import httpx
from wrapper import app as wrapper_app
from tests.helpers import assert_envelope


HEADERS = {
    "X-Account-Id": "cust_wrapper",
    "Idempotency-Key": "WRAP-001",
}


def test_wrapper_happy_path(wrapper):
    response = wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
        headers=HEADERS,
    )

    body = assert_envelope(
        response,
        http_status=200,
        error_code=None,
        billed=True,
    )

    assert body["data"]["holder_name"] == "ISHA VARGHESE"
    assert body["data"]["opened_on"] == "2012-08-14"
    assert body["data"]["account_ref"] == "***********KTPA"


def test_wrapper_invalid_account_ref(wrapper):
    response = wrapper.post(
        "/v1/check",
        json={"account_ref": "INVALID"},
        headers=HEADERS,
    )

    assert response.status_code == 400
    assert response.json()["error_code"] == "REQUEST_REJECTED"
    assert response.json()["billed"] is False


def test_wrapper_idempotency_replay(wrapper):
    first = wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
        headers=HEADERS,
    )

    second = wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
        headers=HEADERS,
    )

    assert first.status_code == second.status_code == 200
    assert first.json()["billed"] is True
    assert second.json()["billed"] is False
    assert second.json()["replayed"] is True


def test_wrapper_same_key_different_body(wrapper):
    first = wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
        headers=HEADERS,
    )

    second = wrapper.post(
        "/v1/check",
        json={"account_ref": "30550012784KTPA"},
        headers=HEADERS,
    )

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["error_code"] == "KEY_MISMATCH"


def test_wrapper_usage(wrapper):
    wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
        headers=HEADERS,
    )

    response = wrapper.get(
        "/v1/usage",
        headers={"X-Account-Id": "cust_wrapper"},
    )

    assert response.status_code == 200

    entries = response.json()

    assert len(entries) == 1
    assert entries[0]["account_id"] == "cust_wrapper"
    assert entries[0]["amount"] == "2.50"

def test_wrapper_missing_account_id_returns_envelope(wrapper):
    response = wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
    )

    assert response.status_code == 400
    body = response.json()

    assert body["status"] == "error"
    assert body["error_code"] == "REQUEST_REJECTED"
    assert body["data"] is None
    assert body["billed"] is False

def test_wrapper_invalid_body_returns_envelope(wrapper):
    response = wrapper.post(
        "/v1/check",
        content="not-json",
        headers={
            "X-Account-Id": "cust_wrapper",
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 400
    body = response.json()

    assert body["error_code"] == "REQUEST_REJECTED"
    assert body["data"] is None
    assert body["billed"] is False

def test_wrapper_holder_unknown_is_billable(wrapper):
    response = wrapper.post(
        "/v1/check",
        json={"account_ref": "70000012784KTPA"},
        headers={
            "X-Account-Id": "cust_wrapper",
            "Idempotency-Key": "WRAP-UNKNOWN",
        },
    )

    body = assert_envelope(
        response,
        http_status=200,
        error_code="HOLDER_UNKNOWN",
        billed=True,
    )

    assert body["data"] is None

def test_wrapper_provider_rejection_is_not_billable(wrapper):
    response = wrapper.post(
        "/v1/check",
        json={"account_ref": "80000012784KTPA"},
        headers={
            "X-Account-Id": "cust_wrapper",
            "Idempotency-Key": "WRAP-REJECT",
        },
    )

    body = assert_envelope(
        response,
        http_status=400,
        error_code="REQUEST_REJECTED",
        billed=False,
    )

    assert body["data"] is None

def test_wrapper_retries_provider_server_error(wrapper, monkeypatch):
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(kwargs["headers"]["X-Repeat-Guard"])
        request = httpx.Request("POST", "http://provider/v3/holder/resolve")

        if len(calls) == 1:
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

    monkeypatch.setattr(wrapper_app.http, "post", fake_post)

    response = wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
        headers={
            "X-Account-Id": "cust_retry",
            "Idempotency-Key": "WRAP-RETRY",
        },
    )

    assert response.status_code == 200
    assert response.json()["billed"] is True
    assert len(calls) == 2
    assert calls[0] == calls[1]

    usage = wrapper.get(
        "/v1/usage",
        headers={"X-Account-Id": "cust_retry"},
    )

    assert len(usage.json()) == 1
def test_wrapper_provider_throttle_is_not_billable(wrapper, monkeypatch):
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        request = httpx.Request("POST", "http://provider/v3/holder/resolve")
        return httpx.Response(429, request=request)

    monkeypatch.setattr(wrapper_app.http, "post", fake_post)

    response = wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
        headers={
            "X-Account-Id": "cust_throttle",
            "Idempotency-Key": "WRAP-THROTTLE",
        },
    )

    assert response.status_code == 429
    assert response.json()["error_code"] == "SLOW_DOWN"
    assert response.json()["billed"] is False
    assert len(calls) == 1

    usage = wrapper.get(
        "/v1/usage",
        headers={"X-Account-Id": "cust_throttle"},
    )

    assert usage.json() == []

def test_wrapper_provider_offline_is_not_billable(wrapper, monkeypatch):
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        request = httpx.Request("POST", "http://provider/v3/holder/resolve")
        raise httpx.ConnectError("Provider unavailable", request=request)

    monkeypatch.setattr(wrapper_app.http, "post", fake_post)

    response = wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
        headers={
            "X-Account-Id": "cust_offline",
            "Idempotency-Key": "WRAP-OFFLINE",
        },
    )

    assert response.status_code == 503
    assert response.json()["error_code"] == "FEED_OFFLINE"
    assert response.json()["billed"] is False
    assert len(calls) > 0

    usage = wrapper.get(
        "/v1/usage",
        headers={"X-Account-Id": "cust_offline"},
    )

    assert usage.json() == []

def test_wrapper_provider_timeout_is_not_billable(wrapper, monkeypatch):
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        request = httpx.Request("POST", "http://provider/v3/holder/resolve")
        raise httpx.TimeoutException("Provider timed out", request=request)

    monkeypatch.setattr(wrapper_app.http, "post", fake_post)

    response = wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
        headers={
            "X-Account-Id": "cust_timeout",
            "Idempotency-Key": "WRAP-TIMEOUT",
        },
    )

    assert response.status_code == 504
    assert response.json()["error_code"] == "FEED_TIMEOUT"
    assert response.json()["billed"] is False
    assert len(calls) > 0

    usage = wrapper.get(
        "/v1/usage",
        headers={"X-Account-Id": "cust_timeout"},
    )

    assert usage.json() == []

def test_wrapper_missing_holder_field_is_not_billable(wrapper, monkeypatch):
    def fake_post(*args, **kwargs):
        request = httpx.Request(
            "POST",
            "http://provider/v3/holder/resolve",
        )
        return httpx.Response(
            200,
            request=request,
            json={"verdict": "DONE"},
        )

    monkeypatch.setattr(wrapper_app.http, "post", fake_post)

    response = wrapper.post(
        "/v1/check",
        json={"account_ref": "30560018246KTPA"},
        headers={
            "X-Account-Id": "cust_missing_holder",
            "Idempotency-Key": "WRAP-MISSING-HOLDER",
        },
    )

    assert response.status_code == 502
    assert response.json()["error_code"] == "FEED_FAULT"
    assert response.json()["billed"] is False

    usage = wrapper.get(
        "/v1/usage",
        headers={"X-Account-Id": "cust_missing_holder"},
    )

    assert usage.json() == []

