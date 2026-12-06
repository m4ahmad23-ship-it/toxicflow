-- Does each fee tier clear positive net LP P&L, with and without top-of-block
-- flow? Marked against the CEX price 300 seconds after each swap.
WITH scoped AS (
    SELECT 'all_flow' AS scope, * FROM cex_markouts WHERE seconds = 300
    UNION ALL
    SELECT 'ex_top_of_block' AS scope, * FROM cex_markouts
    WHERE seconds = 300 AND flow_bucket <> 'top_of_block'
)
SELECT
    pool_name,
    fee_ppm,
    scope,
    COUNT(*)                                    AS swaps,
    SUM(notional_usdc)                          AS volume_usdc,
    SUM(fee_usdc)                               AS fees_usdc,
    SUM(lp_pnl_usdc - fee_usdc)                 AS adverse_selection_usdc,
    SUM(lp_pnl_usdc)                            AS net_lp_pnl_usdc,
    1e4 * SUM(lp_pnl_usdc) / SUM(notional_usdc) AS net_lp_pnl_bps
FROM scoped
GROUP BY pool_name, fee_ppm, scope
ORDER BY pool_name, scope;
