import pytest
from Crypto.Hash import keccak
from helpers import make_log

from toxicflow.abi import SWAP_SIGNATURE, SWAP_TOPIC0, LogDecodeError, decode_swap_log

POOL = "0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640"


def test_topic0_is_the_keccak_of_the_event_signature() -> None:
    digest = keccak.new(digest_bits=256)
    digest.update(SWAP_SIGNATURE.encode())
    assert "0x" + digest.hexdigest() == SWAP_TOPIC0


def test_decodes_signed_amounts_negative_tick_and_indexed_addresses() -> None:
    log = make_log(
        pool=POOL,
        block=19_000_000,
        log_index=42,
        tx_index=3,
        amount0=2_006_000_000,  # pool receives 2,006 USDC
        amount1=-(10**18),  # pool pays out 1 WETH
        sqrt_price_x96=1234567890123456789012345678901234,
        liquidity=987654321987654321,
        tick=-201_234,
        sender="0x" + "ab" * 20,
        recipient="0x" + "cd" * 20,
        timestamp=1_700_000_000,
    )
    swap = decode_swap_log(log)
    assert swap.pool == POOL.lower()
    assert (swap.block_number, swap.log_index, swap.tx_index) == (19_000_000, 42, 3)
    assert swap.amount0 == 2_006_000_000
    assert swap.amount1 == -(10**18)
    assert swap.sqrt_price_x96 == 1234567890123456789012345678901234
    assert swap.liquidity == 987654321987654321
    assert swap.tick == -201_234
    assert swap.sender == "0x" + "ab" * 20
    assert swap.recipient == "0x" + "cd" * 20
    assert swap.block_timestamp == 1_700_000_000


def test_timestamp_is_optional() -> None:
    log = make_log(pool=POOL, block=1, log_index=0, amount0=1, amount1=-1, sqrt_price_x96=1 << 96)
    assert decode_swap_log(log).block_timestamp is None


def test_rejects_other_events_truncated_data_and_removed_logs() -> None:
    good = make_log(pool=POOL, block=1, log_index=0, amount0=1, amount1=-1, sqrt_price_x96=1 << 96)

    other_event = {**good, "topics": ["0x" + "00" * 32, *good["topics"][1:]]}
    with pytest.raises(LogDecodeError):
        decode_swap_log(other_event)

    truncated = {**good, "data": good["data"][:-64]}
    with pytest.raises(LogDecodeError):
        decode_swap_log(truncated)

    with pytest.raises(LogDecodeError):
        decode_swap_log({**good, "removed": True})
