from typing import Any

import pytest
import requests

from toxicflow.rpc import (
    RpcError,
    fallback_transport,
    get_block_number,
    get_block_timestamps,
    get_logs,
    http_transport,
)


class FakeNode:
    """Serves one log per block and refuses ranges wider than `max_span`."""

    def __init__(self, max_span: int) -> None:
        self.max_span = max_span
        self.calls: list[tuple[int, int]] = []

    def __call__(self, payload: Any) -> Any:
        if isinstance(payload, list):
            return [
                {"id": p["id"], "result": {"timestamp": hex(1_000_000 + 12 * int(p["params"][0], 16))}}
                for p in payload
            ]
        query = payload["params"][0]
        start, end = int(query["fromBlock"], 16), int(query["toBlock"], 16)
        self.calls.append((start, end))
        if end - start + 1 > self.max_span:
            return {"error": {"code": -32005, "message": "query returned more than 10000 results"}}
        return {"result": [{"blockNumber": hex(b)} for b in range(start, end + 1)]}


def test_refused_ranges_shrink_the_span_and_keep_it() -> None:
    node = FakeNode(max_span=10)
    logs = list(get_logs(node, "0xpool", "0xtopic", 100, 164, chunk=50))
    # every block exactly once, in order
    assert [int(log["blockNumber"], 16) for log in logs] == list(range(100, 165))
    # 50, 25 and 12 blocks are refused once each; after that the span stays at 6
    refused = [(start, end) for start, end in node.calls if end - start + 1 > 10]
    assert [end - start + 1 for start, end in refused] == [50, 25, 12]
    assert len(node.calls) == 3 + 11


def test_a_single_block_that_still_fails_raises() -> None:
    with pytest.raises(RpcError):
        list(get_logs(FakeNode(max_span=0), "0xpool", "0xtopic", 5, 6))


def test_block_timestamps_are_batched() -> None:
    stamps = get_block_timestamps(FakeNode(max_span=10), list(range(250)), batch=100)
    assert len(stamps) == 250
    assert stamps[10] == 1_000_000 + 120


def test_block_timestamp_batches_shrink_when_refused() -> None:
    sizes: list[int] = []

    def node(payload: Any) -> Any:
        sizes.append(len(payload))
        if len(payload) > 3:
            return {"error": {"code": -32600, "message": "batch too large"}}
        return [{"id": p["id"], "result": {"timestamp": hex(p["id"] * 12)}} for p in payload]

    assert get_block_timestamps(node, list(range(1, 9)), batch=10) == {n: n * 12 for n in range(1, 9)}
    assert sizes == [8, 5, 2, 2, 2, 2]


def test_fallback_uses_the_next_endpoint_when_one_refuses_or_is_down() -> None:
    def down(payload: Any) -> Any:
        raise requests.ConnectionError("unreachable")

    def recent_only(payload: Any) -> Any:
        return {"error": {"code": -32000, "message": "only recent blocks are served"}}

    def healthy(payload: Any) -> Any:
        return {"result": "0x10"}

    assert get_block_number(fallback_transport([down, recent_only, healthy])) == 16
    # if every endpoint refuses, the refusal reaches the caller as an RpcError
    with pytest.raises(RpcError, match="recent blocks"):
        get_block_number(fallback_transport([down, recent_only]))
    with pytest.raises(requests.ConnectionError):
        get_block_number(fallback_transport([down]))


class FakeSession:
    def __init__(self, statuses: list[int]) -> None:
        self.statuses = statuses

    def post(self, url: str, json: Any, timeout: float) -> requests.Response:
        response = requests.Response()
        response.status_code = self.statuses.pop(0)
        response._content = b'{"result": "0x1"}'
        return response


def test_http_transport_backs_off_on_rate_limits_then_gives_up() -> None:
    waits: list[float] = []
    send = http_transport("http://node", sleep=waits.append, session=FakeSession([429, 503, 200]))  # type: ignore[arg-type]
    assert send({}) == {"result": "0x1"}
    assert waits == [1.0, 2.0]
    send = http_transport("http://node", retries=1, sleep=waits.append, session=FakeSession([429, 429]))  # type: ignore[arg-type]
    with pytest.raises(requests.HTTPError):
        send({})
