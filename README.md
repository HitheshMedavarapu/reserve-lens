# Reserve Lens

**How much of an Aave USDC reserve could suppliers withdraw at once?**

Reserve Lens monitors a model vault with a single allocation to Aave V3 on Ethereum. It pairs a read-only EVM integration with historical lending data and two interactive stress tests. This independent research demo has no affiliation with Gauntlet. It never requests wallet access or moves assets.

## Run in one command

```sh
docker compose up --build
```

Open [localhost:8000](http://localhost:8000). **Snapshot** replays [Ethereum block 26736210](https://etherscan.io/block/26736210) and the saved DeFiLlama series. No keys required. **Live** requests fresh data and polls about every five minutes while open. Stop with `docker compose down`. The PostgreSQL volume persists.

### Try a liquidity shock

1. Select Snapshot. The pool holds about $383.7M in idle USDC against $2.745B of supplier claims. Cash coverage is 13.98%.
2. Move the withdrawal slider from 10% to 15%. A $109.2M cushion becomes a $28.0M shortfall before repayments. This measures immediate liquidity, not insolvency.
3. Switch the chart between supply APY and TVL. Hover over observations to inspect the underlying values.
4. In the separate borrower scenario, increase the price drop from 25% to 40%. Health factor falls from 1.20 to 0.96. This hypothetical borrower crosses the [liquidation boundary](https://aave.com/help/borrowing/liquidations). No actual account is tracked.

## Data and assumptions

| Input | Measurement |
| --- | --- |
| [USDC](https://etherscan.io/token/0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48) | Web3.py calls balanceOf(aUSDC) for available cash. |
| [Aave V3 aUSDC](https://etherscan.io/token/0x98C23E9d8f34FEFb1B7BD6a91B7FF122F4e16F5c) | totalSupply() proxies supplier claims. Both calls use the same mainnet block and six decimals. |
| [DeFiLlama yields](https://yields.llama.fi/chart/aa70268e-4b52-42bf-a116-608b370f9501) | Latest 30 observations of pool TVL and APY. TVL is the provider's pool metric, distinct from gross supplier claims. APY is a yield indicator, not realized vault performance. |

Cash coverage = idle cash / supplier claims. **Critical** below 5%, **Watch** below 15% or when TVL declines at least 20% over seven observation intervals, **Normal** otherwise. Critical takes precedence. These are illustrative thresholds without historical calibration.

Withdrawal gap = idle cash − claims × redemption fraction. The model assumes USDC at $1, no simultaneous inflows and unrestricted withdrawals. Borrower health factor = $100,000 × (1 − price shock) × 80% / $50,000. Fixed debt and threshold isolate collateral sensitivity. Oracle delays, protocol pauses, bad debt and liquidation execution are outside scope. The two feeds can have different timestamps.

## Architecture

React and TypeScript → FastAPI → Web3.py and DeFiLlama → LangGraph assessment and narration → PostgreSQL JSONB archive. The UI and REST API share a container. Live collection is demand driven. Each process caches each mode for five minutes. A failed live fetch returns 503 and never substitutes sample data.

- [API explorer](http://localhost:8000/docs) includes `GET /api/report?live=true`.
- Set `ETH_RPC_URL` to override the public Ethereum RPC.
- Set `OPENAI_API_KEY` in your shell before starting Compose to enable paid summaries for both modes. Optional `OPENAI_MODEL` defaults to gpt-4.1-mini. Only aggregate metrics and the deterministic status go to the Responses API. The model cannot change the rating. Missing credentials or API errors leave a labeled rules-based brief.
- Compose supplies a local-only database password. Without `DATABASE_URL`, standalone FastAPI skips persistence. Inspect collected blocks with the query below.

```sh
docker compose exec db psql -U lens -c "SELECT block, report->>'status' AS status FROM snapshots ORDER BY block DESC LIMIT 10"
```

## Development and tests

Use Python 3.12 and Node 24. Rebuild after editing the frontend.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm ci
npm run build
python -m pytest -q
uvicorn app:app --reload
```

Tests cover threshold boundaries, snapshot math, failed data providers and mocked OpenAI success and failure. Set TEST_DATABASE_URL to a disposable PostgreSQL database for the idempotent insert test. GitHub Actions supplies PostgreSQL 16, builds the UI, runs Pytest and builds the image.

## AWS deployment template

[infra/task.json](infra/task.json) is an unprovisioned ECS Fargate task definition. Build the Dockerfile for linux/amd64, push to ECR and substitute the image URI, execution role ARN and Secrets Manager ARN containing a PostgreSQL connection URL for RDS. Grant the execution role ECR pull and secret read access. Provide outbound HTTPS for data providers and allow database access only from the task security group. Use a private service or authenticated load balancer with rate limits before enabling paid AI. No AWS resources are created by local setup.
