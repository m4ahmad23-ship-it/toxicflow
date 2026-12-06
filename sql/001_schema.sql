-- Storage schema. Applied on every connect; every statement is idempotent.

CREATE TABLE IF NOT EXISTS pools (
    address   TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    fee_ppm   INTEGER NOT NULL CHECK (fee_ppm > 0),
    decimals0 INTEGER NOT NULL,
    decimals1 INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS blocks (
    block_number INTEGER PRIMARY KEY,
    timestamp    INTEGER NOT NULL
);

-- One row per Swap log. (block_number, log_index) identifies a log on chain.
-- Raw uint/int256 values do not fit SQLite's 64-bit INTEGER, so they are kept
-- exactly as TEXT. token0_delta, token1_delta and price are whole-unit REAL
-- columns derived from them with Decimal arithmetic at load time.
CREATE TABLE IF NOT EXISTS swaps (
    block_number   INTEGER NOT NULL,
    log_index      INTEGER NOT NULL,
    pool           TEXT NOT NULL REFERENCES pools(address),
    block_hash     TEXT NOT NULL,
    tx_hash        TEXT NOT NULL,
    tx_index       INTEGER NOT NULL,
    sender         TEXT NOT NULL,
    recipient      TEXT NOT NULL,
    amount0_raw    TEXT NOT NULL,
    amount1_raw    TEXT NOT NULL,
    sqrt_price_x96 TEXT NOT NULL,
    liquidity      TEXT NOT NULL,
    tick           INTEGER NOT NULL,
    token0_delta   REAL NOT NULL,  -- pool's change in token0 (USDC); positive = into the pool
    token1_delta   REAL NOT NULL,  -- pool's change in token1 (WETH); positive = into the pool
    price          REAL NOT NULL,  -- pool price after the swap, token0 per token1 (USDC per ETH)
    PRIMARY KEY (block_number, log_index)
);

CREATE INDEX IF NOT EXISTS idx_swaps_pool_block ON swaps (pool, block_number, log_index);
CREATE INDEX IF NOT EXISTS idx_swaps_tx ON swaps (tx_hash);

CREATE TABLE IF NOT EXISTS cex_prices (
    symbol    TEXT NOT NULL,
    open_time INTEGER NOT NULL,  -- unix seconds, start of the 1-minute bar
    open      REAL NOT NULL,
    high      REAL NOT NULL,
    low       REAL NOT NULL,
    close     REAL NOT NULL,
    volume    REAL NOT NULL,
    PRIMARY KEY (symbol, open_time)
);
