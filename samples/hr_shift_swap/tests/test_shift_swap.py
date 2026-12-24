from .common import ShiftSwapCase


class TestShiftSwap(ShiftSwapCase):
    def test_approve(self):
        swap = self.env["hr.shift.swap"].create(
            {
                "employee_id": self.alice.id,
                "target_employee_id": self.bruno.id,
                "shift_date": "2026-01-05",
            }
        )
        swap.action_approve()
        self.assertEqual(swap.state, "approved")
