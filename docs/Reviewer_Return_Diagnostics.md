# Reviewer Return Diagnostics

The reviewer result now includes a collapsed **Return Diagnostics · Receiver-recomputed diagnostics** section. It is available after a new independent review and when opening a saved review from History. Restart the Python workbench service to load the new presentation API, then refresh the browser.

The section reuses the researcher's metric cards, chart renderer, annual/regime/concentration tables and filterable trade trace. It shows total return, maximum drawdown, final portfolio NAV, fill count, annual performance, market states, profit concentration, exposure and transaction fees. Reviewer charts include NAV versus the existing buy-and-hold benchmark, drawdown from the previous NAV peak, close exposure and daily fee contribution.

## Data provenance

- Metrics come from the **receiver audit record**, not the sender analysis.
- Chart inputs are read only from the receiver's own `receiver-analysis/<analysis-id>/snapshot/` directory. Market/trade files must match the receiver analysis input hashes, and the receiver analysis must agree with the receiver report's identifiers, diagnostics and account results.
- Chart construction reuses Qiyuan's existing `regime_analysis` functions. Drawdown uses the existing `NAV / cumulative maximum NAV - 1` definition. Displaying a report does not run Argo, rerun an audit, fetch Binance data or query the chain.
- If a snapshot or receiver analysis is unavailable, existing report metrics remain readable with an explicit warning. No sender analysis or external sender-store path is substituted. Unsupported or absent diagnostics have an explicit empty state.
- Historical/stale observations are labelled. Diagnostics are descriptive research analysis, **not strategy reliability certification or a guarantee of future profit**.

The persisted audit record, four verification results, Delivery format, Manifest, Proof and original audit workflow remain unchanged. Chart/trade data is a read-only presentation DTO added by the workbench API.

## Actual Williams14 acceptance — 2026-12-05

Reused accepted audit `audit-8ba532410f0646df81587a507310c970`, receiver analysis `analysis-2c9c15a5ec5e4546b72fd02154e4f9db`, delivery `delivery-f6c179681c52453ab723feb226fb24d7`. This round loaded existing receiver evidence; it did not create a new research package or rerun the historical audit.

| Observation | Result |
|---|---:|
| Saved simulated total return | 54.09% |
| Saved maximum portfolio drawdown | -40.30% |
| Saved final portfolio NAV | 15,408.96 USDT |
| Receiver trade details | 172 fills |
| Receiver chart coverage | 1,765 daily observations |
| Existing core results | File integrity, chain and replay: PASS |
| Saved independent market verification | MATCH, 3,530 bars; not refetched |
| Chart consistency | Final NAV matches report; minimum drawdown matches saved maximum drawdown |

Validation: five focused Python tests and 48 relevant regression tests passed. Nine real Chromium checks passed against the actual history API: collapsed default, receiver label/scope, four finite charts, actual metrics/tables/trade filters, four unchanged checks, researcher-state isolation, missing snapshot, unsupported diagnostics and mobile overflow. The existing ten Chromium market-verification checks also passed.

Focused tests: `python -m unittest discover -s final_project -p test_reviewer_diagnostics.py -v`. Browser test: `node final_project/test_reviewer_diagnostics_browser.mjs`; it uses `WORKBENCH_URL` (default port 8876) and `MARKET_AUDIT_JSON` for the accepted read-only fixture. Private acceptance evidence and screenshots are under `build/reviewer-diagnostics/`; they are not part of the frozen research bundle.

Screenshots: `browser/williams14-overview.png`, `browser/williams14-drawdown-exposure.png`, `browser/williams14-tables.png`, `browser/williams14-mobile.png`. The overview and tables were visually inspected after capture.
