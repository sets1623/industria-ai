import pytest
from fastapi import HTTPException, Request

from app.core.rate_limit import enforce_rate_limit, reset_rate_limits


def make_request(ip="203.0.113.10"):
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/",
            "headers": [(b"cf-connecting-ip", ip.encode())],
            "client": ("127.0.0.1", 1234),
            "server": ("testserver", 80),
            "scheme": "http",
            "query_string": b"",
        }
    )


def test_login_rate_limit_allows_five_attempts():
    reset_rate_limits()
    request = make_request()

    for _ in range(5):
        enforce_rate_limit(request, "login", max_requests=5)


def test_login_rate_limit_blocks_sixth_attempt():
    reset_rate_limits()
    request = make_request()

    for _ in range(5):
        enforce_rate_limit(request, "login", max_requests=5)

    with pytest.raises(HTTPException) as error:
        enforce_rate_limit(request, "login", max_requests=5)

    assert error.value.status_code == 429
    assert error.value.headers["Retry-After"]


def test_registration_rate_limit_blocks_fourth_attempt():
    reset_rate_limits()
    request = make_request()

    for _ in range(3):
        enforce_rate_limit(request, "register", max_requests=3)

    with pytest.raises(HTTPException) as error:
        enforce_rate_limit(request, "register", max_requests=3)

    assert error.value.status_code == 429


def test_rate_limits_are_separate_for_different_ips():
    reset_rate_limits()

    first_ip = make_request("203.0.113.10")
    second_ip = make_request("203.0.113.11")

    for _ in range(5):
        enforce_rate_limit(first_ip, "login", max_requests=5)

    enforce_rate_limit(second_ip, "login", max_requests=5)
