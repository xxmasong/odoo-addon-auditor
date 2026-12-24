# 002 Complete report and exports

## User stories
- As a reviewer, every finding tells me severity, file and line, what the rule means and how to fix it.
- As a team lead, I export the report as JSON or SARIF and upload SARIF to GitHub code scanning.

## Acceptance criteria
- Each finding shows severity, rule id and title, `file:line`, the offending line, the explanation and a fix.
- Clicking a location opens that file at that line in the editor.
- Findings can be filtered by severity.
- JSON export matches `odoo-audit --format json`; SARIF export is SARIF 2.1.0 with rules, help text, levels and locations relative to the scan root.
