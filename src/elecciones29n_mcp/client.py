# SPDX-License-Identifier: MIT
"""HTTP client for the 29N results API (Ministerio del Interior results website)."""

import asyncio
import json
import time
from email.utils import parsedate_to_datetime
from typing import Any, Awaitable, Callable, Optional

import httpx

from .cache import TTLCache
from .config import BASE_URL, USER_AGENT, USER_AGENT_ENV_VAR

# Differentiated timeouts: short 'connect' (fail fast without network) and a more
# generous 'read', because the nomenclator is a ~3 MB document.
DEFAULT_TIMEOUT = httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=10.0)

# Maximum number of simultaneous requests to the API.
_MAX_CONCURRENCY = 8

# Transient HTTP status codes worth retrying.
_RETRYABLE_STATUSES = (429, 502, 503, 504)

# Statuses whose 'Retry-After' header is honoured.
_RETRY_AFTER_STATUSES = (429, 503)

# Upper bound (seconds) of a single backoff delay.
_MAX_BACKOFF = 8.0

# Upper bound (seconds) of a delay requested by a 'Retry-After' header.
_MAX_RETRY_AFTER = 10.0

# Transport errors caused by the request itself (bad URL scheme, invalid request):
# retrying them cannot succeed.
_NON_RETRYABLE_TRANSPORT_ERRORS = (httpx.UnsupportedProtocol, httpx.LocalProtocolError)

# Seconds a catalog that still carries an older version than the one announced by
# the config is kept before downloading it again (the upstream copy may lag).
VERSION_MISMATCH_GRACE = 60.0


class UnexpectedContentError(ValueError):
    """The API answered successfully but the body is not JSON (e.g. an HTML page)."""

    def __init__(self, status_code: int, content_type: str, url: str) -> None:
        super().__init__(f"Expected JSON from {url}, got HTTP {status_code} '{content_type or 'no content-type'}'")
        self.status_code = status_code
        self.content_type = content_type
        self.url = url


def _is_empty(value: Any) -> bool:
    """True for payloads that must not be cached (they usually mean 'not published yet')."""
    return value is None or value == {} or value == []


