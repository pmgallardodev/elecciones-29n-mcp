# SPDX-License-Identifier: EUPL-1.2
"""Small in-memory cache with time-to-live (TTL) expiry."""

import time
from typing import Any, Callable, Hashable, Optional


class TTLCache:
    """In-memory key/value cache whose entries expire after a given TTL.

    The TTL is supplied at read time (``get``), so the same cache can serve
    callers that need different lifetimes. The clock is injectable so tests
    can simulate the passage of time without sleeping.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        """Creates an empty cache.

        Args:
            clock: Function returning the current time in seconds
                (monotonic by default).
        """
        self._clock = clock
        self._store: dict[Hashable, tuple[float, Any]] = {}

    def get(self, key: Hashable, ttl: float) -> Optional[Any]:
        """Returns the cached value for 'key', or None if missing or expired.

        Expired entries are removed when they are found.

        Args:
            key: Cache key.
            ttl: Maximum age (seconds) the entry may have to still be valid.
        """
        entry = self._store.get(key)
        if entry is None:
            return None
        stamp, value = entry
        if self._clock() - stamp >= ttl:
            del self._store[key]
            return None
        return value

    def set(self, key: Hashable, value: Any) -> None:
        """Stores 'value' under 'key', stamping it with the current time."""
        self._store[key] = (self._clock(), value)

    def delete(self, key: Hashable) -> None:
        """Removes the entry stored under 'key' (no error if it is missing)."""
        self._store.pop(key, None)

    def clear(self) -> None:
        """Removes every entry from the cache."""
        self._store.clear()
