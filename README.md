# toxicflow

Does a Uniswap v3 liquidity provider in ETH/USDC actually get paid for the flow it serves, and how much of the answer is decided in the first few transactions of each block?

This repo answers that from raw Ethereum event logs. It ingests every `Swap` on the two main USDC/WETH pools (0.05% and 0.30% fee tiers), stores them in SQLite and measures each swap the way a market maker would: fee earned against what the trade cost once the price moved.

## What it measures

For every swap the pool's balances change by `usdc_delta` and `eth_delta` (positive means into the pool). Marked at a later reference price `p`:

```
lp_pnl            = usdc_delta + eth_delta * p      what the pool got less what it gave, fee included
adverse_selection = lp_pnl - fee                    the loss to better-informed flow, before fees
```

Two reference prices are used:

| Markout | Reference price | Horizons |
|---|---|---|
| Block | the same pool's price N blocks later | +1, +5, +25 blocks |
| CEX | Binance ETHUSDC, open of the first 1-minute bar at or after the horizon | 0, 60, 300 seconds |

Each swap is also tagged by its position in the block (`tx_index`): 0 to 3 is `top_of_block`, 4 to 10 is `mid_block` and anything later is `late_block`. Top-of-block is where CEX-DEX arbitrage and other MEV usually lands, so the split is a cheap proxy for informed against uninformed flow. The final report asks whether each fee tier clears a positive net LP P&L with and without that top-of-block flow.

## How it is built

```
eth_getLogs ──► decode raw log ──► SQLite ──► versioned SQL ──► results.json ──► memo ──► verifier
 (chunked)      (topics + data)    (swaps,     (views and        (every number     (LLM,    (fails the run on
                                   blocks,      reports)          comes from SQL)   prose    any number not in
                                   cex_prices)                                      only)    the results)
```

- **Raw EVM decoding.** `src/toxicflow/abi.py` identifies the event by its `topic0`, reads the two indexed addresses from the topics and the five other fields from the 32-byte data words. No web3 wrapper.
- **Exact prices.** `sqrtPriceX96` squared needs about 220 bits. `src/toxicflow/price.py` uses integers and `Decimal`; the raw values are stored losslessly as text.
- **Provider-agnostic ingestion.** `eth_getLogs` caps differ from 10 blocks to 10,000 depending on the provider. `src/toxicflow/rpc.py` halves the span whenever a request is refused and keeps the smaller span, backs off on rate limits and falls back across endpoints. "Latest" windows stop 64 blocks behind the head so only finalised blocks are ingested.
- **Idempotent loads.** Swaps are keyed on `(block_number, log_index)`. Re-running a range rewrites the same rows, and a reorganised block replaces the old one.
- **All maths in SQL.** `sql/010_views.sql` defines the markouts; `sql/020` to `070` are the reports. Python only runs the files.
- **A real Solidity piece.** `contracts/src/SwapEmitter.sol` emits the same event with chosen inputs. A Foundry test checks the log layout, and `tests/fixtures/evm_swap_logs.json` holds logs produced by a real EVM, so the decoder is tested against the EVM's own ABI encoding.
- **A verified memo.** `src/toxicflow/memo.py` asks a model to write a short deployment memo from the results. `src/toxicflow/verify_memo.py` extracts every number in it and fails the run if one is not in the SQL output. The model does no arithmetic, and a sum it worked out for itself is rejected too.

## Run it

```bash
make install        # dev tools and an editable install
make check test     # ruff, mypy (strict) and 38 tests, no network
make forge          # the Solidity test, needs Foundry

make run            # the latest 7,200 finalised blocks, about a day; no API key needed
```

`make run` is two commands:

```bash
python -m toxicflow.ingest --db data/toxicflow.db --last-blocks 7200 --fetch-klines
python -m toxicflow.analyze --db data/toxicflow.db --out results/local/results.json \
    --summary results/local/summary.md
```

By default the swaps come from public Ethereum endpoints tried in order and the reference prices from Binance's market-data API, none of which need a key. Pass `--rpc-url` or set `RPC_URL` to use a private endpoint, `--from-block` and `--to-block` for an explicit range, and `--klines-csv` to load Binance's daily kline files instead.

For the memo, set `MEMO_API_URL`, `MEMO_API_KEY` and `MEMO_MODEL` to any OpenAI-compatible chat-completions endpoint and run `make memo`.

## Published runs

Runs are requested in version control. Changing `runs/request.txt` on `main` starts the `real-run` workflow, which ingests the latest finalised blocks, runs the SQL and commits `results.json`, `summary.md` and the run log to `results/published/<first block>-<last block>/`. Every published number therefore has a commit that asked for it and a workflow run that produced it.

### First run: 5 to 6 December 2026

7,200 blocks (26566830 to 26574029), 12,115 swaps, every one matched to a reference price. Net LP P&L is marked against Binance 300 seconds after each swap.

| Pool | Swaps | Volume (USDC) | Fee | Adverse selection | Net LP P&L | Net without top-of-block flow |
|---|---:|---:|---:|---:|---:|---:|
| USDC/WETH 0.05% | 10,358 | 60,892,254 | 5 bps | -1.76 bps | 3.24 bps | 0.79 bps |
| USDC/WETH 0.30% | 1,757 | 72,158,306 | 30 bps | -11.12 bps | 18.88 bps | 8.19 bps |

Both tiers kept part of their fees over this day, with adverse selection taking about a third. The surprise is the flow split: top-of-block flow was the most profitable flow for liquidity providers, the opposite of the hypothesis that it carries the informed arbitrage. On the 0.30% pool that result rests on 117 swaps, so it is an open question and not a conclusion.

This is one day with no confidence intervals. The full tables, the findings note and the run log are in [`results/published/26566830-26574029/`](results/published/26566830-26574029/).

One check has been done on synthetic data: when prices follow a random walk with no informed flow, net LP P&L at the block horizons comes out at the fee tier (about 5 bps and 30 bps), which is what the accounting should give.

## What this does not show

- **It is pool-level flow P&L, not a position's P&L.** It values what the pool as a whole received and paid per swap. A real position has a price range, pays gas and is diluted by just-in-time liquidity.
- **`tx_index` is a proxy.** It does not label a transaction as arbitrage. Private order flow and builder ordering blur it.
- **One-minute reference bars are coarse** against 12-second blocks. One-second klines exist and would tighten the CEX markouts.
- **Fees paid in ETH are valued at the pool price after the swap**, which is an approximation.
- **No hedging.** A market maker would hedge inventory on the CEX; this measures the unhedged flow.

`docs/DESIGN.md` explains each choice in more detail.

## Layout

```
src/toxicflow/   abi, price, rpc, db, cex, ingest, analyze, report, memo, verify_memo
sql/             001 schema, 010 views, 020-070 reports
runs/            request.txt, the version-controlled run request
results/         published/ holds one folder per real run
contracts/       SwapEmitter.sol and its Foundry test
tests/           unit tests, a hand-computed end-to-end dataset, the EVM fixture
tools/           make_evm_fixture.py
```

Built in December 2026 with Claude Code as a pair programmer.
