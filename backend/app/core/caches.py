"""Thread-safe app-scoped TTL & LRU caches and `Server-Timing` header builder.

All cache instances live on `app.state` (initialized inside FastAPI `lifespan`) — never as
module-level singletons — so test apps and outage probes remain completely isolated.
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Generic, Hashable, TypeVar

K = TypeVar("K", bound=Hashable)
V = TypeVar("V")
T = TypeVar("T")


class CatalogTTLCache(Generic[T]):
    """Thread-safe single-value TTL cache for the immutable `CatalogSnapshot`."""

    def __init__(self, ttl_seconds: float = 300.0) -> None:
        self._ttl_seconds = max(0.0, float(ttl_seconds))
        self._lock = threading.Lock()
        self._value: T | None = None
        self._expires_at: float = 0.0
        self.hits: int = 0
        self.misses: int = 0

    @property
    def ttl_seconds(self) -> float:
        return self._ttl_seconds

    def prime(self, value: T) -> None:
        with self._lock:
            if self._ttl_seconds > 0:
                self._value = value
                self._expires_at = time.monotonic() + self._ttl_seconds

    def invalidate(self) -> None:
        with self._lock:
            self._value = None
            self._expires_at = 0.0

    def get_or_load(self, loader: Callable[[], T]) -> tuple[T, bool]:
        """Return `(value, is_cache_hit)`."""
        now = time.monotonic()
        with self._lock:
            if self._value is not None and now < self._expires_at:
                self.hits += 1
                return self._value, True

        # Load outside or inside lock? Inside lock prevents thundering-herd Neon queries on cold start!
        with self._lock:
            now = time.monotonic()
            if self._value is not None and now < self._expires_at:
                self.hits += 1
                return self._value, True
            fresh = loader()
            self.misses += 1
            if self._ttl_seconds > 0:
                self._value = fresh
                self._expires_at = time.monotonic() + self._ttl_seconds
            return fresh, False


class ThreadSafeLRUCache(Generic[K, V]):
    """Bounded thread-safe LRU cache keyed by `(request_id, ...)`."""

    def __init__(self, max_size: int = 256) -> None:
        self._max_size = max(1, int(max_size))
        self._lock = threading.Lock()
        self._store: OrderedDict[K, V] = OrderedDict()
        self.hits: int = 0
        self.misses: int = 0

    def get(self, key: K) -> tuple[V | None, bool]:
        with self._lock:
            if key not in self._store:
                self.misses += 1
                return None, False
            self._store.move_to_end(key)
            self.hits += 1
            return self._store[key], True

    def set(self, key: K, value: V) -> None:
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = value
            while len(self._store) > self._max_size:
                self._store.popitem(last=False)

    def invalidate(self) -> None:
        with self._lock:
            self._store.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)


class ServerTimingBuilder:
    """Formats standard RFC 6797 / W3C `Server-Timing` header entries in milliseconds."""

    def __init__(self) -> None:
        self._start = time.perf_counter()
        self._entries: list[str] = []

    def add(self, name: str, duration_seconds: float, desc: str | None = None) -> None:
        dur_ms = max(0.0, duration_seconds * 1000.0)
        if desc:
            self._entries.append(f'{name};dur={dur_ms:.2f};desc="{desc}"')
        else:
            self._entries.append(f"{name};dur={dur_ms:.2f}")

    def render(self, *, include_total: bool = True) -> str:
        parts = list(self._entries)
        if include_total:
            total_ms = max(0.0, (time.perf_counter() - self._start) * 1000.0)
            parts.append(f"total;dur={total_ms:.2f}")
        return ", ".join(parts)
