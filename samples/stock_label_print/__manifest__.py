{  # expect: manifest, manifest, manifest
    "name": "Stock Label Print",
    "summary": "Print shelf and parcel labels when a transfer is validated",
    "version": "1.0.2",
    "category": "Inventory",
    "license": "MIT",
    "author": "Sample code for odoo-audit (fictional)",
    "depends": ["stock"],
    "data": [
        "security/ir.model.access.csv",
        "report/label_report.xml",
    ],
    "auto_install": True,
}