class ResultsClient:
    """Asynchronous client for the results API.

    Owns a single shared HTTP connection pool, limits the number of
    simultaneous requests, retries transient failures with exponential
    backoff (or the delay requested by 'Retry-After'), coalesces concurrent
    requests for the same path and caches decoded JSON responses in a bounded
    in-memory cache keyed by path, together with the time they were retrieved.
    Returned payloads may be shared with the cache: treat them as read-only.
    """

    def __init__(
        self,
        base_url: str = BASE_URL,
        user_agent: str = USER_AGENT,
        max_concurrency: int = _MAX_CONCURRENCY,
        backoff_base: float = 0.5,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], float] = time.time,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        max_cache_entries: int = 256,
    ) -> None:
        """Creates the client (no connection is opened until the first request).

        Args:
            base_url: Origin of the results API.
            user_agent: User-Agent header (the API WAF rejects non-browser agents).
            max_concurrency: Maximum number of simultaneous requests.
            backoff_base: Seconds of the first retry delay; it doubles on
                every further attempt (tests set it to 0 to avoid waiting).
            transport: Optional httpx transport (tests inject an httpx.MockTransport).
            clock: Monotonic time source of the response cache (injectable for tests).
            wall_clock: Epoch time source used to stamp when data was retrieved.
            sleep: Coroutine used to wait between attempts (injectable for tests).
            max_cache_entries: Maximum number of cached responses.
        """
        self._base_url = base_url.rstrip("/")
        self._headers = {
            "User-Agent": user_agent,
            "Accept": "application/json",
            "Accept-Language": "es-ES,es;q=0.9",
            "Referer": f"{self._base_url}/",
        }
        self._max_concurrency = max_concurrency
        self._backoff_base = backoff_base
        self._transport = transport
        self._clock = clock
        self._wall_clock = wall_clock
        self._sleep = sleep
        self._cache = TTLCache(clock, max_entries=max_cache_entries)
        # path -> (expected version, monotonic time) of the last refetch that still had an older version.
        self._version_mismatches: dict[str, tuple[Any, float]] = {}
        self._http: Optional[httpx.AsyncClient] = None
        self._sem: Optional[asyncio.Semaphore] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._inflight: dict[str, "asyncio.Task[tuple[Any, float]]"] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _bind_loop(self) -> None:
        """Resets the per-event-loop state (pool, semaphore, in-flight requests, locks) on a new loop."""
        loop = asyncio.get_running_loop()
        if self._loop is not loop:
            self._loop = loop
            self._http = None
            self._sem = asyncio.Semaphore(self._max_concurrency)
            self._inflight = {}
            self._locks = {}

    def _get_http_client(self) -> httpx.AsyncClient:
        """Returns the shared httpx client, creating it if missing, closed or bound to another loop."""
        self._bind_loop()
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                headers=self._headers,
                timeout=DEFAULT_TIMEOUT,
                follow_redirects=True,
                limits=httpx.Limits(max_connections=16),
                transport=self._transport,
            )
        return self._http

    def _backoff(self, attempt: int) -> float:
        return min(self._backoff_base * 2**attempt, _MAX_BACKOFF)

    def _retry_delay(self, response: httpx.Response, attempt: int) -> float:
        """Delay before the next attempt: 'Retry-After' (capped) on 429/503, else exponential backoff."""
        if response.status_code in _RETRY_AFTER_STATUSES:
            requested = _parse_retry_after(response.headers.get("retry-after"), self._wall_clock())
            if requested is not None:
                return min(requested, _MAX_RETRY_AFTER)
        return self._backoff(attempt)

    async def _fetch(self, path: str, retries: int) -> Any:
        """GET with limited concurrency and retries; returns the decoded JSON body."""
        url = f"{self._base_url}{path}"
        retries = max(1, retries)
        for attempt in range(retries):
            last_attempt = attempt == retries - 1
            try:
                http = self._get_http_client()
                assert self._sem is not None
                async with self._sem:
                    resp = await http.get(url)
            except _NON_RETRYABLE_TRANSPORT_ERRORS:
                raise
            except httpx.TransportError:
                # Timeouts, refused or reset connections, truncated responses...
                if last_attempt:
                    raise
                await self._sleep(self._backoff(attempt))
                continue
            if resp.status_code in _RETRYABLE_STATUSES and not last_attempt:
                await self._sleep(self._retry_delay(resp, attempt))
                continue
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "")
            if "json" not in content_type.lower():
                raise UnexpectedContentError(resp.status_code, content_type, url)
            return resp.json()
        raise RuntimeError("ResultsClient: retry loop finished without result")  # unreachable

    async def _fetch_and_store(self, path: str, ttl: float, retries: int) -> tuple[Any, float]:
        result = await self._fetch(path, retries)
        fetched_at = self._wall_clock()
        if not _is_empty(result):
            self._cache.set(path, (result, fetched_at), ttl=ttl)
        return result, fetched_at

    def _forget_inflight(self, path: str, task: "asyncio.Task[tuple[Any, float]]") -> None:
        if self._inflight.get(path) is task:
            del self._inflight[path]
        if not task.cancelled():
            task.exception()  # marks the exception as retrieved when no caller is left to await it

    async def get_timed(self, path: str, ttl: float = 0, retries: int = 3) -> tuple[Any, float]:
        """Performs a GET request and also returns when the data was retrieved.

        Concurrent cached requests for the same path share a single upstream
        request (single flight); a cache hit returns the time the cached copy
        was originally retrieved, not the time of the call.

        Args:
            path: Absolute path on the API origin (e.g. '/backend-difu/web/getConfig').
            ttl: Seconds to cache the decoded response (0 = no cache and no
                coalescing). Empty responses (null, {} or []) are never cached.
            retries: Maximum number of attempts for 429/502/503/504 and
                transport errors (timeouts, connection failures, resets).

        Returns:
            (decoded JSON body, retrieval time as seconds since the epoch).

        Raises:
            httpx.HTTPStatusError: If the API returns an HTTP error (after retrying).
            httpx.TransportError: If every attempt failed at the transport level.
            UnexpectedContentError: If a successful response is not JSON.
            ValueError: If the body is not valid JSON.
        """
        if ttl <= 0:
            result = await self._fetch(path, retries)
            return result, self._wall_clock()
        self._bind_loop()
        cached = self._cache.get(path, ttl)
        if cached is not None:
            return cached
        task = self._inflight.get(path)
        if task is None:
            task = asyncio.ensure_future(self._fetch_and_store(path, ttl, retries))
            self._inflight[path] = task
            task.add_done_callback(lambda done, key=path: self._forget_inflight(key, done))
        # The shield keeps the shared request alive if one of its callers is cancelled.
        return await asyncio.shield(task)

    async def get(self, path: str, ttl: float = 0, retries: int = 3) -> Any:
        """Performs a GET request to the results API and returns the decoded JSON body.

        See 'get_timed' for the arguments, caching and errors.
        """
        result, _ = await self.get_timed(path, ttl=ttl, retries=retries)
        return result

    async def get_versioned_timed(
        self,
        path: str,
        ttl: float,
        version_key: str,
        expected_version: Any,
    ) -> tuple[Any, float]:
        """GET of a versioned catalog, refetched when the cached copy is outdated.

        The web configuration announces the current version of the nomenclator
        and of the parties catalog. When the cached document carries another
        version it is downloaded again, once per path even under concurrent
        calls. If the fresh download still carries the old version (the upstream
        copy lags behind the config), it is kept for VERSION_MISMATCH_GRACE
        seconds before checking again, instead of downloading it on every call.

        Args:
            path: Absolute path of the catalog.
            ttl: Seconds to cache the catalog.
            version_key: Field of the catalog holding its version (e.g. 'ver').
            expected_version: Version announced by the config (None = unknown, accept any).

        Returns:
            (catalog, retrieval time as seconds since the epoch).
        """
        data, fetched_at = await self.get_timed(path, ttl=ttl)
        if _version_matches(data, version_key, expected_version):
            return data, fetched_at
        self._bind_loop()
        lock = self._locks.setdefault(path, asyncio.Lock())
        async with lock:
            # Another caller may have refreshed the catalog while this one waited.
            data, fetched_at = await self.get_timed(path, ttl=ttl)
            if _version_matches(data, version_key, expected_version):
                return data, fetched_at
            checked = self._version_mismatches.get(path)
            if (
                checked is not None
                and checked[0] == expected_version
                and self._clock() - checked[1] < VERSION_MISMATCH_GRACE
            ):
                return data, fetched_at
            self._cache.delete(path)
            data, fetched_at = await self.get_timed(path, ttl=ttl)
            if _version_matches(data, version_key, expected_version):
                self._version_mismatches.pop(path, None)
            else:
                self._version_mismatches[path] = (expected_version, self._clock())
            return data, fetched_at

    async def get_versioned(self, path: str, ttl: float, version_key: str, expected_version: Any) -> Any:
        """Versioned catalog without its retrieval time (see 'get_versioned_timed')."""
        data, _ = await self.get_versioned_timed(path, ttl, version_key, expected_version)
        return data

    def clear_cache(self) -> None:
        """Drops every cached response."""
        self._cache.clear()
        self._version_mismatches.clear()


