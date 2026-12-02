# Argo Research & Audit

**A run-based backtest research and review tool.** Researchers select an existing Argo run, explain its results and create a versioned research delivery. Reviewers independently check the received files, replay supported calculations and verify an optional blockchain commitment.

HKUST MSBD5017 · Group 27 · HE Qiyuan and ZHANG Xinyue.

Historical backtests are simulations, **not live fund performance**. File integrity, calculation agreement, historical provenance and blockchain registration are separate conclusions.

- Public research and browser verification website: https://argo-research-audit.bcxyz.workers.dev/
- Full local workbench: http://127.0.0.1:8765/
- Chinese engineering handover: [FINAL_HANDOVER.md](docs/FINAL_HANDOVER.md)

## What is implemented

- Import one existing Argo results directory; preserve Native Run ID, configuration, available source materials and import-time file fingerprints.
- Analyze portfolio NAV, benchmark, drawdown, annual returns, market states, exposure, costs, profit concentration and trade traces.
- Independently replay supported MA, EMA and Williams strategies. Unsupported configurations and missing inputs remain explicit.
- Freeze one selected Run and Analysis into a unique Research Delivery Package with a relative-path manifest, SHA-256 hashes and ZIP export.
- Review a received delivery independently of the sender's run/analysis stores. Received programs are never executed.
- Use the existing BacktestRegistry for explicit terminal-based anchoring and read-only chain verification. Download the corresponding Proof separately from the frozen ZIP.
- Researcher and Reviewer workspaces, grouped import history, delivery history and English/Chinese display switching. English is the default unless this browser has saved a Chinese preference.

The system is **run-based, not case-based**. MA60, EMA20 and Williams14 are evaluation cases. The old three-case batch workflow remains available but is not the normal user entry point.

## Windows prerequisites

Use 64-bit Windows and PowerShell, with Git available for repository and Git-sourced dependency operations. No Docker or paid server is required.

Tested local versions: Python 3.11.5 with Tk 8.6, Node.js 24.21.0, Bun 1.4.2 and Hardhat 3.22.0. This is a local test baseline, not a claim of completed cross-computer installation.

- **Python analysis / local file review:** Python 3.11 with Tcl/Tk and the packages in `requirements-workbench.txt`.
- **Read-only blockchain review:** also Node.js, installed project JavaScript dependencies and compiled local contract artifacts. Bun installs dependencies using `bun.lock`.
- **Argo execution:** requires the separate Argo engine/toolchain. Importing saved results and reviewing a delivery do not require it.
- **Publishing an anchor:** additionally requires the authorized publisher's signing configuration and test coins. Reviewers need neither a wallet nor a private key.

## Install and start

