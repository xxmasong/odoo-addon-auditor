# 005 CI mode

## User story
- As a maintainer, I run the auditor in GitHub Actions and see findings in the Security tab.

## Acceptance criteria
- `odoo-audit PATH --format sarif --output audit.sarif --fail-on high` writes the file and sets the exit code.
- README has a copy-paste workflow using `github/codeql-action/upload-sarif`.
- This repo's CI runs lint, tests, the build check and the measurement.
