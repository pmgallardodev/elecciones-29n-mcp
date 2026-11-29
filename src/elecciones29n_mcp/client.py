# SPDX-License-Identifier: EUPL-1.2
"""HTTP client for the 29N results API (Ministerio del Interior results website)."""

import asyncio
import json
import time
from typing import Any, Callable, Optional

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

# Upper bound (seconds) of a single backoff delay.
_MAX_BACKOFF = 8.0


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
    backoff, and caches decoded JSON responses in memory keyed by path.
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
    ) -> None:
        """Creates the client (no connection is opened until the first request).

        Args:
            base_url: Origin of the results API.
            user_agent: User-Agent header (the API WAF rejects non-browser agents).
            max_concurrency: Maximum number of simultaneous requests.
            backoff_base: Seconds of the first retry delay; it doubles on
                every further attempt (tests set it to 0 to avoid waiting).
            transport: Optional httpx transport (tests inject an httpx.MockTransport).
            clock: Time source of the response cache (injectable for tests).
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
        self._cache = TTLCache(clock)
        self._http: Optional[httpx.AsyncClient] = None
        self._sem: Optional[asyncio.Semaphore] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def _get_http_client(self) -> httpx.AsyncClient:
        """Returns the shared httpx client, creating it if missing, closed or bound to another loop."""
        loop = asyncio.get_running_loop()
        if self._http is None or self._http.is_closed or self._loop is not loop:
            self._http = httpx.AsyncClient(
                headers=self._headers,
                timeout=DEFAULT_TIMEOUT,
                follow_redirects=True,
                limits=httpx.Limits(max_connections=16),
                transport=self._transport,
            )
            self._sem = asyncio.Semaphore(self._max_concurrency)
            self._loop = loop
        return self._http

    async def _sleep_before_retry(self, attempt: int) -> None:
        await asyncio.sleep(min(self._backoff_base * 2**attempt, _MAX_BACKOFF))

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
                if resp.status_code in _RETRYABLE_STATUSES and not last_attempt:
                    await self._sleep_before_retry(attempt)
                    continue
                resp.raise_for_status()
                content_type = resp.headers.get("content-type", "")
                if "json" not in content_type.lower():
                    raise UnexpectedContentError(resp.status_code, content_type, url)
                return resp.json()
            except (httpx.TimeoutException, httpx.ConnectError):
                if last_attempt:
                    raise
                await self._sleep_before_retry(attempt)
        raise RuntimeError("ResultsClient: retry loop finished without result")  # unreachable

    async def get(self, path: str, ttl: float = 0, retries: int = 3) -> Any:
        """Performs a GET request to the results API.

        Args:
            path: Absolute path on the API origin (e.g. '/backend-difu/web/getConfig').
            ttl: Seconds to cache the decoded response (0 = no cache). Empty
                responses (null, {} or []) are never cached.
            retries: Maximum number of attempts for 429/502/503/504, timeouts
                and connection errors.

        Returns:
            The decoded JSON body (dict or list).

        Raises:
            httpx.HTTPStatusError: If the API returns an HTTP error (after retrying).
            httpx.TimeoutException / httpx.ConnectError: If every attempt failed.
            UnexpectedContentError: If a successful response is not JSON.
            ValueError: If the body is not valid JSON.
        """
        if ttl > 0:
            cached = self._cache.get(path, ttl)
            if cached is not None:
                return cached
        result = await self._fetch(path, retries)
        if ttl > 0 and not _is_empty(result):
            self._cache.set(path, result)
        return result

    async def get_versioned(
        self,
        path: str,
        ttl: float,
        version_key: str,
        expected_version: Any,
    ) -> Any:
        """GET of a versioned catalog, refetched when the cached copy is outdated.

        The web configuration announces the current version of the nomenclator
        and of the parties catalog. When the cached document carries another
        version, it is dropped and downloaded again.

        Args:
            path: Absolute path of the catalog.
            ttl: Seconds to cache the catalog.
            version_key: Field of the catalog holding its version (e.g. 'ver').
            expected_version: Version announced by the config (None = unknown, accept any).
        """
        data = await self.get(path, ttl=ttl)
        if expected_version is None or not isinstance(data, dict):
            return data
        if data.get(version_key) != expected_version:
            self._cache.delete(path)
            data = await self.get(path, ttl=ttl)
        return data

    def clear_cache(self) -> None:
        """Drops every cached response."""
        self._cache.clear()


# Process-wide client shared by all tools (single connection pool and cache).
_default_client = ResultsClient()


async def api_get(path: str, ttl: float = 0, retries: int = 3) -> Any:
    """Module-level shortcut for ResultsClient.get using the shared default client."""
    return await _default_client.get(path, ttl=ttl, retries=retries)


async def api_get_versioned(path: str, ttl: float, version_key: str, expected_version: Any) -> Any:
    """Module-level shortcut for ResultsClient.get_versioned using the shared default client."""
    return await _default_client.get_versioned(path, ttl, version_key, expected_version)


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
            return "Error 429: too many requests. Wait a few seconds before retrying."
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

    if isinstance(e, UnexpectedContentError):
        return (
            f"Error: the results website answered with content that is not JSON ({e.content_type or 'unknown'}), "
            "usually an HTML error page for data that is not published yet. Check the phase with "
            "'elecciones29n_get_status' and try again later."
        )

    if isinstance(e, json.JSONDecodeError):
        return (
            "Error: the results website returned a response that is not valid JSON "
            "(possibly a truncated or error page). Please try again."
        )

    return f"Unexpected error ({type(e).__name__}): {str(e)}"