Download or clone the agreed project revision. Open PowerShell in its root folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-workbench.txt
.\.venv\Scripts\python.exe -c "import tkinter, yaml, numpy, pandas, pyarrow; print('Python dependencies ready')"
```

For blockchain verification, install and build the existing contract locally:

```powershell
bun install --frozen-lockfile
bun run build
```

This build generates artifacts; it **does not deploy a contract or send transactions**. The initial installation/build needs Internet access for dependencies and compiler downloads.

Start the workbench:

```powershell
.\.venv\Scripts\python.exe -u final_project/review_server.py
```

Open **http://127.0.0.1:8765/**. Keep the terminal open; press Ctrl+C to stop. No activation script or PowerShell execution-policy change is needed. Do not start a second service on an occupied port. After updating an already running installation, stop and restart the server, then refresh the browser with Ctrl+F5.

There is no `setup.ps1` or `start.ps1`; the commands above are the supported entry. `requirements.txt` and `requirements-demo.txt` are retained for historical workflows. Use **requirements-workbench.txt** for the current application; this avoids changing historical approved dependency files.

### Python used by chain verification

The Python backend passes its own `sys.executable` to the trusted chain verifier as `RUN_DELIVERY_PYTHON`. A terminal caller may set this explicitly to an absolute installed Python path. Without an override, the adapter looks for `.venv`, then the legacy `build/diagnostics-venv`, then PATH `python`.

This variable selects a locally trusted tool, never an executable from a received delivery. The web API does not accept an arbitrary executable path. Read-only verification strips signing secrets from the child environment and uses an empty signer list.

## Researcher workflow

1. Run a backtest in Argo separately, or obtain an authorized saved Argo result.
2. Open **Researcher Workspace → Experiment & Provenance**.
3. Select an imported run, or expand the import section. Choose the directory directly containing `stats.yaml`; associate available market data, strategy source and optional execution exhibits.
4. Review parameters and file states. Importing a historical run is not a new backtest execution. Repeated imports are grouped by Native Run ID.
5. Click **Analyze & Independently Replay**. Review the selected Analysis, its time, support limits and freshness in **Return Diagnostics**.
6. In **Audit & Delivery**, confirm the Run and Analysis and create a separate ZIP. Existing versions can be reused; creating another requires explicit confirmation.
7. For an important version, inspect anchoring preparation. Only an explicit command executed in the publisher's local terminal can request signing. After success, refresh the saved Proof.
8. Send the reviewer **the ZIP and its corresponding Proof**. Proof stays outside the frozen delivery. A new delivery never inherits another version's receipt.

An unregistered ZIP may still be delivered. File verification and supported replay remain available; registration is not established without appropriate evidence.

## Reviewer workflow: ZIP + Proof, no private key

Obtain the reviewer tool from an independently trusted source and confirm its network/contract/publisher policy. Do not execute scripts shipped in a received ZIP.

1. Obtain an authorized delivery ZIP and its corresponding Proof through the agreed channel.
2. Extract the ZIP into a separate folder. Keep Proof outside that folder.
3. Open **Reviewer Workspace**; no sender Run or Analysis selection is needed.
4. Select the folder directly containing `delivery-manifest.json`, then select Proof.
5. Leave the advanced manually trusted SHA-256 field empty when using the Proof workflow.
6. Click **Start Independent Review** and read the three outcomes separately:

| Check | What it establishes |
| --- | --- |
| File Integrity | Declared research files match their manifest hashes and internal identity bindings. |
| Blockchain Verification | The actual manifest digest and registration evidence match the independently trusted chain, contract and publisher policy. |
| Independent Replay | Received fills and portfolio NAV agree with a separate Python calculation under supported rules. |

A Proof matching locally is **not yet a live chain check**. A chain match does not certify calculations, historical source/build identity, real-world publisher identity or future returns.

Missing inputs, unsupported rules, stale evidence, unregistered versions and unavailable networks have distinct outcomes. Historical results are retained; selecting or translating a historical report does not requery the chain. A tool update can make old local records stale without changing their saved conclusions.

An empty installation starts without historical records. The built-in Record #13 shortcut is available only when that managed delivery and its receipt exist locally; a Git clone alone does not supply the ignored delivery ZIP. A reviewer can directly select independently received material instead.

## Evaluation results and evidence

The three saved BTC/ETH daily cases cover 1 January 2022–31 October 2026, with 1,765 portfolio days per case:

| Case | Matched fills | Daily NAV comparisons | Simulated return | Maximum daily NAV drawdown |
| --- | ---: | ---: | ---: | ---: |
| MA60 | 168 | 1,765 | +114.28% | −31.48% |
| EMA20 | 390 | 1,765 | +89.27% | −28.00% |
| Williams14 | 172 | 1,765 | +54.09% | −40.30% |

Total: **730 fills and 5,295 daily NAV comparisons**. These are validation counts, not investment-performance certification or out-of-sample evidence. See [research definitions](final_project/cases/three_cases.md).

Historical packages have Records 9–11. Record #12 anchors the earlier batch delivery manifest. Record #13 anchors the independent MA60 delivery `delivery-e4fefeb784984cd9962924a90386280f`:

```text
Manifest SHA-256: 2293f5f084dc7f930393d13994bbfa338ad28d54d57ffdb17627125e63994edb
Record: 13    Block: 168
```

The JSON network policy is in `scripts/chainlab-manifest.json`; network ID alone is insufficient, so the verifier also checks the genesis, contract, publisher and transaction evidence.

Evidence: [run import](docs/Step5A_单次Argo运行导入与操作指南_20261202.md), [analysis](docs/evidence/step5b1-20261202/), [delivery](docs/evidence/step5b2-20261202/), [receiver/Record 13](docs/evidence/step5b3-20261202/), [Proof-only and tampering experiments](docs/evidence/step5c2-20261203/), [bilingual/history UI](docs/evidence/step5c3-20261203/), [latest handover checks](docs/evidence/final-handover-20261203/README.md).

## Architecture and directories

```text
Argo saved run → run_import → run_analysis → run_delivery → ZIP
                                                        ↘ optional terminal anchor → external Proof
