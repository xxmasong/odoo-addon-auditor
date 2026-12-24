# 001 Sample addons and zip upload

## User stories
- As a hiring manager, I open /demo and see a finished audit of a realistic addon without typing anything.
- As an Odoo developer, I switch between several sample addons, or audit all of them at once.
- As an Odoo developer, I upload a zip of my own addon(s) and get the same report.
- As a returning user, my edits are still there when I come back, and I can reset a sample.

## Acceptance criteria
- Four fictional sample addons live in `samples/` as real folders; the demo bundles them.
- The first audit runs by itself once Python has loaded; changing the sample re-runs it.
- A zip with one addon, or a folder of addons, is unpacked safely (no paths outside the target, size and file-count limits) and audited.
- A bad zip shows a clear error; an empty zip says no addon was found.
- Edits persist in localStorage per sample; "Reset" restores the original.
