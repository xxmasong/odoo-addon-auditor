# False positives and misses, measured on the samples

The four addons in [`samples/`](../samples) were written for this measurement. They are
fictional, but each pattern in them is one that real Odoo addons contain. Every line that
matters carries a comment marker:

| Marker | Meaning |
| --- | --- |
| `expect: <rule>` | A planted defect. The rule should report it on this line. |
| `trap: <rule>` | A look-alike that is correct. A finding here is a false positive. |
| `missed: <rule>` | A real defect that the rules are known not to catch. |

Any finding on an unmarked line also counts as a false positive.
[`scripts/measure.py`](../scripts/measure.py) runs the auditor on the samples and counts the
results, and `tests/test_report_and_archive.py` pins the numbers so a change to a rule that
moves them fails CI.

## Results (target Odoo 18.0)

<!-- results -->
| Measure | Count |
| --- | --- |
| Planted defects reported (true positives) | 13 |
| Findings that were wrong (false positives) | 2 |
| Look-alike traps correctly left alone | 10 |
| Known misses (defects the rules do not cover) | 3 |
| Unexpected misses | 0 |
| Precision | 87% |
| Recall on planted plus known defects | 81% |

False positives:

- `fleet_fuel_log/models/fuel_log.py:20` missing-super (medium, trap)
- `website_event_badge/controllers/main.py:16` removed-api (critical, trap)

Known misses:

- `hr_shift_swap/models/hr_employee.py:9` missing-super
- `stock_label_print/models/stock_picking.py:9` missing-super
- `stock_label_print/models/stock_picking.py:23` removed-api
<!-- /results -->

## What the false positives are

1. **`_compute_amount` on a new model** (`fleet_fuel_log/models/fuel_log.py`). The hook list
   contains `_compute_amount` because overriding it on `account.move` or `sale.order` without
   `super()` breaks totals. On a model the addon defines itself there is no parent to call,
   so the medium finding is noise. The rule cannot yet tell a compute method on the addon's
   own model from an override of a core one.
2. **`analytic_account_id` on `event.event`** (`website_event_badge/controllers/main.py`).
   The addon declares its own field with that name. The rule reports any attribute called
   `analytic_account_id`, because knowing the receiver's model needs type inference that a
   static AST pass does not have. This one is reported as critical, which is the worst kind of
   false positive. The remedy text tells the reader to confirm the model and silence it.

## What is missed

1. **A `super()` call in only one branch** (`hr_shift_swap/models/hr_employee.py`). The rule
   accepts a call anywhere in the method body. Path-sensitive checking would fix it.
2. **`button_validate` without `super()`** (`stock_label_print/models/stock_picking.py`). The
   method is not in the hook list. Adding every public action method would raise the
   false-positive rate, so the list stays limited to hooks that caused incidents.
3. **`get_object_reference()` called as a method** (`stock_label_print/models/stock_picking.py`).
   The removed-API rule matches keyword arguments and model-specific attributes, not method
   calls.

## One change made because of this measurement

The first run reported the `_compute_amount` false positive as **critical**, because any
class with `_inherit` was treated as an extension of a core model. `fleet.fuel.log` sets
`_name` and inherits only the `mail.thread` mixin, so it is a new model. The rule now treats
`_name` plus a different `_inherit` as a new model, and the finding dropped to medium. The
counts did not change.

## Limits of this measurement

- The same person wrote the rules and the samples, so the samples test the cases the author
  thought of. They are a regression check, not an estimate of the rate on real addons.
- 16 real defects and 12 traps is a small set. One finding moves precision by several points.
- Precision here counts findings; it does not weigh a critical false positive more than a
  medium one.
