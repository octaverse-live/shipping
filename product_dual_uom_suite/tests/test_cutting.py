from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestCuttingOrder(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        kg = cls.env.ref("uom.product_uom_kgm")
        cls.stock = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1).lot_stock_id
        cls.sheet = cls.env["product.product"].create({
            "name": "Steel sheet", "type": "consu", "is_storable": True, "tracking": "lot",
            "uom_id": kg.id, "dim_mode": "dimensional",
            "dim_secondary_uom_id": cls.env.ref("uom.product_uom_square_meter").id,
            "dim_shape": "sheet", "dim_thickness": 2.0, "dim_density": 7850.0, "dim_factor": 0.0637,
            "dim_kerf": 3.0, "dim_min_remnant_length": 300.0, "dim_min_remnant_width": 200.0,
        })
        cls.bar = cls.env["product.product"].create({
            "name": "Steel tube", "type": "consu", "is_storable": True, "tracking": "lot",
            "uom_id": kg.id, "dim_mode": "dimensional",
            "dim_secondary_uom_id": cls.env.ref("uom.product_uom_meter").id,
            "dim_shape": "bar", "dim_linear_density": 2.5, "dim_factor": 0.4,
            "dim_kerf": 3.0, "dim_min_remnant_length": 300.0,
        })
        cls.full = cls._lot(cls.sheet, "SHEET-1", 31.4, 2000, 1000)
        cls.tube = cls._lot(cls.bar, "TUBE-1", 15.0, 6000, 0)

    @classmethod
    def _lot(cls, product, name, qty, length, width):
        lot = cls.env["stock.lot"].create({
            "name": name, "product_id": product.id, "dim_length": length, "dim_width": width})
        cls.env["stock.quant"]._update_available_quantity(product, cls.stock, qty, lot_id=lot)
        return lot

    def _order(self, product, cuts, lot=None):
        return self.env["stock.cutting.order"].create({
            "product_id": product.id, "location_id": self.stock.id,
            "source_lot_id": lot.id if lot else False,
            "cut_line_ids": [(0, 0, {"length": l, "width": w, "quantity": q}) for l, w, q in cuts],
        })

    def _qty(self, lot):
        return sum(self.env["stock.quant"].search([
            ("lot_id", "=", lot.id), ("location_id", "=", self.stock.id)]).mapped("quantity"))

    def test_sheet_cut_keeps_offcut_and_scraps_strip(self):
        order = self._order(self.sheet, [(800, 480, 2)], self.full)
        order.action_plan()
        kinds = sorted(order.output_ids.mapped("kind"))
        self.assertEqual(kinds, ["piece", "piece", "remnant", "scrap"])
        remnant = order.output_ids.filtered(lambda o: o.kind == "remnant")
        self.assertEqual((remnant.length, remnant.width), (1197.0, 1000.0))
        order.action_done()
        self.assertEqual(order.state, "done")
        self.assertAlmostEqual(self._qty(self.full), 0.0)
        new_remnant = remnant.lot_id
        self.assertTrue(new_remnant.is_remnant)
        self.assertEqual(new_remnant.remnant_parent_id, self.full)
        self.assertAlmostEqual(self._qty(new_remnant), 31.4 * 1197 * 1000 / 2e6, delta=0.01)
        pieces = order.output_ids.filtered(lambda o: o.kind == "piece").lot_id
        self.assertEqual(len(pieces), 2)
        self.assertAlmostEqual(sum(self._qty(p) for p in pieces), 31.4 * 2 * 0.8 * 0.48 / 2, delta=0.02)
        self.assertGreater(order.scrap_qty, 0.0)
        self.assertAlmostEqual(new_remnant.dim_area, 1.197)

    def test_bar_cut(self):
        order = self._order(self.bar, [(2500, 0, 2)], self.tube)
        order.action_plan()
        remnant = order.output_ids.filtered(lambda o: o.kind == "remnant")
        self.assertAlmostEqual(remnant.length, 994.0)
        order.action_done()
        self.assertAlmostEqual(self._qty(remnant.lot_id), 15.0 * 994 / 6000, delta=0.01)

    def test_suggest_prefers_offcut(self):
        off = self._lot(self.sheet, "OFF-1", 7.85, 1000, 500)
        off.is_remnant = True
        order = self._order(self.sheet, [(900, 450, 1)])
        order.action_suggest_source()
        self.assertEqual(order.source_lot_id, off)

    def test_too_big(self):
        order = self._order(self.sheet, [(2500, 1200, 1)], self.full)
        with self.assertRaises(UserError):
            order.action_plan()
