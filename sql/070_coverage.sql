-- What the sample covers: the window per pool and how many swaps have a
-- reference price at the longest horizon. Read this before any other report.
SELECT
    f.pool_name,
    MIN(f.block_number)                                  AS first_block,
    MAX(f.block_number)                                  AS last_block,
    strftime('%Y-%m-%d %H:%M:%S', MIN(f.timestamp), 'unixepoch') AS first_swap_utc,
    strftime('%Y-%m-%d %H:%M:%S', MAX(f.timestamp), 'unixepoch') AS last_swap_utc,
    COUNT(*)                                             AS swaps,
    COUNT(DISTINCT f.block_number)                       AS blocks_with_swaps,
    (SELECT COUNT(*) FROM cex_markouts m
      WHERE m.pool_name = f.pool_name AND m.seconds = 300) AS swaps_with_cex_price_300s
FROM swap_facts f
GROUP BY f.pool_name
ORDER BY f.pool_name;
