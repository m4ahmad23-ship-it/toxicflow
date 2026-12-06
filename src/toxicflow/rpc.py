"""Minimal JSON-RPC client: chunked `eth_getLogs` and batched block timestamps."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import requests

Transport = Callable[[Any], Any]


class RpcError(RuntimeError):
    pass


def http_transport(url: str, timeout: float = 30.0) -> Transport:
    session = requests.Session()

    def send(payload: Any) -> Any:
        response = session.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
        return response.json()

    return send


def _call(transport: Transport, method: str, params: list[Any]) -> Any:
    reply = transport({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if "error" in reply:
        raise RpcError(str(reply["error"]))
    return reply["result"]


def get_logs(
    transport: Transport,
    address: str,
    topic0: str,
    from_block: int,
    to_block: int,
    *,
    chunk: int = 2_000,
) -> Iterator[dict[str, Any]]:
    """Yield logs for one contract and event over an inclusive block range.

    Providers cap `eth_getLogs` by block span or by result count, and the caps
    differ by provider and plan (from 10 blocks to 10,000). Instead of
    hard-coding one, the span is halved whenever a request is refused and the
    smaller span is kept for the rest of the run.
    """
    size = max(1, chunk)
    start = from_block
    while start <= to_block:
        end = min(start + size - 1, to_block)
        params = [{"address": address, "topics": [topic0], "fromBlock": hex(start), "toBlock": hex(end)}]
        try:
            logs = _call(transport, "eth_getLogs", params)
        except (RpcError, requests.RequestException):
            if end == start:
                raise
            size = max(1, (end - start + 1) // 2)
            continue
        yield from logs
        start = end + 1


def get_block_timestamps(
    transport: Transport, block_numbers: list[int], *, batch: int = 100
) -> dict[int, int]:
    """Fetch block timestamps with JSON-RPC batch requests."""
    out: dict[int, int] = {}
    for i in range(0, len(block_numbers), batch):
        group = block_numbers[i : i + batch]
        payload = [
            {"jsonrpc": "2.0", "id": n, "method": "eth_getBlockByNumber", "params": [hex(n), False]}
            for n in group
        ]
        for reply in transport(payload):
            if "error" in reply or reply.get("result") is None:
                raise RpcError(f"block {reply.get('id')}: {reply.get('error')}")
            out[int(reply["id"])] = int(reply["result"]["timestamp"], 16)
    return out