Received ZIP + Proof → run_receiver → files / replay / read-only chain → local audit record
Local HTML/JS ↔ review_server + workbench_api ↔ trusted Python/TypeScript modules
```

| Location | Role |
| --- | --- |
| `final_project/review_server.py` | Official loopback workbench entry, port 8765 |
| `final_project/workbench*` | UI, language dictionary and controlled backend adapter |
| `final_project/run_import.py` | Immutable snapshot of one existing run |
| `final_project/run_analysis.py` | Run-scoped diagnostics and independent replay adapter |
| `final_project/run_delivery.py` | Frozen single-run delivery, manifest verification and ZIP |
| `final_project/run_receiver.py` | Fresh receiver-side review using received data and trusted local tools |
| `final_project/independent_replay.py`, `build_cases.py`, `return_diagnostics.py`, `regime_analysis.py` | Reused calculation and diagnostic implementations |
| `scripts/`, `contracts/`, `test/` | Existing anchoring, trusted read-only verification and simulated tests |
| `proofs/`, `config/` | Historical receipts and trusted/configuration metadata |
| `vendor/argo-fixes/` | Argo patch handover; the full Go engine is a separate checkout |
| `web/argo-research-audit/` | Separate static public research and browser-verification site |
| `docs/`, `docs/evidence/` | Handover, scope, historical and current test evidence |
| `competitors/` | Qiyuan's independent competitor studies; not required to start the workbench |
| `build/` | Local generated runs, analyses, deliveries and audit records; not a distributable installation dependency |

The older batch implementation remains in `review_workflow.py`, `unified_audit.py`, `research_delivery.py` and related modules. It is not replaced by the run-based UI. Historical regeneration commands are not the normal quick start; use isolated copies for those experiments.

## Tests and maintenance

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s final_project -p 'test_*.py'
bun run build
bun run typecheck
bun run test
```

The contract test command uses a simulated network, not Chainlab transactions. Some historical integration/browser acceptance tests need authorized local fixtures absent from a clean clone. They are not installation scripts or new-computer certification. Browser evidence distinguishes live queries from saved historical fixtures.

Back up local `build/` records privately if needed. Do not overwrite a frozen package, manifest or Proof. Do not run historical package generators over registered materials during ordinary setup. Keep byte hashes strict; do not autoformat source exhibits to make a check pass.

## Limits, data permission and release status

- Replay currently supports the validated MA/EMA/Williams model, BTCUSDT/ETHUSDT, 10,000 shared initial cash, fixed fees/order budget and next-open precision-2 average-cost rules. Generic file verification is broader than replay support.
- Missing historical build/source evidence stays UNKNOWN or UNVERIFIED. An import-time fingerprint does not establish what binary ran historically.
- This is an external Argo results workflow, not a new Argo engine, native macOS integration, universal strategy platform or live trading service.
- Full cross-computer Windows installation is **not yet accepted**. Qiyuan must reproduce it separately; current evidence is local Windows testing.
- The public static site displays approved research and browser-local verification. It does not run the complete Python reviewer or expose the local development server.
- Chainlab is a test network. Availability, chain identity and preserved records must be checked at query time.
- Publication approval currently covers aggregate curves/diagnostics; complete trade ledgers, market data, source exhibits and internal delivery ZIPs require separate approval. Do not publish full `build/` or preview-site assets by default.
- Existing tracked data and historical Git objects require a team publication review. Ignoring files does not remove them from Git history. No repository-wide open-source license has yet been agreed; do not infer redistribution permission from source availability.

For the shared-repository merge and individual contributions, read [FINAL_HANDOVER.md](docs/FINAL_HANDOVER.md). Competitor research and upstream changes must be retained during integration. No push, merge or history rewrite is performed by these setup instructions.
