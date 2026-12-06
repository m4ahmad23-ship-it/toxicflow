-- Analysis views. Re-created on every run so the definitions are always the
-- versioned ones in this file.
--
-- Conventions (USDC/WETH pools: token0 = USDC, token1 = WETH):
--   usdc_delta, eth_delta  the pool's balance change; positive = into the pool
--   LP P&L of a swap marked at a later price p:
--       lp_pnl = usdc_delta + eth_delta * p
--     what the pool received less what it paid out, valued at p. The swap fee
--     is inside the input amount, so this is fee-inclusive ("net").
--   adverse selection = lp_pnl - fee   (the loss to informed flow before fees)

DROP VIEW IF EXISTS swap_facts;
CREATE VIEW swap_facts AS
SELECT
    s.block_number,
    s.log_index,
    s.pool,
    p.name                AS pool_name,
    p.fee_ppm,
    s.tx_index,
    b.timestamp,
    s.token0_delta        AS usdc_delta,
    s.token1_delta        AS eth_delta,
    s.price               AS price_after,
    ABS(s.token0_delta)   AS notional_usdc,
    CASE WHEN s.token1_delta < 0 THEN 'buy_eth' ELSE 'sell_eth' END AS trader_side,
    -- fee is taken from the input token; an ETH-denominated fee is valued at
    -- the pool price after the swap
    CASE
        WHEN s.token0_delta > 0 THEN s.token0_delta * p.fee_ppm / 1e6
        ELSE s.token1_delta * p.fee_ppm / 1e6 * s.price
    END                   AS fee_usdc,
    -- position of the transaction inside its block: a proxy for flow type.
    -- The first slots are where CEX-DEX arbitrage and other MEV usually lands.
    CASE
        WHEN s.tx_index <= 3 THEN 'top_of_block'
        WHEN s.tx_index > 10 THEN 'late_block'
        ELSE 'mid_block'
    END                   AS flow_bucket
FROM swaps s
JOIN pools p ON p.address = s.pool
LEFT JOIN blocks b ON b.block_number = s.block_number;

-- Each swap marked against the same pool's price N blocks later (the price
-- after the last swap at or before block + N). Swaps whose horizon runs past
-- the last swap block of the pool are left out, not marked early.
DROP VIEW IF EXISTS block_markouts;
CREATE VIEW block_markouts AS
WITH horizons(n_blocks) AS (VALUES (1), (5), (25)),
last_block AS (SELECT pool, MAX(block_number) AS max_block FROM swaps GROUP BY pool)
SELECT
    f.pool_name,
    f.fee_ppm,
    f.block_number,
    f.log_index,
    f.flow_bucket,
    h.n_blocks,
    f.notional_usdc,
    f.fee_usdc,
    f.usdc_delta + f.eth_delta * (
        SELECT s2.price
        FROM swaps s2
        WHERE s2.pool = f.pool AND s2.block_number <= f.block_number + h.n_blocks
        ORDER BY s2.block_number DESC, s2.log_index DESC
        LIMIT 1
    ) AS lp_pnl_usdc
FROM swap_facts f
CROSS JOIN horizons h
JOIN last_block lb ON lb.pool = f.pool
WHERE f.block_number + h.n_blocks <= lb.max_block;

-- Each swap marked against the centralised-exchange price: the open of the
-- first 1-minute bar starting at or after swap time + horizon. Using the next
-- bar's open means no price from before the horizon is used.
DROP VIEW IF EXISTS cex_markouts;
CREATE VIEW cex_markouts AS
WITH horizons(seconds) AS (VALUES (0), (60), (300))
SELECT
    f.pool_name,
    f.fee_ppm,
    f.block_number,
    f.log_index,
    f.flow_bucket,
    h.seconds,
    f.notional_usdc,
    f.fee_usdc,
    f.usdc_delta + f.eth_delta * c.open AS lp_pnl_usdc
FROM swap_facts f
CROSS JOIN horizons h
JOIN cex_prices c
  ON c.symbol = 'ETHUSDC'
 AND c.open_time = ((f.timestamp + h.seconds + 59) / 60) * 60;
