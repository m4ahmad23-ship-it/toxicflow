-- LP markouts against the centralised-exchange price 0, 60 and 300 seconds later.
SELECT
    pool_name,
    seconds,
    COUNT(*)                                             AS swaps,
    SUM(notional_usdc)                                   AS volume_usdc,
    SUM(fee_usdc)                                        AS fees_usdc,
    SUM(lp_pnl_usdc - fee_usdc)                          AS adverse_selection_usdc,
    SUM(lp_pnl_usdc)                                     AS net_lp_pnl_usdc,
    1e4 * SUM(lp_pnl_usdc - fee_usdc) / SUM(notional_usdc) AS adverse_selection_bps,
    1e4 * SUM(lp_pnl_usdc) / SUM(notional_usdc)          AS net_lp_pnl_bps,
    -- share of volume on which liquidity providers lost money at this horizon, fee included
    1e2 * SUM(CASE WHEN lp_pnl_usdc < 0 THEN notional_usdc ELSE 0 END) / SUM(notional_usdc) AS toxic_volume_share_pct
FROM cex_markouts
GROUP BY pool_name, seconds
ORDER BY pool_name, seconds;
