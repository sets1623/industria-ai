from collections import deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request


_attempts: dict[tuple[str, str], deque[float]] = {}
_lock = Lock()
MAX_TRACKED_CLIENTS = 10000


def get_client_identifier(request: Request) -> str:
    cloudflare_ip = request.headers.get("cf-connecting-ip")

    if cloudflare_ip and cloudflare_ip.strip():
        return cloudflare_ip.strip()

    if request.client:
        return request.client.host

    return "unknown"


def enforce_rate_limit(
    request: Request,
    action: str,
    max_requests: int,
    window_seconds: int = 60,
) -> None:
    key = (action, get_client_identifier(request))
    now = monotonic()

    with _lock:
        timestamps = _attempts.get(key)

        if timestamps is not None:
            while timestamps and now - timestamps[0] >= window_seconds:
                timestamps.popleft()

            if not timestamps:
                del _attempts[key]
                timestamps = None

        if timestamps is None:
            if len(_attempts) >= MAX_TRACKED_CLIENTS:
                for stale_key, stale_timestamps in list(_attempts.items()):
                    while (
                        stale_timestamps
                        and now - stale_timestamps[0] >= window_seconds
                    ):
                        stale_timestamps.popleft()

                    if not stale_timestamps:
                        del _attempts[stale_key]

                if len(_attempts) >= MAX_TRACKED_CLIENTS:
                    raise HTTPException(
                        status_code=429,
                        detail="Rate limiter is temporarily busy. Please try again later.",
                        headers={"Retry-After": str(window_seconds)},
                    )

            timestamps = deque()
            _attempts[key] = timestamps

        if len(timestamps) >= max_requests:
            retry_after = max(
                1,
                int(window_seconds - (now - timestamps[0])),
            )

            raise HTTPException(
                status_code=429,
                detail="Too many attempts. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )

        timestamps.append(now)


def reset_rate_limits() -> None:
    with _lock:
        _attempts.clear()
