# Independent Market Data Verification

This optional extension compares the received market-data file with independently fetched Binance Spot daily candles. It supplements File Integrity, Blockchain Verification and Independent Replay; it does not replace their outcomes.

## Supported scope and status

- Reference selected by the reviewer: **Binance Spot, UTC, closed 1-day candles**, BTCUSDT and ETHUSDT.
- Input: existing `time`, `symbol`, `open`, `high`, `low`, `close`, `volume` Parquet schema, with UTC timestamps and float64 OHLCV. Volume is base-asset volume.
- The sender's `broker` metadata is shown separately as an unauthenticated package declaration. It never chooses a reference endpoint.
- States: **MATCH**, **MISMATCH**, **UNAVAILABLE**, **UNSUPPORTED**, **NOT RUN**. A network error, unsupported format or unrequested check never counts as a match.
- `overall_status` retains the existing core audit verdict. `extended_status=verified` requires both the core verdict and a requested market **MATCH**. Otherwise the requested extended audit is `not_verified`.
- Old reports without this extension display **NOT RUN**. Viewing a historical record does not make another provider request.

The adapter uses the official public, unauthenticated Kline endpoint; no API key, private key, Keystore or transaction is involved. The first implementation has a small provider registry and one `fetch(symbol, start_ms, end_ms, evidence, requests)` contract. Future adapters normalize their responses to UTC opening times and Decimal OHLCV. No provider plugin framework is introduced.

## Comparison and evidence

Fetch in pages of at most 1,000 bars, advance exactly one UTC day beyond the last opening timestamp, and validate consecutive opening/closing times and requested boundaries. Missing, duplicate, unordered or malformed official data is **UNAVAILABLE**, not a successful comparison. Missing or duplicate supplied rows and unequal supplied values are **MISMATCH**.

Compare Decimal values first. When decimal text differs only because of the established float64 storage conversion, require **exact equality to the official Decimal rounded to float64**. There is no adjustable absolute or percentage tolerance. Reports distinguish decimal-equal values from float64-roundtrip matches, and record maximum decimal differences and up to 50 mismatch examples (the total mismatch count is uncapped).

Evidence includes the input SHA-256, adapter version, field/precision policy, requested range, supplied/expected/official counts, matched bars, observation time, request parameters and raw response SHA-256. New reviewer audits save original responses under their own `market-data/` directory. Response and result hashes participate in local freshness checks. Frozen Delivery, Manifest and Proof bytes remain untouched. The final protection check found no changes to 2,353 protected files or any of the earlier 260 historical baseline files.

The date range is the supplied file's minimum/maximum opening time, not an independently established intended research period. Missing rows within that range are checked; removing the same leading/trailing dates from every asset cannot establish what the original intended range was. Provider agreement does not authenticate the sender's acquisition history. Binance may revise historical data.

Requests have fixed official HTTPS destinations, no redirects, response/range/request limits, a bounded time budget and one bounded retry for transient failures. The maximum supported comparison is 10,000 expected bars. Complete Review Package ZIP extraction continues to use the existing safety checks.

## Run locally

From the project root in PowerShell, restart the existing workbench service with its usual profile. For the accepted recovery-network demonstration:

```powershell
$env:ARGO_CHAINLAB_PROFILE = 'recovery-20261203'
& .\build\diagnostics-venv\Scripts\python.exe -u -X utf8 final_project/review_server.py
```

Open `http://127.0.0.1:8765`. In **Reviewer Workspace**:

1. Choose the complete Review Package ZIP, or the extracted delivery directory and its Proof.
2. Confirm the expected trusted publisher independently, as before.
3. In **Independent Market Data Verification (Optional)**, select **Binance Spot · UTC daily · full supplied date range**. Leaving the default makes no market request.
4. Click **Start Independent Review**. Read the three unchanged core results and the separate market-verification card.
5. Expand **Market evidence, precision policy and differences**, then download the complete audit JSON through the existing report download. Keep the new audit folder if raw provider responses are required.

Standalone market-only verification (choose a new evidence directory every time):

```powershell
& .\build\diagnostics-venv\Scripts\python.exe -X utf8 final_project/market_data_verification.py `
  --market-data .\final_project\input\btc_eth_daily.parquet `
  --evidence-directory .\build\market-check-my-run
```

