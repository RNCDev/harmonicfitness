"""What the routes read from a request at the site's edge: the client's address, the site's own origin, whether it's
served over https, and the in-memory throttle on sign-in and confirmation tries (0.111.0: moved out of api.py, which
the routes imported them from while it imported the routes).

The throttles and the caches in start.py and workouts.py live in this process's memory: the site runs one web
machine (fly.toml's min_machines_running, and no second is ever started by hand). A second one would halve every
limit's strength and split every cache; move the throttle to Postgres before running two."""
import collections
import threading
import time
from urllib.parse import urlsplit

from fastapi import Request

from . import config


class Throttle:
    """At most `limit` hits per key in a sliding window."""

    def __init__(self, limit: int, window: float, clock=time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self.hits: dict[str, collections.deque] = {}
        self.lock = threading.Lock()

    def _live(self, key: str) -> collections.deque:
        q = self.hits.setdefault(key, collections.deque())
        cutoff = self.clock() - self.window
        while q and q[0] <= cutoff:
            q.popleft()
        return q

    def full(self, key: str) -> bool:
        with self.lock:
            full = len(self._live(key)) >= self.limit
            if not self.hits[key]:
                del self.hits[key]
            return full

    def hit(self, key: str) -> None:
        with self.lock:
            if len(self.hits) >= 10_000:      # keep memory bounded: forget keys gone quiet
                for k in [k for k in self.hits if not self._live(k)]:
                    del self.hits[k]
            self._live(key).append(self.clock())


def address(request: Request) -> str:
    """The client's address: Fly's Fly-Client-IP (its proxy sets it), else the last X-Forwarded-For entry (the one
    our host's proxy added), else the socket's peer."""
    fly = request.headers.get("fly-client-ip", "").strip()
    if fly:
        return fly
    fwd = request.headers.get("x-forwarded-for", "")
    last = fwd.split(",")[-1].strip()
    return last or (request.client.host if request.client else "")


def origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}".lower()


def secure(settings: config.Settings) -> bool:
    return not settings.base_url.startswith(("http://localhost", "http://127.0.0.1"))
