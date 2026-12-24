# Plan
- `odoo_auditor/catalogue.py` holds one entry per rule (title, explanation, fix, examples, known limits); findings link to it by id.
- `odoo_auditor/report.py` builds the JSON document and the SARIF log; both the CLI and the browser call it, so the exports are identical.
- Severity to SARIF level: critical/high = error, medium = warning, info = note; `security-severity` set for GitHub.
