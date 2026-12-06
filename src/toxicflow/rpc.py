"""Minimal JSON-RPC client: chunked `eth_getLogs`, batched block timestamps, endpoint fallback."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator, Sequence
from typing import Any

import requests

Transport = Callable[[Any], Any]


class RpcError(RuntimeError):
    pass


RETRY_STATUS = frozenset({429, 500, 502, 503, 504})


def http_transport(
    url: str,
    timeout: float = 30.0,
    *,
    retries: int = 3,
    sleep: Callable[[float], None] = time.sleep,
    session: requests.Session | None = None,
) -> Transport:
    """POST JSON-RPC payloads to one endpoint, backing off on rate limits and server errors."""
    http = session or requests.Session()

    def send(payload: Any) -> Any:
        for attempt in range(retries + 1):
            response = http.post(url, json=payload, timeout=timeout)
            if response.status_code in RETRY_STATUS and attempt < retries:
                sleep(2.0**attempt)
                continue
            response.raise_for_status()
            return response.json()
        raise AssertionError("unreachable")

    return send


def fallback_transport(transports: Sequence[Transport]) -> Transport:
    """Try each endpoint in order and return the first reply that is not an error.

    Public endpoints differ in what they serve (some only answer `eth_getLogs`
    for recent blocks). If every endpoint refuses, the last refusal is returned
    or raised, so the caller's own handling (such as halving a block range)
    still applies.
    """
    if not transports:
        raise ValueError("at least one transport is required")

    def send(payload: Any) -> Any:
        reply: Any = None
        failure: requests.RequestException | None = None
        for transport in transports:
            try:
                reply = transport(payload)
            except requests.RequestException as exc:
                failure = exc
                continue
            if not (isinstance(reply, dict) and "error" in reply):
                return reply
        if reply is None and failure is not None:
            raise failure
        return reply

    return send


def _call(transport: Transport, method: str, params: list[Any]) -> Any:
    reply = transport({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if "error" in reply:
        raise RpcError(str(reply["error"]))
    return reply["result"]


def get_block_number(transport: Transport) -> int:
    """The latest block number the node knows."""
    return int(_call(transport, "eth_blockNumber", []), 16)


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
    """Fetch block timestamps with JSON-RPC batch requests.

    Batch size limits also differ by provider, so a refused batch is halved,
    down to one block per request, before giving up.
    """
    out: dict[int, int] = {}
    size = max(1, batch)
    i = 0
    while i < len(block_numbers):
        group = block_numbers[i : i + size]
        payload = [
            {"jsonrpc": "2.0", "id": n, "method": "eth_getBlockByNumber", "params": [hex(n), False]}
            for n in group
        ]
        try:
            replies = transport(payload)
            if not isinstance(replies, list):
                raise RpcError(f"batch refused: {replies}")
            found: dict[int, int] = {}
            for reply in replies:
                if "error" in reply or reply.get("result") is None:
                    raise RpcError(f"block {reply.get('id')}: {reply.get('error')}")
                found[int(reply["id"])] = int(reply["result"]["timestamp"], 16)
            if set(found) != set(group):
                raise RpcError("batch reply is missing blocks")
        except (RpcError, requests.RequestException):
            if size == 1:
                raise
            size = max(1, size // 2)
            continue
        out.update(found)
        i += len(group)
    return out
