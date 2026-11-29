# SPDX-License-Identifier: EUPL-1.2
"""Unit tests for elecciones29n_mcp.client (headers, retries, caching and error messages).

No real network is used: the HTTP layer is an httpx.MockTransport serving queued outcomes.
"""

import asyncio
import json

import httpx
import pytest

from elecciones29n_mcp.client import (
    ResultsClient,
    UnexpectedContentError,
    handle_api_error,
)
from elecciones29n_mcp.config import DEFAULT_USER_AGENT

BASE = "https://results.example"


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------


class FakeClock:
    """Manually advanced clock."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def json_response(payload, status=200):
    # Serialized by hand so a JSON 'null' body is also representable.
    return httpx.Response(
        status, content=json.dumps(payload).encode(), headers={"content-type": "application/json"}
    )


def html_response(status):
    return httpx.Response(status, text="<html>error</html>", headers={"content-type": "text/html"})


class Queue:
    """MockTransport handler that serves queued responses/exceptions and records requests."""

    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    @property
    def calls(self) -> int:
        return len(self.requests)


class Sleeper:
    """Injected sleep: records every requested delay without waiting."""

    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, delay: float) -> None:
        self.delays.append(delay)


class YieldingQueue(Queue):
    """Async handler that yields to the event loop, so concurrent requests really overlap."""

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        for _ in range(5):
            await asyncio.sleep(0)
        return super().__call__(request)


def make_client(outcomes, queue_class=Queue, **kwargs):
    """Builds a ResultsClient wired to a MockTransport with no retry delay."""
    queue = queue_class(outcomes)
    kwargs.setdefault("backoff_base", 0)
    client = ResultsClient(base_url=BASE, transport=httpx.MockTransport(queue), **kwargs)
    return client, queue


def run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------


def test_get_returns_json_and_sends_browser_headers():
    client, queue = make_client([json_response({"ok": True})])
    assert run(client.get("/backend-difu/web/getConfig")) == {"ok": True}
    request = queue.requests[0]
    assert str(request.url) == f"{BASE}/backend-difu/web/getConfig"
    assert request.headers["user-agent"] == DEFAULT_USER_AGENT
    assert "Chrome/" in request.headers["user-agent"]
    assert request.headers["accept"] == "application/json"
    assert request.headers["accept-language"].startswith("es-ES")


def test_user_agent_can_be_overridden():
    client, queue = make_client([json_response({})], user_agent="MyAgent/1.0")
    run(client.get("/x"))
    assert queue.requests[0].headers["user-agent"] == "MyAgent/1.0"


def test_non_json_success_raises_unexpected_content():
    client, _ = make_client([html_response(200)])
    with pytest.raises(UnexpectedContentError) as info:
        run(client.get("/x"))
    assert info.value.status_code == 200
    assert "text/html" in info.value.content_type


# ---------------------------------------------------------------------------
# Retries
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("status", [429, 502, 503, 504])
def test_get_retries_transient_status_then_succeeds(status):
    client, queue = make_client([json_response({}, status=status), json_response([1])])
    assert run(client.get("/x")) == [1]
    assert queue.calls == 2


def test_get_does_not_retry_waf_403():
    client, queue = make_client([html_response(403)])
    with pytest.raises(httpx.HTTPStatusError) as info:
        run(client.get("/x"))
    assert info.value.response.status_code == 403
    assert queue.calls == 1


def test_get_does_not_retry_404():
    client, queue = make_client([html_response(404)])
    with pytest.raises(httpx.HTTPStatusError):
        run(client.get("/x"))
    assert queue.calls == 1


def test_get_raises_after_exhausting_retries():
    client, queue = make_client([json_response({}, 503)] * 3)
    with pytest.raises(httpx.HTTPStatusError):
        run(client.get("/x", retries=3))
    assert queue.calls == 3


def test_get_retries_timeouts_and_connect_errors():
    client, queue = make_client(
        [httpx.ReadTimeout("slow"), httpx.ConnectError("down"), json_response([1])]
    )
    assert run(client.get("/x")) == [1]
    assert queue.calls == 3


def test_get_raises_timeout_after_last_attempt():
    client, _ = make_client([httpx.ReadTimeout("slow")] * 2)
    with pytest.raises(httpx.TimeoutException):
        run(client.get("/x", retries=2))


# ---------------------------------------------------------------------------
# Caching
# ---------------------------------------------------------------------------


def test_result_is_cached_by_path_while_ttl_lasts():
    clock = FakeClock()
    client, queue = make_client([json_response({"v": 1}), json_response({"v": 2})], clock=clock)
    assert run(client.get("/x", ttl=30)) == {"v": 1}
    clock.now = 29
    assert run(client.get("/x", ttl=30)) == {"v": 1}
    assert queue.calls == 1
    clock.now = 30
    assert run(client.get("/x", ttl=30)) == {"v": 2}
    assert queue.calls == 2


def test_no_cache_when_ttl_is_zero():
    client, queue = make_client([json_response({"v": 1}), json_response({"v": 1})])
    run(client.get("/x"))
    run(client.get("/x"))
    assert queue.calls == 2


@pytest.mark.parametrize("empty", [None, {}, []])
def test_empty_results_are_not_cached(empty):
    client, queue = make_client([json_response(empty), json_response({"v": 1})])
    assert run(client.get("/x", ttl=30)) == empty
    assert run(client.get("/x", ttl=30)) == {"v": 1}
    assert queue.calls == 2


def test_versioned_get_refetches_when_cached_version_is_stale():
    client, queue = make_client([json_response({"ver": 13}), json_response({"ver": 14})])
    assert run(client.get_versioned("/n", ttl=3600, version_key="ver", expected_version=13))["ver"] == 13
    result = run(client.get_versioned("/n", ttl=3600, version_key="ver", expected_version=14))
    assert result["ver"] == 14
    assert queue.calls == 2


def test_versioned_get_uses_cache_when_version_matches_or_is_unknown():
    client, queue = make_client([json_response({"ver": 14})])
    run(client.get_versioned("/n", ttl=3600, version_key="ver", expected_version=14))
    run(client.get_versioned("/n", ttl=3600, version_key="ver", expected_version=14))
    run(client.get_versioned("/n", ttl=3600, version_key="ver", expected_version=None))
    assert queue.calls == 1


# ---------------------------------------------------------------------------
# Error messages
# ---------------------------------------------------------------------------


def _status_error(code, content_type="application/json"):
    request = httpx.Request("GET", f"{BASE}/x")
    response = httpx.Response(code, request=request, headers={"content-type": content_type})
    return httpx.HTTPStatusError("error", request=request, response=response)


def test_handle_api_error_explains_the_waf_403():
    message = handle_api_error(_status_error(403, "text/html"))
    assert message.startswith("Error 403")
    assert "WAF" in message
    assert "ELECCIONES29N_USER_AGENT" in message


def test_handle_api_error_explains_unpublished_404():
    message = handle_api_error(_status_error(404, "text/html"))
    assert message.startswith("Error 404")
    assert "not published" in message
    assert "elecciones29n_search_scopes" in message


def test_handle_api_error_for_other_http_statuses():
    assert handle_api_error(_status_error(400)).startswith("Error 400")
    assert handle_api_error(_status_error(429)).startswith("Error 429")
    assert "try again" in handle_api_error(_status_error(502))


def test_handle_api_error_for_network_and_parsing_problems():
    assert "Timeout" in handle_api_error(httpx.ReadTimeout("x"))
    assert "Connection error" in handle_api_error(httpx.ConnectError("x"))
    assert "not valid JSON" in handle_api_error(json.JSONDecodeError("x", "doc", 0))
    assert "not JSON" in handle_api_error(UnexpectedContentError(200, "text/html", f"{BASE}/x"))
    assert "Unexpected error (KeyError)" in handle_api_error(KeyError("k"))


# ---------------------------------------------------------------------------
# Transport errors and Retry-After
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "error",
    [httpx.ReadError("reset"), httpx.RemoteProtocolError("truncated"), httpx.WriteError("broken pipe")],
)
def test_get_retries_any_transport_error_then_succeeds(error):
    client, queue = make_client([error, json_response({"ok": 1})])
    assert run(client.get("/x")) == {"ok": 1}
    assert queue.calls == 2


def test_get_does_not_retry_programming_errors():
    client, queue = make_client([httpx.UnsupportedProtocol("ftp")] * 3)
    with pytest.raises(httpx.UnsupportedProtocol):
        run(client.get("/x"))
    assert queue.calls == 1


def test_exhausted_transport_errors_become_an_actionable_message():
    client, queue = make_client([httpx.ReadError("reset")] * 3)
    with pytest.raises(httpx.ReadError) as info:
        run(client.get("/x", retries=3))
    assert queue.calls == 3
    message = handle_api_error(info.value)
    assert message.startswith("Network error")
    assert "try again" in message


def test_retry_after_is_honoured_and_capped():
    sleeper = Sleeper()
    retry_soon = httpx.Response(503, headers={"retry-after": "3", "content-type": "application/json"})
    retry_late = httpx.Response(429, headers={"retry-after": "120", "content-type": "application/json"})
    client, queue = make_client([retry_soon, retry_late, json_response([1])], sleep=sleeper)
    assert run(client.get("/x")) == [1]
    assert queue.calls == 3
    assert sleeper.delays == [3.0, 10.0]


def test_invalid_retry_after_falls_back_to_backoff():
    sleeper = Sleeper()
    bad = httpx.Response(503, headers={"retry-after": "soon", "content-type": "application/json"})
    client, _ = make_client([bad, json_response([1])], sleep=sleeper, backoff_base=0.25)
    assert run(client.get("/x")) == [1]
    assert sleeper.delays == [0.25]


# ---------------------------------------------------------------------------
# Request coalescing and retrieval time
# ---------------------------------------------------------------------------


def test_concurrent_cache_misses_share_one_request():
    client, queue = make_client([json_response({"v": 1})] * 12, queue_class=YieldingQueue)

    async def scenario():
        return await asyncio.gather(*(client.get("/x", ttl=30) for _ in range(12)))

    assert run(scenario()) == [{"v": 1}] * 12
    assert queue.calls == 1


def test_concurrent_misses_all_receive_the_failure():
    client, queue = make_client([html_response(404)] * 3, queue_class=YieldingQueue)

    async def scenario():
        return await asyncio.gather(*(client.get("/x", ttl=30) for _ in range(3)), return_exceptions=True)

    results = run(scenario())
    assert all(isinstance(r, httpx.HTTPStatusError) for r in results)
    assert queue.calls == 1


def test_cache_hits_keep_the_original_retrieval_time():
    clock = FakeClock()
    wall = FakeClock()
    wall.now = 1_000.0
    client, queue = make_client([json_response({"v": 1})], clock=clock, wall_clock=wall)
    assert run(client.get_timed("/x", ttl=30)) == ({"v": 1}, 1_000.0)
    clock.now = 10
    wall.now = 1_010.0
    assert run(client.get_timed("/x", ttl=30)) == ({"v": 1}, 1_000.0)
    assert queue.calls == 1


def test_uncached_requests_report_their_own_retrieval_time():
    wall = FakeClock()
    wall.now = 42.0
    client, _ = make_client([json_response({"v": 1})], wall_clock=wall)
    assert run(client.get_timed("/x")) == ({"v": 1}, 42.0)


# ---------------------------------------------------------------------------
# Versioned catalogs: lagging upstream copies
# ---------------------------------------------------------------------------


def test_lagging_catalog_is_kept_for_a_grace_period_before_checking_again():
    clock = FakeClock()
    client, queue = make_client([json_response({"ver": 14})] * 3, clock=clock)
    get = lambda: run(client.get_versioned("/n", ttl=3600, version_key="ver", expected_version=15))
    assert get()["ver"] == 14
    assert queue.calls == 2  # cached copy, then one refetch that still has the old version
    clock.now = 59
    assert get()["ver"] == 14
    assert queue.calls == 2  # inside the grace period: no refetch
    clock.now = 61
    assert get()["ver"] == 14
    assert queue.calls == 3


def test_concurrent_version_mismatches_refetch_once():
    client, queue = make_client(
        [json_response({"ver": 14})] + [json_response({"ver": 15})] * 5, queue_class=YieldingQueue
    )
    run(client.get_versioned("/n", ttl=3600, version_key="ver", expected_version=14))

    async def scenario():
        return await asyncio.gather(
            *(client.get_versioned("/n", ttl=3600, version_key="ver", expected_version=15) for _ in range(5))
        )

    assert [r["ver"] for r in run(scenario())] == [15] * 5
    assert queue.calls == 2
