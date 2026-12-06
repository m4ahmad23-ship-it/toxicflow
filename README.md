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
- **Provider-agnostic ingestion.** `eth_getLogs` caps differ from 10 blocks to 10,000 depending on the provider. `src/toxicflow/rpc.py` halves the span whenever a request is refused and keeps the smaller span.
- **Idempotent loads.** Swaps are keyed on `(block_number, log_index)`. Re-running a range rewrites the same rows, and a reorganised block replaces the old one.
- **All maths in SQL.** `sql/010_views.sql` defines the markouts; `sql/020`–`060` are the reports. Python only runs the files.
- **A real Solidity piece.** `contracts/src/SwapEmitter.sol` emits the same event with chosen inputs. A Foundry test checks the log layout, and `tests/fixtures/evm_swap_logs.json` holds logs produced by a real EVM, so the decoder is tested against the EVM's own ABI encoding.
- **A verified memo.** `src/toxicflow/memo.py` asks a model to write a short deployment memo from the results. `src/toxicflow/verify_memo.py` extracts every number in it and fails the run if one is not in the SQL output. The model does no arithmetic, and a sum it worked out for itself is rejected too.

## Run it

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -e .

python -m pytest -q          # 28 tests, no network
python -m ruff check . && python -m mypy

# Solidity test (needs Foundry)
git clone --depth 1 https://github.com/foundry-rs/forge-std contracts/lib/forge-std
(cd contracts && forge test -vv)

export RPC_URL=https://<your-ethereum-mainnet-endpoint>
python -m toxicflow.ingest --db data/toxicflow.db --from-block <N> --to-block <M> \
    --klines-csv data/ETHUSDC-1m-<date>.csv
python -m toxicflow.analyze --db data/toxicflow.db --out results/results.json
```

Reference prices are Binance's public daily kline files (`data.binance.vision`, `spot/daily/klines/ETHUSDC/1m/`). The `real-run` workflow under `.github/workflows/` does the whole thing for a block range from the Actions tab and uploads the results as an artifact. It needs one repository secret, `RPC_URL`.

For the memo, set `MEMO_API_URL`, `MEMO_API_KEY` and `MEMO_MODEL` to any OpenAI-compatible chat-completions endpoint, then:

```bash
python -m toxicflow.memo --results results/results.json --out results/memo.md
python -m toxicflow.verify_memo --results results/results.json --memo results/memo.md
```

## Results

No real-run results are published yet. They will go in `results/published/` with the block range, the run date and the verified memo.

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
src/toxicflow/   abi, price, rpc, db, cex, ingest, analyze, memo, verify_memo
sql/             001 schema, 010 views, 020-060 reports
contracts/       SwapEmitter.sol and its Foundry test
tests/           unit tests, a hand-computed end-to-end dataset, the EVM fixture
tools/           make_evm_fixture.py
```

Built in December 2026 with Claude Code as a pair programmer.
