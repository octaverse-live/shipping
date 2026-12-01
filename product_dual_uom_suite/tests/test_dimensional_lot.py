from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDimensionalLot(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kg = cls.env.ref("uom.product_uom_kgm")
        cls.m2 = cls.env.ref("uom.product_uom_square_meter")
        cls.unit = cls.env.ref("uom.product_uom_unit")
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.stock = cls.warehouse.lot_stock_id
        cls.supplier_loc = cls.env.ref("stock.stock_location_suppliers")
        cls.sheet = cls.env["product.product"].create({
            "name": "Steel sheet 2 mm", "type": "consu", "is_storable": True, "tracking": "lot",
            "uom_id": cls.kg.id, "dim_mode": "dimensional", "dim_secondary_uom_id": cls.m2.id,
            "dim_shape": "sheet", "dim_thickness": 2.0, "dim_density": 7850.0,
            "dim_factor": 2.0 / 31.4,
        })
        cls.cheese = cls.env["product.product"].create({
            "name": "Cheese wheel", "type": "consu", "is_storable": True, "tracking": "lot",
            "uom_id": cls.unit.id, "dim_mode": "catch_weight", "dim_secondary_uom_id": cls.kg.id,
            "dim_factor": 12.0, "dim_tolerance": 5.0, "dim_price_basis": "secondary",
        })

    def _receive(self, product, lines):
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.warehouse.in_type_id.id,
            "location_id": self.supplier_loc.id, "location_dest_id": self.stock.id,
            "move_ids": [(0, 0, {
                "product_id": product.id, "product_uom_qty": sum(l["quantity"] for l in lines),
                "uom_id": product.uom_id.id,
                "location_id": self.supplier_loc.id, "location_dest_id": self.stock.id})],
        })
        picking.action_confirm()
        move = picking.move_ids
        move.move_line_ids.unlink()
        self.env["stock.move.line"].create([dict(l, move_id=move.id, picking_id=picking.id,
                                                 product_id=product.id, uom_id=product.uom_id.id,
                                                 location_id=self.supplier_loc.id,
                                                 location_dest_id=self.stock.id) for l in lines])
        move.picked = True
        picking.button_validate()
        self.assertEqual(picking.state, "done")
        return picking

    def test_dimensional_receipt_creates_sized_lots(self):
        self._receive(self.sheet, [
            {"lot_name": "S-1", "quantity": 31.4, "dim_length": 2000, "dim_width": 1000},
            {"lot_name": "S-2", "quantity": 15.7, "dim_length": 1000, "dim_width": 1000},
        ])
        lot = self.env["stock.lot"].search([("name", "=", "S-1"), ("product_id", "=", self.sheet.id)])
        self.assertEqual(lot.dim_length, 2000)
        self.assertAlmostEqual(lot.dim_area, 2.0)
        self.assertAlmostEqual(lot.dim_secondary_qty, 2.0, places=3)
        self.assertAlmostEqual(self.sheet.product_tmpl_id.dim_secondary_on_hand, 3.0, places=3)

    def test_catch_weight_receipt_sets_lot_ratio(self):
        picking = self._receive(self.cheese, [
            {"lot_name": "C-1", "quantity": 2, "dim_secondary_qty": 25.0},
            {"lot_name": "C-2", "quantity": 1, "dim_secondary_qty": 10.0},
        ])
        lot1 = self.env["stock.lot"].search([("name", "=", "C-1")])
        lot2 = self.env["stock.lot"].search([("name", "=", "C-2")])
        self.assertAlmostEqual(lot1.dim_ratio, 12.5)
        self.assertAlmostEqual(lot2.dim_ratio, 10.0)
        # C-2 is 16.7 % light: outside the 5 % tolerance
        self.assertTrue(any("outside tolerance" in (m.body or "") for m in picking.message_ids))
        quant = self.env["stock.quant"].search([("lot_id", "=", lot1.id), ("location_id", "=", self.stock.id)])
        self.assertAlmostEqual(quant.dim_secondary_qty, 25.0)

    def test_find_pieces_and_reserve_chosen_lot(self):
        self._receive(self.sheet, [
            {"lot_name": "FULL", "quantity": 31.4, "dim_length": 2000, "dim_width": 1000},
            {"lot_name": "OFF", "quantity": 7.85, "dim_length": 1000, "dim_width": 500},
        ])
        off = self.env["stock.lot"].search([("name", "=", "OFF")])
        off.is_remnant = True
        found = self.sheet.product_tmpl_id._dim_find_pieces(450, 900)
        self.assertEqual(found[0], off)
        self.assertEqual(len(self.sheet.product_tmpl_id._dim_find_pieces(1500, 900)), 1)
        out = self.env["stock.move"].create({
            "product_id": self.sheet.id, "product_uom_qty": 5.0, "uom_id": self.kg.id,
            "location_id": self.stock.id,
            "location_dest_id": self.env.ref("stock.stock_location_customers").id,
            "dim_reserved_lot_id": off.id,
        })
        out._action_confirm()
        out._action_assign()
        self.assertEqual(out.move_line_ids.lot_id, off)
