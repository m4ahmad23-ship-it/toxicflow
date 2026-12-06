# Design notes

Why each piece is built the way it is, and what it would take to make it stronger.

## 1. Decoding raw logs instead of using a wrapper

A `Swap` log has three topics and one data blob. `topics[0]` is the keccak-256 hash of the event signature `Swap(address,address,int256,int256,uint160,uint128,int24)`. `topics[1]` and `topics[2]` are the indexed `sender` and `recipient`, left-padded to 32 bytes. The data blob is five 32-byte words in declaration order: `amount0`, `amount1`, `sqrtPriceX96`, `liquidity`, `tick`.

Signed fields are two's complement over the full 256 bits, including the `int24` tick, which the ABI sign-extends. The decoder also rejects values outside their Solidity type range, a wrong topic, a truncated blob and logs flagged `removed`.

The test for this is deliberately independent of the decoder. `tests/helpers.py` encodes logs in Python, which could share a mistake with the decoder, so `tests/fixtures/evm_swap_logs.json` holds logs emitted by `contracts/src/SwapEmitter.sol` running in a real EVM, including the extremes of every type.

## 2. Where exactness is kept and where it is given up

`sqrtPriceX96` is a Q64.96 number of up to 160 bits. Its square does not fit a float64, so the price is computed as `10^(dec1 - dec0) * 2^192 / sqrt^2` in `Decimal`.

Raw amounts are `int256` and SQLite integers are 64-bit, so the raw values are stored as text, losslessly. The analysis columns (`token0_delta`, `token1_delta`, `price`) are converted once, with `Decimal`, into whole-unit `REAL` columns. Aggregation in SQL is therefore float64, which carries 15 to 16 significant digits: enough for sums of dollar amounts, and the exact values remain in the table if a result ever needs re-deriving.

## 3. Keys, idempotency and reorganisations

`(block_number, log_index)` identifies a log on a chain. Using it as the primary key with `INSERT OR REPLACE` makes loading idempotent, and means that if a block is reorganised, ingesting the range again overwrites the stale rows. `block_hash` is stored so a stale row can be recognised.

What is not handled: a swap that existed in an orphaned block and has no counterpart in the canonical one would stay in the table. Ingesting only blocks a few minutes behind the head, or checking stored hashes against the canonical chain, would close that.

## 4. Block-range limits

`eth_getLogs` limits are not standardised. Some providers cap the block span (10 on one popular free tier, 500 to 10,000 elsewhere) and some cap the result count. The fetcher starts at 2,000 blocks, halves the span on any refusal and keeps the smaller span, so it settles at whatever the provider allows without a per-provider table. A single block that still fails is raised, not skipped.

Three public endpoints are configured as defaults and tried in order, because they differ in what they serve: some answer `eth_getLogs` only for recent blocks. A refusal from one endpoint moves to the next, and only if all refuse does the span get halved. HTTP 429 and 5xx replies are retried with exponential backoff first.

A "latest N blocks" window ends 64 blocks behind the head, about two epochs. Those blocks are finalised, which removes the reorganisation case in section 3 for the default way of running.

Block timestamps come from the log itself when the node includes `blockTimestamp`, and otherwise from batched `eth_getBlockByNumber` calls for only the blocks that have swaps.

## 5. The markout

The pool is treated as the counterparty to every swap. If it received `usdc_delta` and `eth_delta` (one of them negative), then at a later price `p` the trade is worth `usdc_delta + eth_delta * p` to liquidity providers. The fee is part of the input amount, so that figure is net of nothing: it already includes the fee. Subtracting the fee leaves the adverse-selection component, which is negative when the price keeps moving in the trader's direction.

This is the flow-level counterpart of loss-versus-rebalancing (Milionis, Moallemi, Roughgarden and Zhang, 2022): LPs lose to arbitrageurs who trade against a stale pool price, and fees are what they are paid for it.

## 6. Two reference prices

The block markout uses the pool's own later price. It needs no outside data, but the pool's price is moved by the very swaps being measured and is pulled back by arbitrage, so it understates how informed a trade was.

The CEX markout uses Binance ETHUSDC, where price discovery for this pair mostly happens. The reference is the open of the first one-minute bar that starts at or after `swap time + horizon`. Taking the next bar's open guarantees no price from before the horizon is used; the cost is up to 60 seconds of extra delay, which is why the "0 second" horizon is really "within the next minute".

## 7. The flow split

Arbitrage against a centralised exchange is a race to be first in the block, so it concentrates in the earliest transaction slots. Bucketing by `tx_index` (0 to 3, 4 to 10, above 10) is free, since every log carries it, and separates most of that flow from retail and aggregator flow. It is a proxy: it will mislabel some transactions in both directions, and it should be read as a split of the block, not a classification of intent.

The report also gives a toxic volume share: the fraction of volume on which liquidity providers lost money at the horizon after the fee. It is a count of losing volume, not a size of loss, so it should be read next to the bps figure and never instead of it.

## 8. Where the model is allowed

All arithmetic is in SQL files under version control. The model receives the results JSON and writes prose. The verifier then pulls every number out of the memo and requires each to equal a result value at the precision written, allowing only a short list of study-design constants (horizons, fee tiers, thresholds). A number the model derived itself, even a correct sum, fails. The intent is that a reader can trust any figure in the memo without rereading the SQL.

## 9. How results get published

`runs/request.txt` is the only way a published result comes into being. Changing it on `main` starts a workflow that ingests, runs the SQL and commits the outputs with the run id and the commit that requested them. Nothing is typed into a results file by hand, and the memo is committed only if the verifier passes it.

The trade-off is that a run reflects whatever window was latest when it started, so two runs are not comparable unless their windows are. `070_coverage.sql` states the window for that reason.

## 10. What would make it stronger

- One-second klines, or trades, for the reference price.
- Liquidity-weighted results using the `liquidity` field, and position-level P&L for a chosen range.
- Sandwich and backrun detection from transaction ordering instead of a `tx_index` threshold.
- A hedged version: the same flow with inventory offset on the CEX at each horizon.
- More pairs and chains. Only `config.py` and the decimals change.
- Uniswap v4. Its pools live in one `PoolManager` contract and its `Swap` event has a different layout (a pool id topic and a fee field), so it needs its own decoder and a filter on pool id.
