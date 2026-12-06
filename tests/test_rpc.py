from typing import Any

import pytest

from toxicflow.rpc import RpcError, get_block_timestamps, get_logs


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
