# Argo Research & Audit

Buildless static website for the existing Group 27 research delivery. No wallet,
transaction submission, backtest execution or Python replay runs in the browser.

## Build and preview

Run from the project root, using Python 3 and the project's installed Node dependencies:

```powershell
python -X utf8 web/argo-research-audit/build_site.py
python -m http.server 8780 --bind 127.0.0.1 --directory web/argo-research-audit/dist/preview
```

Open <http://127.0.0.1:8780>. This **local preview** contains trade details whose
publication remains pending. Do not publish this directory.

For the publication-filtered build, serve `dist/public` instead:

```powershell
python -m http.server 8781 --bind 127.0.0.1 --directory web/argo-research-audit/dist/public
```

The exporter requires the existing frozen delivery, diagnostic files, saved audit,
registration plan/proof, contract artifact and installed ethers distribution. It
checks their relationships and fails rather than inventing missing data. It does
not require a private key or run a new strategy. See constants in `build_site.py`
for the explicitly selected final delivery/audit versions.

## Layout and trust

- `index.html`: shared template, exported to five main pages and `help.html`.
- `app.js`, `styles.css`: navigation, presentation, SVG charts and interactions.
- `verify.js`: raw-byte Web Crypto SHA-256 and fixed-network, read-only RPC checks.
- `build_site.py`: exports existing research, sanitised summaries and exact proof/
  manifest copies. Drawdown is the presentation transform NAV/running maximum−1.
- `publication-policy.json`: approved aggregate diagnostics; trade details withheld
  from public assets; source/data/ledgers/full research ZIP not public.

The site trusts its own fixed published configuration and pinned manifest digest,
never a contract/network supplied by an uploaded document. ethers is vendored
locally with its MIT licence for ABI decoding; there is no CDN or wallet connection.
Selected files are read locally, not uploaded or executed. Use localhost or HTTPS
for Web Crypto. Per-file, aggregate and manifest limits are defined in `verify.js`.

`dist/public` and `build/step3b-20261202/argo-research-audit-public.zip` contain only
the allowlisted website assets. This website ZIP is **not** the registered research
delivery ZIP. Neither generated directory is source control input. An actual
publication still requires review and user authorisation; no hosting is configured.

## Checks

```powershell
node web/argo-research-audit/test_verify.mjs
# With both local HTTP servers above running; Chrome installed at the test's path:
node web/argo-research-audit/test_browser.mjs
node web/argo-research-audit/test_public_browser.mjs
```

The unit tests identify mock RPC results explicitly. The browser suite also makes
a real read-only Chainlab check, saves CORS evidence and captures desktop/mobile
screenshots under `docs/evidence/step3b-20261202`. Network availability can change.

Manual checks: visit all five pages; switch research cases; select the original
manifest and then the marked tampered sample; verify the count sample (other
declared files remain missing); select a complete delivery folder locally; run the
read-only chain check after the original manifest matches. Historical Python audit
results are labelled separately and are never a fresh browser replay.

Future static hosting must serve **only `dist/public`**, with HTTPS, correct JS/JSON
MIME types and the existing CSP. Re-test RPC CORS from the real origin. Do not expose
the repository, `dist/preview` or the Python review development server.
