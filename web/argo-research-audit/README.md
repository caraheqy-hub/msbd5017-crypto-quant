## Research Review navigation

The public portal has one Research Review entry (`research-review.html`):
- **Live Verification** reuses the MA60 browser file/hash and read-only chain checks. Nothing runs until Run Verification is selected.
- **Review Case Study** displays the saved Williams14 checks, return diagnostics and redacted report download. Loading it performs only static requests.
- **Advanced: Verify Registered MA60 Files** retains manual manifest/file selection, collapsed by default. It targets the configured MA60 registration.

Complete user Review Package ZIPs are reviewed in the local Reviewer Workspace, as described in Help. The legacy `verification.html` and `reviewer-demo.html` URLs open the matching tab in the combined page. Tab switching performs no review or network verification.

Local preview: `http://127.0.0.1:8879/research-review.html` after building and serving `dist/public`. Build and publication safeguards remain unchanged.

# Argo Research & Audit — Group 26 public portal

Static English website with seven pages: Overview, Research, Delivery, Verification,
Reviewer Demo, Comparison and User Guide. The local workbench is a separate Python application.
No wallet, signing, transaction submission or Python replay runs on this website.

## Static Reviewer Demo (implemented locally; not deployed)

`reviewer-demo.html` loads the accepted Williams14 receiver observation (Record #1).
All four checks are explicitly **saved historical outcomes**. Loading or clearing
the example performs no upload, computation, RPC request or Binance fetch.
Return Diagnostics reuse the shared static chart, metric and table components.
The download is a redacted derivative, not the original Manifest, Proof or audit.

`build_reviewer_demo.py` pins the accepted source audit SHA-256 and exports a
positive field allowlist. Only checks, aggregate metrics, portfolio NAV/drawdown,
monthly mean exposure/fee contribution, annual/state/concentration summaries and
public observation identifiers are included. No OHLCV, per-trade data, strategy,
executable, local path or original package is published. The publication policy
records the user's approval for this aggregate historical replay only.

The regular site build exports the demo into `dist/public`; no backend is needed
to serve the built page. Building still requires the separately authorised local
accepted evidence, as the existing portal exporter does. The public asset allowlist
rejects unexpected files and research-material extensions.

Validation: four Python publication tests, 15 legacy verification tests, 13 current
verification tests and nine real Chromium checks passed. The Chromium trace showed
only same-origin static GETs; a real browser download matched the redacted JSON
byte for byte. Desktop/mobile screenshots are in `build/static-reviewer-demo/browser`.

```powershell
& .\build\diagnostics-venv\Scripts\python.exe -X utf8 web/argo-research-audit/build_site.py --mode public
python -m http.server 8878 --bind 127.0.0.1 --directory web/argo-research-audit/dist/public
# Open http://127.0.0.1:8878/reviewer-demo.html
```

Tests: `python -m unittest discover -s web/argo-research-audit -p test_reviewer_demo.py -v`
and `node web/argo-research-audit/test_reviewer_demo_browser.mjs` (preview on port 8878).

## Current accepted version

The configured verification target is the recovered Chainlab **Record #0** in
contract `0x790039662c43307e40c09e504a2801c2C219031c`. The original MA60 delivery
manifest and research ZIP are unchanged. Its new external Proof is copied exactly
from `proofs/run-deliveries/recovery-20261203/`; the old Record #13 Proof is retained.
Technical details are collapsed by default. Record numbers alone are not network
identities: chain/genesis, contract, publisher and transaction evidence are checked.

Research curves continue to be derived from the original frozen three-case inputs;
they are not reassigned to the recovered MA60 registration. Export-time source hash
checks remain strict. Historical receiver audit evidence is labelled separately
from a live browser RPC observation. The current saved MA60 audit was completed by
the user on 2026-12-03. Provenance remains unverified/unknown within the stated scope.

## Verification

Demo mode: choose Original Research File, Tampered File or Tampered File & Manifest,
then Run Verification. Web Crypto hashes actual bytes; original/unchanged manifests
trigger read-only HTTPS RPC. An altered manifest fails Proof commitment binding
before RPC and is explicitly labelled RPC NOT QUERIED. The single public replay
summary is only 1/14 declared files; the other 13 are MISSING_FILES. A self-consistent
file and manifest are not sufficient to establish the historical commitment.

Advanced: Verify Registered MA60 Files accepts authorised local materials for the preconfigured version.
Files are not uploaded or executed. Mode/input changes clear results and late
responses are discarded. Complete independent replay requires the local reviewer.

## Build and local preview

From the repository root:

```powershell
python -X utf8 web/argo-research-audit/build_site.py --mode all
python -m http.server 8782 --bind 127.0.0.1 --directory web/argo-research-audit/dist/public
```

The exporter requires separately authorised frozen deliveries, saved audit evidence,
installed ethers and the compiled contract artifact. A source clone does not include
those private inputs. A trusted builder can set ARGO_SITE_MATERIALS_ROOT to an
existing local materials root. It is never a browser-controlled input. Missing or
changed source files stop the build rather than producing invented evidence.

`dist/preview` may contain private trade arrays: do not publish it. Publish only the
filtered `dist/public` contents, with index.html at the deployment root. The ZIP is
`build/site-recovery-20261203/argo-research-audit-public.zip` (ignored, not in Git).
The currently deployed public site is:
https://argo-research-audit.bcxyz.workers.dev/

## Tests

```powershell
node web/argo-research-audit/test_verify.mjs
node web/argo-research-audit/test_step7_verify.mjs
# Public localhost preview must be running on 8782:
node web/argo-research-audit/test_step71_browser.mjs
```

The historical low-level test uses preview fixtures and its historical policy. The
single-run verifier tests use current files and explicitly mocked RPC cases; the
browser suite performs actual RPC checks and labels injected transport faults.
The older browser commands delegate to the current suite. Chrome must be installed;
evidence stays in ignored build directories. These tests additionally require the
controlled build materials, not just a fresh public clone.

## Public boundary and assets

Only approved aggregate curves/diagnostics, public manifest/Proof, aggregate replay
sample, labelled altered copies and reviewed screenshots are exported. Full research
ZIPs, market data, source, trade ledgers and full local audit JSON are withheld.
Comparison conclusions link existing Freqtrade/vectorbt evidence; untested workflows
are Not Tested and no unaligned return/speed ranking is claimed.

`assets/icons` contains local Lucide SVGs and its license. Overview uses
ChartCandlestick, ChartNoAxesCombined, FolderArchive, Blocks and ShieldCheck;
workflow icons are 32px with no CDN. Workbench screenshots are actual saved English
screens reviewed for controlled/private content. Ethers and its license are copied
from installed dependencies. Group 26 is presentation branding; immutable schemas
and historic records retain their original identifiers.
