import datetime
import json
import unittest

from flask import Flask, g

from app.controllers.api.services.completed_service import (
    _completed_amount,
    apply_pending_completed_overlay,
    aggregate_pending_completed_approvals,
    get_pending_completed_overlays,
    merge_completed_installation_by_bcnc,
)


class CompletedPendingOverlayTest(unittest.TestCase):
    def test_amount_parser_accepts_formatted_values(self):
        self.assertEqual(_completed_amount("1,072,500"), 1072500)
        self.assertEqual(_completed_amount(2500), 2500)
        self.assertEqual(_completed_amount("not-a-number"), 0)

    def test_repeated_vendor_uses_max_and_shared_material_is_deduplicated(self):
        shared = {
            "cntrct_sn": "13166",
            "outsrc_fo_sn": "811",
            "now_logi_mid_tot": "25,127,291",
            "now_indirect": "2,463,780",
        }
        rows = [
            {
                "reg_dtm": "2026-08-10",
                "approval_data": json.dumps({
                    **shared,
                    "now_est_1": "1,000,000",
                    "now_est_2": "72,500",
                    "now_est_3": "100,000",
                }),
            },
            {
                "reg_dtm": datetime.datetime(2026, 8, 11, 9, 30),
                "approval_data": {
                    **shared,
                    "now_est_1": "500,000",
                    "now_est_2": "0",
                    "now_est_3": "0",
                },
            },
        ]

        self.assertEqual(
            aggregate_pending_completed_approvals(rows, "2026-07"),
            {
                13166: {
                    "installation_by_bcnc": {811: 1072500, 146: 100000},
                    "material_other": 27591071,
                }
            },
        )

    def test_explicit_target_month_wins_and_other_months_are_excluded(self):
        rows = [
            {
                "reg_dtm": "2026-10-06",
                "approval_data": {
                    "cntrct_sn": "100",
                    "target_month": "2026-07",
                    "now_est_1": "100",
                },
            },
            {
                "reg_dtm": "2026-10-06",
                "approval_data": {
                    "cntrct_sn": "101",
                    "now_est_1": "200",
                },
            },
        ]

        self.assertEqual(
            aggregate_pending_completed_approvals(rows, "2026-07"),
            {100: {"installation_by_bcnc": {}, "material_other": 0}},
        )

    def test_invalid_rows_do_not_break_report(self):
        rows = [
            {"reg_dtm": "2026-08-01", "approval_data": "not-json"},
            {"reg_dtm": "bad-date", "approval_data": {"cntrct_sn": "1"}},
            {"reg_dtm": "2026-08-01", "approval_data": {"cntrct_sn": ""}},
        ]
        self.assertEqual(aggregate_pending_completed_approvals(rows, "2026-07"), {})

    def test_partially_posted_vendor_and_different_pending_vendor_are_both_counted(self):
        self.assertEqual(
            merge_completed_installation_by_bcnc({811: 100}, {634: 200}),
            300,
        )

    def test_same_vendor_uses_max_between_ledger_and_pending(self):
        self.assertEqual(
            merge_completed_installation_by_bcnc({811: 250}, {811: 200, 146: 50}),
            300,
        )

    def test_overlay_preserves_material_max_and_absence_preserves_ledger(self):
        pending = {"material_other": 200, "installation_by_bcnc": {634: 300}}
        self.assertEqual(
            apply_pending_completed_overlay(250, 100, pending, {811: 100}),
            (250, 400),
        )
        self.assertEqual(apply_pending_completed_overlay(100, -50, None), (100, -50))

    def test_pending_query_excludes_rejected_and_requires_unapproved_main_member(self):
        class Cursor:
            def __init__(self):
                self.query = ""

            def execute(self, query):
                self.query = query

            def fetchall(self):
                return []

        app = Flask(__name__)
        with app.app_context():
            cursor = Cursor()
            g.curs = cursor
            self.assertEqual(get_pending_completed_overlays("2026-07"), {})
            normalized = " ".join(cursor.query.split())
            self.assertIn("pending.reg_type IN (0, 1)", normalized)
            self.assertIn("pending.approval_status_code = 0", normalized)
            self.assertIn("rejected.approval_status_code = -1", normalized)


if __name__ == "__main__":
    unittest.main()
