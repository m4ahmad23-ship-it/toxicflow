-- Toxic-flow split: 300-second CEX markouts by position in the block.
SELECT
    pool_name,
    flow_bucket,
    COUNT(*)                                             AS swaps,
    SUM(notional_usdc)                                   AS volume_usdc,
    1e2 * SUM(notional_usdc) / SUM(SUM(notional_usdc)) OVER (PARTITION BY pool_name) AS volume_share_pct,
    SUM(fee_usdc)                                        AS fees_usdc,
    1e4 * SUM(lp_pnl_usdc - fee_usdc) / SUM(notional_usdc) AS adverse_selection_bps,
    1e4 * SUM(lp_pnl_usdc) / SUM(notional_usdc)          AS net_lp_pnl_bps
FROM cex_markouts
WHERE seconds = 300
GROUP BY pool_name, flow_bucket
ORDER BY pool_name, flow_bucket;
