-- Hourly swap count, volume and fee revenue per pool.
SELECT
    pool_name,
    (timestamp / 3600) * 3600 AS hour_start,
    COUNT(*)                  AS swaps,
    SUM(notional_usdc)        AS volume_usdc,
    SUM(fee_usdc)             AS fees_usdc
FROM swap_facts
WHERE timestamp IS NOT NULL
GROUP BY pool_name, hour_start
ORDER BY pool_name, hour_start;
