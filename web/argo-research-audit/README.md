# Argo Research & Audit — Group 26 public portal

Static English website with six pages: Overview, Research, Delivery, Verification,
Comparison and User Guide. The local workbench is a separate Python application.
No wallet, signing, transaction submission or Python replay runs on this website.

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

Verify Your Files accepts authorised local materials for the preconfigured version.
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
