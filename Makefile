BLOCKS ?= 7200
DB ?= data/toxicflow.db
OUT ?= results/local

.PHONY: install check test forge run memo

install:
	python -m pip install -r requirements-dev.txt
	python -m pip install -e .

check:
	python -m ruff check .
	python -m ruff format --check .
	python -m mypy

test:
	python -m pytest -q

forge:
	test -d contracts/lib/forge-std || git clone --depth 1 https://github.com/foundry-rs/forge-std contracts/lib/forge-std
	cd contracts && forge test -vv

# Ingest the latest $(BLOCKS) finalised blocks and run the SQL reports. No API key needed.
run:
	mkdir -p $(OUT)
	python -m toxicflow.ingest --db $(DB) --last-blocks $(BLOCKS) --fetch-klines
	python -m toxicflow.analyze --db $(DB) --out $(OUT)/results.json --summary $(OUT)/summary.md

# Needs MEMO_API_URL, MEMO_API_KEY and MEMO_MODEL.
memo:
	python -m toxicflow.memo --results $(OUT)/results.json --out $(OUT)/memo.md
	python -m toxicflow.verify_memo --results $(OUT)/results.json --memo $(OUT)/memo.md
