# Results

Every figure below is the output of a query in `sql/`. bps are of USDC volume.

## Sample coverage

`sql/070_coverage.sql`

| pool_name | first_block | last_block | first_swap_utc | last_swap_utc | swaps | blocks_with_swaps | swaps_with_cex_price_300s |
|---|---|---|---|---|---|---|---|
| USDC/WETH 0.05% | 26566831 | 26574029 | 2026-12-05 22:00:59 | 2026-12-06 22:03:59 | 10,358 | 4,913 | 10,358 |
| USDC/WETH 0.30% | 26566836 | 26574020 | 2026-12-05 22:01:59 | 2026-12-06 22:02:11 | 1,757 | 1,286 | 1,757 |

## Fee tiers: net LP P&L at 300 seconds against the CEX price

`sql/060_fee_tier_pnl.sql`

| pool_name | fee_ppm | scope | swaps | volume_usdc | fees_usdc | adverse_selection_usdc | net_lp_pnl_usdc | net_lp_pnl_bps |
|---|---|---|---|---|---|---|---|---|
| USDC/WETH 0.05% | 500 | all_flow | 10,358 | 60,892,254.09 | 30,434.32 | -10,698.18 | 19,736.14 | 3.24 |
| USDC/WETH 0.05% | 500 | ex_top_of_block | 9,660 | 51,550,414.74 | 25,766.37 | -21,685.27 | 4,081.10 | 0.79 |
| USDC/WETH 0.30% | 3,000 | all_flow | 1,757 | 72,158,306.06 | 216,460.65 | -80,242.38 | 136,218.27 | 18.88 |
| USDC/WETH 0.30% | 3,000 | ex_top_of_block | 1,640 | 52,479,243.86 | 157,487.20 | -114,491.65 | 42,995.56 | 8.19 |

## Flow split by position in the block (300 seconds, CEX price)

`sql/050_flow_split.sql`

| pool_name | flow_bucket | swaps | volume_usdc | volume_share_pct | fees_usdc | adverse_selection_bps | net_lp_pnl_bps |
|---|---|---|---|---|---|---|---|
| USDC/WETH 0.05% | late_block | 8,856 | 46,574,527.88 | 76.49 | 23,279.22 | -3.32 | 1.68 |
| USDC/WETH 0.05% | mid_block | 804 | 4,975,886.86 | 8.17 | 2,487.15 | -12.51 | -7.52 |
| USDC/WETH 0.05% | top_of_block | 698 | 9,341,839.35 | 15.34 | 4,667.95 | 11.76 | 16.76 |
| USDC/WETH 0.30% | late_block | 1,487 | 49,236,256.28 | 68.23 | 147,747.36 | -22.68 | 7.33 |
| USDC/WETH 0.30% | mid_block | 153 | 3,242,987.58 | 4.49 | 9,739.84 | -8.77 | 21.26 |
| USDC/WETH 0.30% | top_of_block | 117 | 19,679,062.20 | 27.27 | 58,973.44 | 17.40 | 47.37 |

## Markouts against the CEX price

`sql/040_markouts_vs_cex.sql`

| pool_name | seconds | swaps | volume_usdc | fees_usdc | adverse_selection_usdc | net_lp_pnl_usdc | adverse_selection_bps | net_lp_pnl_bps | toxic_volume_share_pct |
|---|---|---|---|---|---|---|---|---|---|
| USDC/WETH 0.05% | 0 | 10,358 | 60,892,254.09 | 30,434.32 | -12,937.71 | 17,496.61 | -2.12 | 2.87 | 50.05 |
| USDC/WETH 0.05% | 60 | 10,358 | 60,892,254.09 | 30,434.32 | -13,483.38 | 16,950.95 | -2.21 | 2.78 | 47.76 |
| USDC/WETH 0.05% | 300 | 10,358 | 60,892,254.09 | 30,434.32 | -10,698.18 | 19,736.14 | -1.76 | 3.24 | 47.20 |
| USDC/WETH 0.30% | 0 | 1,757 | 72,158,306.06 | 216,460.65 | -86,648.03 | 129,812.62 | -12.01 | 17.99 | 45.96 |
| USDC/WETH 0.30% | 60 | 1,757 | 72,158,306.06 | 216,460.65 | -90,179.12 | 126,281.53 | -12.50 | 17.50 | 41.58 |
| USDC/WETH 0.30% | 300 | 1,757 | 72,158,306.06 | 216,460.65 | -80,242.38 | 136,218.27 | -11.12 | 18.88 | 39.67 |

## Markouts against the pool's own later price

`sql/030_markouts_by_block_horizon.sql`

| pool_name | n_blocks | swaps | volume_usdc | fees_usdc | adverse_selection_usdc | net_lp_pnl_usdc | adverse_selection_bps | net_lp_pnl_bps |
|---|---|---|---|---|---|---|---|---|
| USDC/WETH 0.05% | 1 | 10,357 | 60,886,372.31 | 30,431.38 | -10,795.11 | 19,636.27 | -1.77 | 3.23 |
| USDC/WETH 0.05% | 5 | 10,347 | 60,858,004.41 | 30,417.20 | -11,714.90 | 18,702.30 | -1.92 | 3.07 |
| USDC/WETH 0.05% | 25 | 10,311 | 60,641,567.58 | 30,309.02 | -10,567.12 | 19,741.90 | -1.74 | 3.26 |
| USDC/WETH 0.30% | 1 | 1,756 | 72,141,704.13 | 216,410.70 | -40,168.27 | 176,242.43 | -5.57 | 24.43 |
| USDC/WETH 0.30% | 5 | 1,754 | 72,068,846.75 | 216,191.52 | -53,517.45 | 162,674.07 | -7.43 | 22.57 |
| USDC/WETH 0.30% | 25 | 1,751 | 71,781,516.18 | 215,327.49 | -81,639.66 | 133,687.84 | -11.37 | 18.62 |