def _version_matches(data: Any, version_key: str, expected_version: Any) -> bool:
    if expected_version is None or not isinstance(data, dict):
        return True
    return data.get(version_key) == expected_version


def _parse_retry_after(value: Optional[str], now: float) -> Optional[float]:
    """Seconds requested by a 'Retry-After' header (delta-seconds or HTTP date), or None if invalid."""
    if not value:
        return None
    text = value.strip()
    try:
        return max(0.0, float(text))
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        return None
    if when is None or when.tzinfo is None:
        return None
    return max(0.0, when.timestamp() - now)


# Process-wide client shared by all tools (single connection pool and cache).
_default_client = ResultsClient()


async def api_get(path: str, ttl: float = 0, retries: int = 3) -> Any:
    """Module-level shortcut for ResultsClient.get using the shared default client."""
    return await _default_client.get(path, ttl=ttl, retries=retries)


async def api_get_timed(path: str, ttl: float = 0, retries: int = 3) -> tuple[Any, float]:
    """Module-level shortcut for ResultsClient.get_timed using the shared default client."""
    return await _default_client.get_timed(path, ttl=ttl, retries=retries)


async def api_get_versioned(path: str, ttl: float, version_key: str, expected_version: Any) -> Any:
    """Module-level shortcut for ResultsClient.get_versioned using the shared default client."""
    return await _default_client.get_versioned(path, ttl, version_key, expected_version)


