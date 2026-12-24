# Odoo addon auditor

**Live demo: [odoo-auditor.xenitsystems.com/demo](https://odoo-auditor.xenitsystems.com/demo)**. One click signs you into a demo session and audits a sample addon straight away.

![The auditor reporting a critical missing super() call in a sample fleet addon](docs/screenshot.png)

## The problem

An Odoo addon can override a core method such as `_prepare_invoice_line` or `write` and never call `super()`. Odoo builds each model from every installed addon, so that one override runs for every record of the model and cuts every other addon out of the chain. The manifest can still say `18.0` while the code uses `attrs=` views or fields that Odoo 18 removed. Nothing warns you at install time. You find out when invoicing or a form view breaks.

`odoo-audit` reads an addon's Python, XML, access CSV and manifest before you install it, and tells you what will break, where, and how to fix it.

## Features

- **Six rules**, each with an explanation, a fix, examples and its known limits: [rules catalogue](https://odoo-auditor.xenitsystems.com/rules.html) ([docs/RULES.md](docs/RULES.md)).
  `missing-super`, `removed-api`, `raw-sql`, `missing-access`, `dead-import`, `manifest`.
- **Complete findings**: severity, file and line, the offending line, what the rule means and how to fix it.
- **JSON and SARIF 2.1.0 export**, from the CLI and from the browser. SARIF uploads to GitHub code scanning.
- **Browser playground**: four sample addons, an "all samples" run, zip upload, an editor with line numbers, click a finding to jump to its line, severity filter, edits saved in the browser, light and dark themes. It works offline after one visit.
- **CI mode**: `--format sarif --output FILE --fail-on high`, exit codes for pipelines, and zip input.
- **Measured, not claimed**: precision and recall on hand-marked samples, pinned by a test. See [docs/FALSE-POSITIVES.md](docs/FALSE-POSITIVES.md).

| Measured on `samples/` (target 18.0) | Result |
| --- | --- |
| Planted defects reported | 13 of 16 |
| False positives | 2 of 15 findings |
| Precision | 87% |
| Look-alike traps left alone | 10 of 12 |

The same person wrote the rules and the samples, so treat these numbers as a regression check, not a rate for real-world addons.

## Use it in GitHub Actions

```yaml
# .github/workflows/odoo-audit.yml
name: Odoo addon audit
on: [push, pull_request]

jobs:
  audit:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      security-events: write   # needed to upload SARIF
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install git+https://github.com/xxmasong/odoo-addon-auditor
      - name: Audit addons
        run: odoo-audit addons/ --target 18.0 --format sarif --output odoo-audit.sarif --fail-on high
      - name: Show findings in the Security tab
        if: always()
        uses: github/codeql-action/upload-sarif@v3
        with:
          sarif_file: odoo-audit.sarif
          category: odoo-audit
```

Run the command from the repository root: SARIF paths are written relative to the current directory, which is what code scanning expects. Exit codes: `0` nothing at or above `--fail-on`, `1` a finding reached it, `2` the path was missing or held no addon.

## Architecture

```mermaid
flowchart LR
  subgraph Package["odoo_auditor (pure standard library)"]
    S[scanner.py<br/>find addons, walk files] --> R[rules/*<br/>AST and line checks]
    R --> F[Finding<br/>rule, severity, file, line, fix]
    F --> P[report.py<br/>JSON and SARIF]
    C[catalogue.py<br/>rule texts] --> P
    A[archive.py<br/>safe zip reading] --> S
  end
  CLI[cli.py<br/>odoo-audit] --> S
  P --> CLI
  B[demo/build.py] -- bundles package, samples, rules --> W
  subgraph Browser
    W[app.js] --> Py[Pyodide<br/>runs the same package]
    Py --> P
  end
  FD[site/server.mjs<br/>front door, one-click demo] --> W
```

The browser does not reimplement anything. `demo/build.py` bundles the package sources into a JS module, Pyodide writes them into its virtual filesystem, and the page calls `audit_path`, `to_json` and `to_sarif` exactly as the CLI does. A JSON or SARIF export from the page matches what CI produces.

## Key decisions and trade-offs

- **AST rules, not regular expressions, for Python.** Whether `super()` is reached, or whether a query is built with an f-string, needs the syntax tree. View XML is checked line by line because Odoo's arch fields mix XML and QWeb and a line check with a QWeb guard is simpler and good enough.
- **Pure standard library.** No dependencies means `pip install` works anywhere and the same code runs in Pyodide without compiled wheels. The cost is no type inference, which is why `analytic_account_id` is reported on any object (one of the two measured false positives).
- **A short hook list for `missing-super`.** Checking every method would catch `button_validate` (a measured miss) but flag many intentional overrides. The list keeps to hooks where skipping `super()` breaks other addons' records.
- **Severity is about blast radius.** Critical means the defect can break records the addon does not own, which is what decides "do not install yet".
- **Zip uploads never leave the browser.** The zip is read by the same `archive.py` the CLI uses, with path, size and file-count limits.

## What's next

- Path-sensitive `super()` checking, to catch a call in only one branch.
- Per-line suppression comments (`# odoo-audit: ignore[rule]`).
- Read access rules declared in XML as well as in the CSV.
- Method-call removals such as `get_object_reference()`.

## Running locally

Python 3.10 or later:

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e . pytest ruff
odoo-audit samples                      # all four samples, text report
odoo-audit samples/fleet_fuel_log -v    # with fixes
odoo-audit samples --format json -o report.json
odoo-audit my_addons.zip --target 17.0
```

The playground is static. Regenerate its data after changing the package, then serve the folder:

```sh
python demo/build.py
python -m http.server -d demo 8000      # http://localhost:8000
```

`site/` is the public front door (landing page, one-click demo sign-in, PWA files); see [site/README.md](site/README.md).

## Tests

```sh
ruff check .
python -m pytest -q             # 80 tests
python demo/build.py --check    # generated files are current
python scripts/measure.py       # precision and recall on samples/
```

CI runs all four on Python 3.10 and 3.12 and uploads the SARIF for the samples as an artifact. The feature specs are in [specs/](specs) and the write-up is in [docs/CASE-STUDY.md](docs/CASE-STUDY.md).

## Licence

MIT
