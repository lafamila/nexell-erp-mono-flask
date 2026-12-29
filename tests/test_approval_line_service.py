import os
import sys
import unittest
from unittest.mock import patch

from flask import Flask, g


REPOSITORY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_ROOT = os.path.join(REPOSITORY_ROOT, "src")
if SOURCE_ROOT not in sys.path:
    sys.path.insert(0, SOURCE_ROOT)

from app.controllers.api.services import approval_line_service as service

from approval_line_test_support import ScriptedCursor, active_member, expected


class ApprovalLineServiceTestCase(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.context = self.app.app_context()
        self.context.push()

    def tearDown(self):
        self.context.pop()

    def use_cursor(self, *expectations):
        cursor = ScriptedCursor(expectations)
        g.curs = cursor
        return cursor


class CanonicalStepValidationTests(ApprovalLineServiceTestCase):
    def test_preserves_interleaved_execution_order_and_separates_recipients(self):
        cursor = self.use_cursor(
            expected("FROM member", {"mber_sn": 10}, {"mber_sn": 20}, {"mber_sn": 30})
        )
        steps = [
            {"reg_type": 1, "mber_sn": 30, "sequence_order": 3},
            {"reg_type": 2, "mber_sn": 40, "recipient_order": 1},
            {"reg_type": 1, "mber_sn": 10, "sequence_order": 1},
            {"reg_type": 0, "mber_sn": 20, "sequence_order": 2},
        ]
        # Recipient 40 must also be active.
        cursor.expectations[0].rows.append({"mber_sn": 40})

        result = service._canonical_steps(steps, chairman_delegate_at=True)

        self.assertEqual([1, 0, 1, 2], [step["reg_type"] for step in result])
        self.assertEqual([10, 20, 30, 40], [step["target_mber_sn"] for step in result])
        cursor.assert_exhausted()

    def test_delegate_on_rejects_chairman_in_any_actual_role(self):
        self.use_cursor()
        with self.assertRaisesRegex(service.ApprovalLineValidationError, "전결 ON"):
            service._canonical_steps(
                [
                    {"reg_type": 1, "mber_sn": 10, "sequence_order": 1},
                    {"reg_type": 2, "mber_sn": 4, "recipient_order": 1},
                ],
                chairman_delegate_at=True,
            )

    def test_delegate_off_requires_chairman_as_final_approver(self):
        self.use_cursor()
        with self.assertRaisesRegex(service.ApprovalLineValidationError, "마지막 결재자"):
            service._canonical_steps(
                [
                    {"reg_type": 1, "mber_sn": 4, "sequence_order": 1},
                    {"reg_type": 0, "mber_sn": 20, "sequence_order": 2},
                ],
                chairman_delegate_at=False,
            )

    def test_delegate_off_accepts_one_chairman_as_final_approver(self):
        cursor = self.use_cursor(
            expected("FROM member", {"mber_sn": 10}, {"mber_sn": 4})
        )
        result = service._canonical_steps(
            [
                {"reg_type": 1, "mber_sn": 10, "sequence_order": 1},
                {"reg_type": 1, "mber_sn": 4, "sequence_order": 2},
            ],
            chairman_delegate_at=False,
        )
        self.assertEqual([10, 4], [step["target_mber_sn"] for step in result])
        cursor.assert_exhausted()


class ResolverFallbackTests(ApprovalLineServiceTestCase):
    def test_exact_department_default_precedes_common_condition(self):
        cursor = self.use_cursor(
            expected("FROM approval_line_rule_key",),
            expected("FROM approval_line_rule_key", {"current_rule_sn": 22}),
        )
        resolved_rule = {
            "rule_sn": 22,
            "key_sn": 2,
            "version_no": 1,
            "chairman_delegate_at": True,
            "inherit_at": False,
            "resolved_steps": [],
        }
        with patch.object(service, "schema_available", return_value=True), patch.object(
            service, "_load_rule", return_value=resolved_rule
        ):
            result = service.resolve_rule(
                75,
                "TS1",
                "EXPENSE_GTE_100000",
                include_system_recipients=False,
            )

        self.assertTrue(result["configured"])
        self.assertEqual("exact", result["source"])
        self.assertEqual("DEFAULT", result["matched_key"]["condition_code"])
        self.assertEqual(22, result["rule_sn"])
        cursor.assert_exhausted()

    def test_inherit_tombstone_falls_through_to_common_condition(self):
        cursor = self.use_cursor(
            expected("FROM approval_line_rule_key", {"current_rule_sn": 11}),
            expected("FROM approval_line_rule_key",),
            expected("FROM approval_line_rule_key", {"current_rule_sn": 33}),
        )
        rules = {
            11: {
                "rule_sn": 11,
                "key_sn": 1,
                "version_no": 2,
                "chairman_delegate_at": True,
                "inherit_at": True,
                "resolved_steps": [],
            },
            33: {
                "rule_sn": 33,
                "key_sn": 3,
                "version_no": 4,
                "chairman_delegate_at": True,
                "inherit_at": False,
                "resolved_steps": [],
            },
        }
        with patch.object(service, "schema_available", return_value=True), patch.object(
            service, "_load_rule", side_effect=lambda rule_sn, dept_code=None: rules[rule_sn]
        ):
            result = service.resolve_rule(
                75,
                "TS1",
                "EXPENSE_GTE_100000",
                include_system_recipients=False,
            )

        self.assertEqual("common", result["source"])
        self.assertEqual("*", result["matched_key"]["dept_code"])
        self.assertEqual(33, result["rule_sn"])
        cursor.assert_exhausted()

    def test_schema_unavailable_returns_legacy_fallback(self):
        cursor = self.use_cursor(
            expected("FROM information_schema.tables", {"table_count": 0})
        )

        result = service.resolve_rule(
            1, "TS1", include_system_recipients=False
        )

        self.assertFalse(result["schema_available"])
        self.assertFalse(result["configured"])
        self.assertEqual("legacy", result["source"])
        self.assertIsNone(result["chairman_delegate_at"])
        cursor.assert_exhausted()

    def test_missing_configured_rule_returns_legacy_fallback(self):
        cursor = self.use_cursor(
            expected("FROM approval_line_rule_key",),
            expected("FROM approval_line_rule_key",),
            expected("FROM approval_line_rule_key",),
            expected("FROM approval_line_rule_key",),
        )
        legacy = {
            "schema_available": True,
            "configured": False,
            "source": "legacy",
            "rule_sn": None,
            "chairman_delegate_at": True,
            "steps": [{"target_type": "TEAM_LEADER", "reg_type": 1}],
            "system_recipients": [],
            "legacy_preview": True,
        }
        with patch.object(service, "schema_available", return_value=True), patch.object(
            service, "_legacy_preview", return_value=legacy
        ):
            result = service.resolve_rule(
                75,
                "TS1",
                "EXPENSE_GTE_100000",
                include_system_recipients=False,
            )

        self.assertTrue(result["schema_available"])
        self.assertFalse(result["configured"])
        self.assertEqual("legacy", result["source"])
        self.assertTrue(result["legacy_preview"])
        cursor.assert_exhausted()


class ApprovalLineMergeTests(ApprovalLineServiceTestCase):
    def _resolved(self, delegate, steps, system_recipients=()):
        return {
            "schema_available": True,
            "configured": True,
            "source": "exact",
            "rule_sn": 91,
            "chairman_delegate_at": delegate,
            "steps": steps,
            "system_recipients": list(system_recipients),
        }

    def test_delegate_on_merges_optional_members_without_weakening_required_line(self):
        resolved = self._resolved(
            True,
            [
                {"mber_sn": 10, "reg_type": 1},
                {"mber_sn": 11, "reg_type": 0},
                {"mber_sn": 12, "reg_type": 2},
            ],
            [{"mber_sn": 63, "reg_type": 2}],
        )
        with patch.object(service, "resolve_rule", return_value=resolved), patch.object(
            service,
            "_member_rows",
            return_value={20: active_member(20), 30: active_member(30)},
        ):
            result = service.build_approval_line(
                1,
                "TS1",
                5,
                requested_approval_list=[
                    {"mber_sn": 999, "reg_type": 1},
                    {"mber_sn": 20, "reg_type": 0},
                    {"mber_sn": 30, "reg_type": 2},
                    {"mber_sn": 63, "reg_type": 0},
                ],
            )

        self.assertEqual(
            [(5, 1), (10, 1), (11, 0), (20, 0), (12, 2), (30, 2), (63, 2)],
            [(item["mber_sn"], item["reg_type"]) for item in result["approval_list"]],
        )
        self.assertNotIn(999, [item["mber_sn"] for item in result["approval_list"]])

    def test_delegate_off_inserts_optional_cooperator_before_final_chairman(self):
        resolved = self._resolved(
            False,
            [
                {"mber_sn": 10, "reg_type": 1},
                {"mber_sn": 4, "reg_type": 1},
            ],
        )
        with patch.object(service, "resolve_rule", return_value=resolved), patch.object(
            service, "_member_rows", return_value={20: active_member(20)}
        ):
            result = service.build_approval_line(
                1,
                "TS1",
                5,
                requested_approval_list=[{"mber_sn": 20, "reg_type": 0}],
            )

        self.assertEqual(
            [(5, 1), (10, 1), (20, 0), (4, 1)],
            [(item["mber_sn"], item["reg_type"]) for item in result["approval_list"]],
        )

    def test_optional_chairman_is_rejected(self):
        resolved = self._resolved(True, [{"mber_sn": 10, "reg_type": 1}])
        with patch.object(service, "resolve_rule", return_value=resolved):
            with self.assertRaisesRegex(
                service.ApprovalLineValidationError, "회장은 규칙의 마지막"
            ):
                service.build_approval_line(
                    1,
                    "TS1",
                    5,
                    requested_approval_list=[{"mber_sn": 4, "reg_type": 0}],
                )

    def test_unconfigured_rule_preserves_legacy_result_without_merging(self):
        legacy = {
            "schema_available": True,
            "configured": False,
            "source": "legacy",
            "rule_sn": None,
            "chairman_delegate_at": None,
            "steps": [],
            "system_recipients": [],
        }
        with patch.object(service, "resolve_rule", return_value=legacy):
            result = service.build_approval_line(
                1,
                "TS1",
                66,
                requested_approval_list=[{"mber_sn": 4, "reg_type": 1}],
            )

        self.assertIs(result, legacy)
        self.assertNotIn("approval_list", result)


if __name__ == "__main__":
    unittest.main()
