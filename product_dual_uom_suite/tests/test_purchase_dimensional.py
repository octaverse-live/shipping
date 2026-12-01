from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPurchaseDimensional(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kg = cls.env.ref("uom.product_uom_kgm")
        cls.m2 = cls.env.ref("uom.product_uom_square_meter")
        cls.vendor = cls.env["res.partner"].create({"name": "Steel Mill"})
        cls.sheet = cls.env["product.product"].create({
            "name": "Steel sheet", "type": "consu", "is_storable": True, "tracking": "lot",
            "uom_id": cls.kg.id, "dim_mode": "dimensional", "dim_secondary_uom_id": cls.m2.id,
            "dim_shape": "sheet", "dim_thickness": 2.0, "dim_density": 7850.0, "dim_factor": 2.0 / 31.4,
        })

    def test_buy_in_kg_receive_sized_lots(self):
        po = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "order_line": [(0, 0, {"product_id": self.sheet.id, "product_qty": 62.8, "price_unit": 1.2})],
        })
        line = po.order_line
        self.assertAlmostEqual(line.dim_secondary_qty, 4.0, places=3)
        po.button_confirm()
        picking = po.picking_ids
        move = picking.move_ids
        move.move_line_ids.unlink()
        self.env["stock.move.line"].create([{
            "move_id": move.id, "picking_id": picking.id, "product_id": self.sheet.id,
            "uom_id": self.kg.id, "location_id": move.location_id.id,
            "location_dest_id": move.location_dest_id.id, "lot_name": name,
            "quantity": 31.4, "dim_length": 2000, "dim_width": 1000,
        } for name in ("MILL-1", "MILL-2")])
        move.picked = True
        picking.button_validate()
        self.assertAlmostEqual(line.qty_received, 62.8)
        self.assertAlmostEqual(line.dim_secondary_received, 4.0, places=3)
        lots = self.env["stock.lot"].search([("product_id", "=", self.sheet.id)])
        self.assertEqual(set(lots.mapped("dim_length")), {2000.0})

    def test_order_by_area(self):
        po = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "order_line": [(0, 0, {"product_id": self.sheet.id, "dim_secondary_qty": 10.0, "price_unit": 1.2})],
        })
        self.assertAlmostEqual(po.order_line.product_qty, 157.0, delta=0.01)
