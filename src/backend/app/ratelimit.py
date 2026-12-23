"""Rate limiting (DIP-51): a sliding window per key, in memory.

`enforce(name, key, limit)` allows `limit` requests per `WINDOW_SECONDS` for one key and raises a
429 `HTTPException` with a `Retry-After` header for the next one. Used as dependencies:

- authentication (`POST /auth/register`, `/auth/login`): the key is the client address, so one
  address cannot try passwords or create accounts without end;
- the advisor (`POST /advisor/ask`): the key is the signed-in account, because every call costs a
  language model request.

State is kept per process, in memory only: keys are never written to a log or a database, and a
restart clears them. With several workers each has its own counters, so the effective limit is
per worker; put a shared limiter (a gateway or Redis) in front for a hard global limit. Behind a
reverse proxy the client address is the proxy's unless the server is told to trust its header.
"""

import threading
import time
from collections import deque
from typing import Callable, Deque, Dict, Tuple

from fastapi import HTTPException, Request, status

WINDOW_SECONDS = 60
MAX_KEYS = 10_000  # the oldest keys are dropped beyond this, so memory stays bounded

_lock = threading.Lock()
_hits: Dict[Tuple[str, str], Deque[float]] = {}
_now: Callable[[], float] = time.monotonic


def reset() -> None:
    """Forget every counter (tests)."""
    with _lock:
        _hits.clear()


def enforce(name: str, key: str, limit: int, window: int = WINDOW_SECONDS) -> None:
    """Count one request; raise 429 if the key already made `limit` in the last `window` seconds.
    A limit below 1 turns the limit off."""
    if limit < 1:
        return
    now = _now()
    with _lock:
        hits = _hits.setdefault((name, key), deque())
        while hits and now - hits[0] >= window:
            hits.popleft()
        if len(hits) >= limit:
            retry = max(1, int(window - (now - hits[0]) + 0.999))
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests; try again in %d seconds" % retry,
                headers={"Retry-After": str(retry)},
            )
        hits.append(now)
        if len(_hits) > MAX_KEYS:
            for stale in [k for k, v in _hits.items() if not v or now - v[-1] >= window][:1000]:
                _hits.pop(stale, None)
            while len(_hits) > MAX_KEYS:
                _hits.pop(next(iter(_hits)))


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"