Exit code 0 means MATCH; other recorded statuses return 1. Existing evidence directories are refused instead of overwritten.

Existing receiver CLI also accepts `--market-provider binance_spot` on its `audit` subcommand. Omitting it preserves the original workflow.

## Experiment and acceptance — 2026-12-05 (Asia/Shanghai)

Accepted Williams14 delivery: `delivery-f6c179681c52453ab723feb226fb24d7`, Record **#1**. Input SHA-256: `cbea5398f8947a3b4718029e44819828c7ac30e5919ae8373ebb2524cee1c610`.

| Experiment | Coverage | Result |
|---|---:|---|
| Live official REST vs original Parquet | 2022-01-01–2026-10-31; 1,765 BTC + 1,765 ETH bars | MATCH: 3,530/3,530 |
| OHLCV values | 17,650 decimal comparisons | All equal; 0 roundtrip-only matches; maximum difference 0 |
| Pagination | 1,000 + 765 bars per symbol, four successful GETs | Complete; no missing/duplicate official bars |
| Directory + Proof, real receiver audit | 172 fills, 1,765 daily NAV observations | Core PASS; Record #1 read-only verification PASS; market MATCH |
| Complete Review Package ZIP, real receiver audit | Same accepted research materials | Core PASS; Record #1 read-only verification PASS; market MATCH |
| Changed price / changed volume / nonfinite value | Isolated deterministic fixture copies | MISMATCH |
| Missing / duplicate supplied bar | Isolated deterministic fixture copies | MISMATCH |
| Timeout / HTTP 429 / malformed or partial official data | Simulated failures, no live dependency | UNAVAILABLE |
| Wrong source / symbol / timezone / interval / dtype / unclosed bar | Isolated fixture copies | UNSUPPORTED |
| Default option / old report | No external market fetch | NOT RUN |

Original-vs-provider evidence: `build/market-data-extension/live-full/`. Four responses total 655,707 bytes; their parameters, observation times and SHA-256 values are in `result.json`. Both additional real receiver runs have their own independent official responses.

New acceptance records (historical records were not overwritten):

- Directory: `audit-8ba532410f0646df81587a507310c970`.
- Review Package: `audit-860f9e9464e64bcab5e22211c2126f87`.
- Full reports: `build/market-data-extension/directory-audit.json` and `review_package-audit.json`; raw evidence in `receiver-audits/<audit-id>/market-data/`.

Validation: 10 provider tests, 12 receiver tests, 14 workbench tests, 51 related import/analysis/delivery/ZIP/server/profile/publisher regression tests, and 10 real Chromium UI/payload checks passed. Browser status variants use controlled rendering fixtures; they are not represented as live provider failures. Both entry-point acceptance audits above used real Binance requests, independent replay and read-only chain verification. Screenshots and browser results are in `build/market-data-extension/browser/`.

Offline test commands:

```powershell
& .\build\diagnostics-venv\Scripts\python.exe -X utf8 -m unittest discover -s final_project -p test_market_data_verification.py -v
& .\build\diagnostics-venv\Scripts\python.exe -X utf8 -m unittest discover -s final_project -p test_run_receiver.py -v
& .\build\diagnostics-venv\Scripts\python.exe -X utf8 -m unittest discover -s final_project -p test_workbench.py -v
```

The Chromium check is `node final_project/test_market_verification_browser.mjs`; it expects the acceptance report above and a workbench at `http://127.0.0.1:8876` (override with `WORKBENCH_URL` and `MARKET_AUDIT_JSON`). It captures screenshots and checks default/selected payloads, all five states, old reports and mobile layout. It does not send transactions.

## Interpretation for the final report

Independent Market Data Verification establishes agreement between delivered prices/volumes and the official provider data observed at verification time. It **cannot prove that a historical backtest actually used those inputs**, authenticate historical source/build identity, guarantee strategy effectiveness or eliminate **p-hacking**. Full current-provider agreement and historical execution provenance are separate claims.

Official references: [public market-only endpoints](https://raw.githubusercontent.com/binance/binance-spot-api-docs/master/faqs/market_data_only.md), [Kline schema and pagination](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints), [archive revisions](https://github.com/binance/binance-public-data/blob/master/README.md).
