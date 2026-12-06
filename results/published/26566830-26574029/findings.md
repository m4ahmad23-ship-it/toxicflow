# Findings

One day of swaps on both pools. `summary.md` has the full tables and the exact window, `results.json` the unrounded values. Every figure here is a query output and this file passes `python -m toxicflow.verify_memo`.

## What the numbers say

- **Both fee tiers kept part of their fees.** Marked against Binance 300 seconds after each swap, the 0.05% pool netted 3.24 bps on 60,892,254.09 USDC of volume. The 0.30% pool netted 18.88 bps on 72,158,306.06 USDC.
- **Adverse selection took about a third of the fee in both pools.** It cost 1.76 bps on the 0.05% pool and 11.12 bps on the 0.30% pool.
- **Close to half the volume lost money for liquidity providers.** At that horizon the losing share was 47.20% of volume on the 0.05% pool and 39.67% on the 0.30% pool.
- **Top-of-block flow did the opposite of the hypothesis.** It was the most profitable flow for liquidity providers: 16.76 bps net on the 0.05% pool and 47.37 bps on the 0.30% pool. Without it the 0.05% pool nets 0.79 bps and the 0.30% pool 8.19 bps.
- **The weakest flow was mid-block on the 0.05% pool** at -7.52 bps net over 804 swaps.

## How far to trust it

- This is one day with no confidence intervals. A different day could move every figure.
- The top-of-block result on the 0.30% pool rests on 117 swaps that carry 27.27% of the pool's volume, so a few large trades decide it.
- Treat the flow split as an open question. One reading is that top-of-block flow in these pools is large orders whose price impact then reverts, with the arbitrage that corrects them landing behind in the same block. Testing that needs more days and a look at individual transactions.
