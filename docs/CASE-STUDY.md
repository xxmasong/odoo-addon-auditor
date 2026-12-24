# Case study: an auditor for Odoo addons

## The problem

Odoo is assembled at runtime. Every installed addon contributes to the same model classes, and each override is expected to call `super()` so the next addon in the chain still runs. When a third-party addon overrides a core method such as `_prepare_invoice_line` or `write` without delegating, it does not only change its own feature. It replaces the method for every record in the database and silently disables every other addon's version of it.

The manifest does not help. A version string of `18.0.1.0.0` is a claim made by the author. Code written for Odoo 16 can be relabelled and installed, and it fails only when a view with `attrs=` loads or a removed field is read. Existing linters are general Python tools. They don't know which methods are dangerous to override, which view attributes Odoo 17 removed, or that a model with no access rule is invisible to normal users.

## What I built

`odoo-audit` is a static auditor with six rules: overrides of core hooks without `super()`, APIs removed between Odoo 15 and 18, SQL built by string formatting, new models without access rules, imports swallowed by comments, and manifest problems. Every finding carries a severity, the file and line, the offending source line, an explanation and a fix.

It runs three ways from one codebase:

- **CLI** for local use, with text, JSON and SARIF output, zip input and exit codes for pipelines.
- **GitHub Actions**, where the SARIF file goes to code scanning so findings appear in the Security tab and as annotations on pull requests.
- **A browser playground** that runs the real Python package under Pyodide. It audits sample addons in one click, accepts zip uploads, and exports the same JSON and SARIF the CLI writes.

## Key decisions

**One implementation, two runtimes.** I did not port the rules to JavaScript. The package uses only the standard library, so `demo/build.py` bundles its sources into a JS module and Pyodide runs them unchanged. The page and CI can't drift apart, and a test failure in the rules is a failure in both. The cost is a large runtime download on first visit, which the service worker caches so later visits, including offline ones, start quickly.

**AST where it matters.** Finding `def write` is easy with grep. Deciding whether `super()` is called, whether a class extends an existing model or defines a new one, and whether a query is an f-string needs the syntax tree. View XML is checked line by line with a guard for QWeb templates, because arch fields mix both languages.

**Severity means blast radius.** Critical is reserved for defects that can break records the addon does not own. That gives the playground a single verdict, "do not install yet", that a reviewer can act on without reading every finding.

**One source for rule texts.** `catalogue.py` holds each rule's explanation, fix, examples and known limits. The report, the JSON export, the SARIF help panel, the rules page and `docs/RULES.md` are all generated from it, and CI fails if a generated file is stale.

## Measuring instead of claiming

A linter people switch off is worse than none, so I wanted a false-positive number rather than an adjective. I wrote four fictional sample addons and marked every relevant line: `expect:` for a planted defect, `trap:` for a correct look-alike, `missed:` for a real defect I knew the rules wouldn't catch. A script scores the auditor against the markers, and a test pins the result.

On the samples, the auditor reports 13 of 16 real defects with 2 false positives among 15 findings, so precision is 87%, and it leaves 10 of 12 traps alone. Both false positives are documented. One is a compute method on the addon's own model. The other is a field name the addon defines itself, which the rule can't tell apart from the removed core field without type inference. The measurement also changed the code: the first run rated one false positive critical because a mixin `_inherit` was mistaken for an extension of a core model. Fixing that dropped it to medium.

The measurement has a clear limit, and the docs state it. I wrote both the rules and the samples, so this is a regression check, not an estimate for real-world addons.

## Safety

Uploaded zips are read by the same `archive.py` the CLI uses. It refuses absolute paths and `..` entries, keeps only `.py`, `.xml` and `.csv` files, and caps file size, total size and file count. In the browser nothing is uploaded to a server: the zip is unpacked inside Pyodide's memory filesystem.

## What I'd do next

Path-sensitive `super()` checking would close the most important miss, a call made in only one branch. Per-line suppression comments would let teams accept a known false positive without turning a rule off. Reading access rules declared in XML would remove a source of noise in larger addons.
