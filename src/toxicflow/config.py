"""The two pools compared: the same pair at two fee tiers on Ethereum mainnet."""

from __future__ import annotations

from .db import Pool

USDC_DECIMALS = 6
WETH_DECIMALS = 18

POOLS = (
    Pool(
        address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
        name="USDC/WETH 0.05%",
        fee_ppm=500,
        decimals0=USDC_DECIMALS,
        decimals1=WETH_DECIMALS,
    ),
    Pool(
        address="0x8ad599c3a0ff1de082011efddc58f1908eb6e6d8",
        name="USDC/WETH 0.30%",
        fee_ppm=3000,
        decimals0=USDC_DECIMALS,
        decimals1=WETH_DECIMALS,
    ),
)

CEX_SYMBOL = "ETHUSDC"

# Public endpoints that need no API key, tried in order. Limits vary and change;
# pass --rpc-url or set RPC_URL to use a private endpoint instead.
DEFAULT_RPC_URLS = (
    "https://ethereum-rpc.publicnode.com",
    "https://eth.merkle.io",
    "https://rpc.mevblocker.io",
)

# "Latest" windows stop this many blocks behind the head, about two epochs, so
# the blocks ingested are finalised and cannot be reorganised.
CONFIRMATIONS = 64

# The longest markout horizon, used to size the reference-price window.
MAX_HORIZON_SECONDS = 300
