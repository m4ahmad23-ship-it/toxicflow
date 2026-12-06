"""Regenerate tests/fixtures/evm_swap_logs.json from a real EVM.

Deploys contracts/src/SwapEmitter.sol to an in-memory EVM (py-evm), calls
emitSwap with known inputs and writes the raw logs in JSON-RPC shape next to
the inputs that produced them. tests/test_evm_fixture.py then checks that the
Python decoder recovers every input.

    pip install "eth-tester[py-evm]" pycryptodome
    solc --combined-json abi,bin contracts/src/SwapEmitter.sol > /tmp/emitter.json
    python tools/make_evm_fixture.py /tmp/emitter.json

Only needed when the contract or the cases change; the fixture is committed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from Crypto.Hash import keccak
from eth_tester import EthereumTester, PyEVMBackend

OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "evm_swap_logs.json"
RECIPIENT = "0x" + "cd" * 20
INT256_MIN, INT256_MAX = -(1 << 255), (1 << 255) - 1

# amount0, amount1, sqrtPriceX96, liquidity, tick
CASES = [
    (2_006_000_000, -(10**18), 1234567890123456789012345678901234, 987654321987654321, -201_234),
    (-3_500_000_000, 10**18, 1335000000000000000000000000000000, 5 * 10**17, 887_271),
    (INT256_MIN, INT256_MAX, (1 << 160) - 1, (1 << 128) - 1, -887_272),
    (0, 0, 1, 0, 0),
]


def _keccak(data: bytes) -> bytes:
    digest = keccak.new(digest_bits=256)
    digest.update(data)
    return digest.digest()


def _word(value: int) -> bytes:
    return value.to_bytes(32, "big", signed=value < 0)


def _bytecode(artifact_path: str) -> str:
    artifact = json.loads(Path(artifact_path).read_text(encoding="utf-8"))
    if "bytecode" in artifact:  # {"abi": ..., "bytecode": ...}
        return str(artifact["bytecode"])
    contracts = artifact["contracts"]  # solc --combined-json
    return str(next(v["bin"] for k, v in contracts.items() if k.endswith(":SwapEmitter")))


def main(artifact_path: str) -> None:
    chain = EthereumTester(PyEVMBackend())
    account = chain.get_accounts()[0]
    deploy = chain.send_transaction(
        {"from": account, "data": "0x" + _bytecode(artifact_path), "gas": 500_000}
    )
    emitter = chain.get_transaction_receipt(deploy)["contract_address"]

    selector = _keccak(b"emitSwap(address,int256,int256,uint160,uint128,int24)")[:4]
    fixtures = []
    for amount0, amount1, sqrt_price, liquidity, tick in CASES:
        args = (int(RECIPIENT, 16), amount0, amount1, sqrt_price, liquidity, tick)
        calldata = selector + b"".join(_word(a) for a in args)
        tx = chain.send_transaction(
            {"from": account, "to": emitter, "data": "0x" + calldata.hex(), "gas": 200_000}
        )
        (log,) = chain.get_transaction_receipt(tx)["logs"]
        fixtures.append(
            {
                "inputs": {
                    "sender": account.lower(),
                    "recipient": RECIPIENT,
                    "amount0": str(amount0),
                    "amount1": str(amount1),
                    "sqrtPriceX96": str(sqrt_price),
                    "liquidity": str(liquidity),
                    "tick": tick,
                },
                "log": {
                    "address": log["address"],
                    "topics": list(log["topics"]),
                    "data": log["data"],
                    "blockNumber": hex(log["block_number"]),
                    "blockHash": log["block_hash"],
                    "transactionHash": log["transaction_hash"],
                    "transactionIndex": hex(log["transaction_index"]),
                    "logIndex": hex(log["log_index"]),
                    "removed": False,
                },
            }
        )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(fixtures, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(fixtures)} logs to {OUT}")


if __name__ == "__main__":
    main(sys.argv[1])
