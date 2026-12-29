import datetime
import unittest

from app.helpers.monthly_edit_helper import (
    get_monthly_edit_target_date,
    get_monthly_edit_window,
    is_monthly_edit_window,
)


class MonthlyEditWindowTest(unittest.TestCase):
    def test_month_starting_on_weekend_uses_monday_and_seven_calendar_days(self):
        start, end = get_monthly_edit_window(datetime.date(2026, 11, 1))
        self.assertEqual(start, datetime.date(2026, 11, 2))
        self.assertEqual(end, datetime.date(2026, 11, 8))
        self.assertFalse(is_monthly_edit_window(datetime.date(2026, 11, 1)))
        self.assertTrue(is_monthly_edit_window(datetime.date(2026, 11, 2)))
        self.assertTrue(is_monthly_edit_window(datetime.date(2026, 11, 8)))
        self.assertFalse(is_monthly_edit_window(datetime.date(2026, 11, 9)))

    def test_weekday_month_start_is_included_for_seven_days(self):
        start, end = get_monthly_edit_window(datetime.date(2026, 10, 1))
        self.assertEqual(start, datetime.date(2026, 10, 1))
        self.assertEqual(end, datetime.date(2026, 10, 7))
        self.assertTrue(is_monthly_edit_window(datetime.date(2026, 10, 7)))
        self.assertFalse(is_monthly_edit_window(datetime.date(2026, 10, 8)))

    def test_edit_target_remains_previous_month(self):
        self.assertEqual(
            get_monthly_edit_target_date(datetime.date(2026, 11, 8)),
            datetime.date(2026, 10, 31),
        )


if __name__ == "__main__":
    unittest.main()