async def api_get_versioned_timed(
    path: str, ttl: float, version_key: str, expected_version: Any
) -> tuple[Any, float]:
    """Module-level shortcut for ResultsClient.get_versioned_timed using the shared default client."""
    return await _default_client.get_versioned_timed(path, ttl, version_key, expected_version)


def handle_api_error(e: Exception) -> str:
    """Converts API exceptions into clear, actionable error messages.

    Args:
        e: Caught exception.

    Returns:
        Error message formatted as a string.
    """
    if isinstance(e, httpx.HTTPStatusError):
        status = e.response.status_code
        is_html = "html" in e.response.headers.get("content-type", "").lower()
        if status == 403:
            return (
                "Error 403: the firewall of the results website (CloudFront WAF) rejected the request. "
                "It blocks clients that do not look like a web browser and may also be rate limiting. "
                f"Set the {USER_AGENT_ENV_VAR} environment variable to a current desktop browser "
                "User-Agent and restart the server, or wait a few minutes before retrying."
            )
        if status == 404:
            detail = " (the website answered with its HTML error page)" if is_html else ""
            return (
                f"Error 404: this data is not published yet or the identifier does not exist{detail}. "
                "Check the scope_id with 'elecciones29n_search_scopes' and the current phase with "
                "'elecciones29n_get_status': results of a phase are only published once it starts."
            )
        if status == 400:
            return "Error 400: bad request. Review the identifiers and levels that were sent."
        if status == 429:
            return "Error 429: too many requests, even after waiting and retrying. Wait a few seconds before retrying."
        if status >= 500:
            return f"Error {status}: the results website is failing or overloaded. Please try again in a moment."
        return f"HTTP Error {status}: {e.response.text[:200]}"

    if isinstance(e, httpx.TimeoutException):
        return (
            "Error: Timeout. The results website took too long to respond "
            "(it may be overloaded on election night). Please try again."
        )

    if isinstance(e, httpx.ConnectError):
        return "Connection error: cannot reach the results website. Check the internet connection."

    if isinstance(e, httpx.UnsupportedProtocol):
        return (
            "Configuration error: the results website URL is not a valid http(s) URL. Check the "
            "ELECCIONES29N_BASE_URL environment variable and restart the server."
        )

    if isinstance(e, httpx.TransportError):
        return (
            f"Network error ({type(e).__name__}): the connection to the results website was interrupted "
            "on every attempt (it may be overloaded on election night). Please try again in a moment."
        )

    if isinstance(e, UnexpectedContentError):
        return (
            f"Error: the results website answered with content that is not JSON ({e.content_type or 'unknown'}), "
            "such as an HTML error, maintenance or firewall challenge page. It does not prove the data is "
            "unpublished: check the phase with 'elecciones29n_get_status' and try again later."
        )

    if isinstance(e, json.JSONDecodeError):
        return (
            "Error: the results website returned a response that is not valid JSON "
            "(possibly a truncated or error page). Please try again."
        )

    return f"Unexpected error ({type(e).__name__}): {str(e)}"
