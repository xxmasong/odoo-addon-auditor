from odoo.tests import TransactionCase


class ShiftSwapCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.alice = cls.env["hr.employee"].create({"name": "Alice Example"})
        cls.bruno = cls.env["hr.employee"].create({"name": "Bruno Example"})
