# Plan
- `samples/<addon>/` folders written from scratch, each with deliberate issues marked `expect:` and traps marked `trap:`.
- `odoo_auditor/archive.py`: `safe_extract(zip, dest)` with zip-slip, size and count guards. Used by the CLI (a `.zip` path) and the browser.
- `demo/build.py` bundles both the package and the samples into JS modules.
- Browser: Pyodide runs the real package; the workspace is a map of path to text, written to the virtual filesystem and passed to `audit_path`.
