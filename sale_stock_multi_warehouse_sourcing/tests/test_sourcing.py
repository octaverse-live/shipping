from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestMultiWarehouseSourcing(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.write({"mws_enabled": True, "mws_strategy": "fewest_shipments"})
        cls.wh1 = cls.env["stock.warehouse"].search([("company_id", "=", cls.company.id)], limit=1)
        cls.wh2 = cls.env["stock.warehouse"].create({"name": "East Hub", "code": "EAST"})
        cls.wh3 = cls.env["stock.warehouse"].create({"name": "South Hub", "code": "SOUT"})
        cls.customer = cls.env["res.partner"].create({"name": "Sourcing Customer"})
        cls.product_a = cls.env["product.product"].create({
            "name": "Sourcing Widget A", "type": "consu", "is_storable": True, "list_price": 10})
        cls.product_b = cls.env["product.product"].create({
            "name": "Sourcing Widget B", "type": "consu", "is_storable": True, "list_price": 20})
        Quant = cls.env["stock.quant"]
        Quant._update_available_quantity(cls.product_a, cls.wh1.lot_stock_id, 5)
        Quant._update_available_quantity(cls.product_a, cls.wh2.lot_stock_id, 5)
        Quant._update_available_quantity(cls.product_b, cls.wh2.lot_stock_id, 10)

    def _order(self, lines, **vals):
        return self.env["sale.order"].create(dict({
            "partner_id": self.customer.id,
            "warehouse_id": self.wh1.id,
            "order_line": [(0, 0, {"product_id": p.id, "product_uom_qty": q}) for p, q in lines],
        }, **vals))

    def _outgoing(self, order):
        return order.picking_ids.filtered(lambda p: p.picking_type_code == "outgoing")

    def test_single_warehouse_when_possible(self):
        """One warehouse holding everything wins, even if it is not the main one."""
        order = self._order([(self.product_a, 4), (self.product_b, 2)])
        order.action_confirm()
        pickings = self._outgoing(order)
        self.assertEqual(len(pickings), 1)
        self.assertEqual(pickings.picking_type_id.warehouse_id, self.wh2)
        self.assertEqual(order.mws_shipment_count, 1)

    def test_split_across_warehouses(self):
        order = self._order([(self.product_a, 8)])
        order.action_mws_compute_sourcing()
        self.assertEqual(order.mws_shipment_count, 2)
        self.assertIn("2 separate shipments", order.mws_shipment_plan)
        order.action_confirm()
        pickings = self._outgoing(order)
        self.assertEqual(len(pickings), 2)
        self.assertEqual(sorted(pickings.mapped("move_ids.product_uom_qty")), [3.0, 5.0])
        self.assertEqual(set(pickings.picking_type_id.warehouse_id.ids), {self.wh1.id, self.wh2.id})

    def test_shortage_waits_in_main_warehouse(self):
        order = self._order([(self.product_a, 13)])
        order.action_confirm()
        by_wh = {}
        for move in self._outgoing(order).move_ids:
            by_wh[move.warehouse_id] = by_wh.get(move.warehouse_id, 0) + move.product_uom_qty
        self.assertEqual(by_wh[self.wh1], 8.0)  # 5 in stock + 3 short
        self.assertEqual(by_wh[self.wh2], 5.0)

    def test_quantity_increase_after_confirmation(self):
        order = self._order([(self.product_a, 5)])
        order.action_confirm()
        self.assertEqual(len(self._outgoing(order)), 1)
        order.order_line.product_uom_qty = 9
        pickings = self._outgoing(order)
        self.assertEqual(sum(pickings.move_ids.mapped("product_uom_qty")), 9.0)
        self.assertEqual(len(pickings.picking_type_id.warehouse_id), 2)

    def test_quantity_decrease_after_confirmation(self):
        order = self._order([(self.product_a, 8)])
        order.action_confirm()
        order.order_line.product_uom_qty = 6
        moves = self._outgoing(order).move_ids.filtered(lambda m: m.state != "cancel")
        self.assertEqual(sum(moves.mapped("product_uom_qty")), 6.0)
        self.assertEqual(sum(order.mws_sourcing_ids.mapped("product_uom_qty")), 6.0)

    def test_manual_split_is_respected(self):
        order = self._order([(self.product_a, 4)])
        self.env["sale.order.line.sourcing"].create({
            "order_line_id": order.order_line.id, "warehouse_id": self.wh3.id, "product_uom_qty": 4})
        order.action_confirm()
        self.assertEqual(self._outgoing(order).picking_type_id.warehouse_id, self.wh3)

    def test_priority_strategy(self):
        self.wh2.mws_priority = 1
        self.wh1.mws_priority = 5
        order = self._order([(self.product_a, 4)], mws_strategy="priority")
        order.action_confirm()
        self.assertEqual(self._outgoing(order).picking_type_id.warehouse_id, self.wh2)

    def test_service_area_excludes_warehouse(self):
        self.wh2.mws_country_ids = self.env.ref("base.fr")
        self.customer.country_id = self.env.ref("base.us")
        order = self._order([(self.product_a, 8)])
        order.action_confirm()
        self.assertEqual(self._outgoing(order).picking_type_id.warehouse_id, self.wh1)

    def test_min_split_amount_keeps_small_parts_home(self):
        self.company.mws_min_split_amount = 100.0
        order = self._order([(self.product_a, 7)])  # 2 extra units = 20.0 < 100
        order.action_confirm()
        self.assertEqual(self._outgoing(order).picking_type_id.warehouse_id, self.wh1)

    def test_disabled_keeps_standard_flow(self):
        order = self._order([(self.product_a, 8)], mws_allow_split=False)
        order.action_confirm()
        self.assertEqual(self._outgoing(order).picking_type_id.warehouse_id, self.wh1)
        self.assertFalse(order.mws_sourcing_ids)

    def test_three_step_delivery(self):
        """Pick > pack > ship in one warehouse, one step in the other."""
        self.wh2.delivery_steps = "pick_pack_ship"
        order = self._order([(self.product_a, 8)])
        order.action_confirm()
        self.assertEqual(order.mws_shipment_count, 2)
        self.assertTrue(order.picking_ids.filtered(
            lambda p: p.picking_type_id.warehouse_id == self.wh2))
        for _round in range(5):
            ready = order.picking_ids.filtered(lambda p: p.state == "assigned")
            if not ready:
                break
            for picking in ready:
                for move in picking.move_ids:
                    move.quantity = move.product_uom_qty
                picking.move_ids.picked = True
                picking.button_validate()
        done_out = self._outgoing(order).filtered(lambda p: p.state == "done")
        self.assertEqual(set(done_out.picking_type_id.warehouse_id.ids), {self.wh1.id, self.wh2.id})
        self.assertEqual(order.order_line.qty_delivered, 8.0)

    def test_sourcing_analysis(self):
        order = self._order([(self.product_a, 8)])
        order.action_confirm()
        self.assertEqual(order.mws_shipment_count, 2)
        groups = self.env["sale.order.line.sourcing"].formatted_read_group(
            [("order_id", "=", order.id)], ["warehouse_id"], ["product_uom_qty:sum", "value:sum"])
        self.assertEqual(sorted(g["product_uom_qty:sum"] for g in groups), [3.0, 5.0])
        helper = order.mws_sourcing_ids.filtered(lambda s: not s.is_main_warehouse)
        self.assertEqual(helper.warehouse_id, self.wh2)
        self.assertEqual(helper.value, helper.product_uom_qty * 10)
