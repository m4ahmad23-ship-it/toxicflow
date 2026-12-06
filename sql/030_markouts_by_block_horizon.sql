-- LP markouts against the pool's own price 1, 5 and 25 blocks later.
SELECT
    pool_name,
    n_blocks,
    COUNT(*)                                             AS swaps,
    SUM(notional_usdc)                                   AS volume_usdc,
    SUM(fee_usdc)                                        AS fees_usdc,
    SUM(lp_pnl_usdc - fee_usdc)                          AS adverse_selection_usdc,
    SUM(lp_pnl_usdc)                                     AS net_lp_pnl_usdc,
    1e4 * SUM(lp_pnl_usdc - fee_usdc) / SUM(notional_usdc) AS adverse_selection_bps,
    1e4 * SUM(lp_pnl_usdc) / SUM(notional_usdc)          AS net_lp_pnl_bps
FROM block_markouts
GROUP BY pool_name, n_blocks
ORDER BY pool_name, n_blocks;
