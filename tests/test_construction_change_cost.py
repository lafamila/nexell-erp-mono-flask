import unittest
from unittest.mock import Mock, patch

from flask import Flask, g, session

from app.controllers.api.services import sales_service


class ConstructionChangeCostTests(unittest.TestCase):
    def test_material_portion_is_deducted_for_existing_and_new_vendors(self):
        for existing in (True, False):
            with self.subTest(existing=existing):
                self.assertEqual(
                    self._recorded_costs(existing, "64,350,000"),
                    [214500000, -64350000],
                )

    def test_does_not_add_an_offset_for_zero_material_cost(self):
        self.assertEqual(self._recorded_costs(False, ""), [214500000])

    def _recorded_costs(self, existing, material_cost):
        params = {"cntrct_sn": 13572}
        details = {
            "name": "1430",
            "date": "",
            "owner": "",
            "owner_telno": "",
            "dam": "",
            "dam_telno": "",
            "human": "",
            "direct": "",
            "daily": "",
            "sum": "",
            "human_change": "107,250,000",
            "direct_change": "",
            "daily_change": "42,900,000",
            "sum_change": material_cost,
            "item_type[]": ["1"],
            "item_name[]": ["EHP"],
            "item_dlnt[]": ["1"],
            "item_damt[]": ["214,500,000"],
            "item_total[]": ["214,500,000"],
        }
        params.update({f"company1_{key}": value for key, value in details.items()})
        cursor = Mock(lastrowid=1182)
        cursor.fetchone.return_value = {"m_extra_sn": 2}
        cursor.fetchall.return_value = [{"outsrc_sn": 1182}] if existing else []
        app = Flask(__name__)
        app.secret_key = "test"
        with app.test_request_context():
            session["member"] = {"member_id": "test"}
            g.curs = cursor
            with patch.object(
                sales_service, "get_project_by_cntrct_nm", return_value={"prjct_sn": 11213}
            ):
                sales_service.update_equipment_establish(params)

        rows = [
            args[1]
            for args, _ in cursor.execute.call_args_list
            if "INSERT INTO cost" in args[0]
        ]
        self.assertTrue(
            all(row["extra_sn"] == 2 and row["name"] == "1430" for row in rows)
        )
        return [row.get("offset", row.get("puchas_amount")) for row in rows]
