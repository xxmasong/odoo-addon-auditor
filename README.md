
# Odoo addon auditor

An addon can change invoicing for every sales order line, even if it only handles combo products. The [broken pack fixture](tests/fixtures/broken_pack/models/sale_order.py) shows how. It overrides `_prepare_invoice_line` without calling `super()` and reads `analytic_account_id`, a field removed from that model in Odoo 18.

`odoo-audit` checks Python, XML and manifests before you install an addon. It also looks for imports accidentally swallowed by comments.

## Compare two addons

From the repository root, use Python 3.10 or later in a virtual environment.

```sh
python -m pip install -e .
odoo-audit tests/fixtures/clean_addon
odoo-audit tests/fixtures/broken_pack -v
```

The clean fixture should pass. The second command should exit with status 1. Read the source line printed with each finding. The `-v` flag adds a suggested fix.

To scan a collection, pass the parent directory. The default target is Odoo 18.0. For a 17.0 project that treats high-severity findings as failures, use this command.

```sh
odoo-audit addons/ --target 17.0 --fail-on high --json
```

A status of 0 means no finding reached the threshold. Status 2 means the path was missing or the scanner found no addons.

## Check conditional overrides by hand

The scanner looks for a call to `super()` anywhere in the method body. A call inside one branch can satisfy the rule while another branch skips the parent method. Test both paths before installing the addon.
