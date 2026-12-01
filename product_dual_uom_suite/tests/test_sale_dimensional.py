from odoo.tests import Form, TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSaleDimensional(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kg = cls.env.ref("uom.product_uom_kgm")
        cls.m2 = cls.env.ref("uom.product_uom_square_meter")
        cls.unit = cls.env.ref("uom.product_uom_unit")
        cls.stock = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1).lot_stock_id
        cls.customer = cls.env["res.partner"].create({"name": "Deli Customer"})
        cls.cheese = cls.env["product.product"].create({
            "name": "Cheese wheel", "type": "consu", "is_storable": True, "tracking": "lot",
            "uom_id": cls.unit.id, "dim_mode": "catch_weight", "dim_secondary_uom_id": cls.kg.id,
            "dim_factor": 12.0, "dim_price_basis": "secondary", "dim_invoice_basis": "actual",
            "invoice_policy": "delivery",
        })
        lot = cls.env["stock.lot"].create({"name": "WHEEL-1", "product_id": cls.cheese.id, "dim_ratio": 12.5})
        cls.env["stock.quant"]._update_available_quantity(cls.cheese, cls.stock, 2, lot_id=lot)
        cls.sheet = cls.env["product.product"].create({
            "name": "Steel sheet", "type": "consu", "is_storable": True, "tracking": "lot",
            "uom_id": cls.kg.id, "dim_mode": "dimensional", "dim_secondary_uom_id": cls.m2.id,
            "dim_shape": "sheet", "dim_thickness": 2.0, "dim_density": 7850.0,
            "dim_factor": 2.0 / 31.4, "dim_price_basis": "secondary",
        })
        cls.offcut = cls.env["stock.lot"].create({
            "name": "OFFCUT-1", "product_id": cls.sheet.id, "dim_length": 1000, "dim_width": 500,
            "is_remnant": True})
        cls.env["stock.quant"]._update_available_quantity(cls.sheet, cls.stock, 7.85, lot_id=cls.offcut)

    def test_catch_weight_invoices_measured_weight(self):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [(0, 0, {"product_id": self.cheese.id, "product_uom_qty": 2,
                                   "dim_secondary_price": 10.0})],
        })
        line = order.order_line
        self.assertAlmostEqual(line.dim_secondary_qty, 24.0)
        self.assertAlmostEqual(line.price_unit, 120.0)
        order.action_confirm()
        picking = order.picking_ids
        picking.move_ids.quantity = 2
        picking.move_ids.picked = True
        picking.button_validate()
        self.assertAlmostEqual(line.dim_secondary_delivered, 25.0)
        invoice = order._create_invoices()
        inv_line = invoice.invoice_line_ids.filtered(lambda l: l.product_id == self.cheese)
        self.assertAlmostEqual(inv_line.quantity, 2.0)
        self.assertAlmostEqual(inv_line.price_unit, 125.0)
        self.assertIn("Measured: 25", inv_line.name)

    def test_sell_by_area_with_cut_size(self):
        with Form(self.env["sale.order"]) as form:
            form.partner_id = self.customer
            with form.order_line.new() as line:
                line.product_id = self.sheet
                line.dim_cut_length = 800
                line.dim_cut_width = 480
                line.dim_cut_pieces = 2
                line.dim_secondary_price = 25.0
        order = form.record
        line = order.order_line
        self.assertAlmostEqual(line.dim_secondary_qty, 0.768, places=3)
        self.assertAlmostEqual(line.product_uom_qty, 12.06, delta=0.02)
        self.assertAlmostEqual(line.price_subtotal, 0.768 * 25.0, delta=0.05)
        self.assertIn(self.offcut, line.dim_fitting_lot_ids)

    def test_reserved_offcut(self):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [(0, 0, {"product_id": self.sheet.id, "product_uom_qty": 7.85,
                                   "dim_reserved_lot_id": self.offcut.id})],
        })
        order.action_confirm()
        move = order.picking_ids.move_ids
        self.assertEqual(move.dim_reserved_lot_id, self.offcut)
        self.assertEqual(move.move_line_ids.lot_id, self.offcut)

    def test_rpc_style_create(self):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [(0, 0, {"product_id": self.sheet.id, "dim_secondary_qty": 2.0})],
        })
        self.assertAlmostEqual(order.order_line.product_uom_qty, 31.4, delta=0.01)
