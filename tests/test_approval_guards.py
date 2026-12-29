import unittest

from app.controllers.api.approval import _required_cooperator_error
from app.controllers.api.project import _exclude_bf_general_sale_costs


class RequiredCooperatorTest(unittest.TestCase):
    def test_other_material_requires_lee_hak_yong_as_cooperator(self):
        self.assertIn(
            "이학용",
            _required_cooperator_error(
                15,
                [{"mber_sn": 63, "reg_type": 0}],
            ),
        )

    def test_other_material_accepts_required_cooperator(self):
        self.assertIsNone(
            _required_cooperator_error(
                15,
                [{"mber_sn": 21, "reg_type": 0}],
            )
        )

    def test_unrelated_approval_type_is_unchanged(self):
        self.assertIsNone(_required_cooperator_error(14, []))


class BuiltInContractCostFilterTest(unittest.TestCase):
    def test_general_sale_rows_are_not_rendered_as_bf_contract_rows(self):
        sale = {"ct_se_code": "1", "model_no": "판매품목"}
        contract = {"ct_se_code": "9", "model_no": "수주품목"}
        self.assertEqual(
            _exclude_bf_general_sale_costs([sale, contract]),
            [contract],
        )


if __name__ == "__main__":
    unittest.main()
