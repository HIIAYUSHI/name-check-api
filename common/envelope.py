"""Standard response envelope and error codes shared by every API we expose."""

from fastapi.responses import JSONResponse

HTTP_STATUS = {
    None: 200,
    "HOLDER_UNKNOWN": 200,
    "REQUEST_REJECTED": 400,
    "KEY_MISMATCH": 409,
    "SLOW_DOWN": 429,
    "FEED_FAULT": 502,
    "FEED_OFFLINE": 503,
    "FEED_TIMEOUT": 504,
}
SUCCESS_CODES = (None, "HOLDER_UNKNOWN")


def envelope(error_code: str | None, message: str, data: dict | None = None, *,
             billed: bool | None = None, replayed: bool = False) -> JSONResponse:
    if error_code not in HTTP_STATUS:
        raise ValueError(f"unknown error_code {error_code!r}")
    status = "success" if error_code in SUCCESS_CODES else "error"
    body = {
        "status": status,
        "error_code": error_code,
        "message": message,
        "data": data if status == "success" else None,
        "billed": status == "success" if billed is None else billed,
    }
    if replayed:
        body["replayed"] = True
    return JSONResponse(body, status_code=HTTP_STATUS[error_code])
