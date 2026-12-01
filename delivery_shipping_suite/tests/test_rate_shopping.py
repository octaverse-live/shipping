from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestRateShopping(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        def carrier(name, price, days):
            ship_product = cls.env["product.product"].create({
                "name": "Shipping %s" % name, "type": "service", "list_price": 0})
            return cls.env["delivery.carrier"].create({
                "name": name, "delivery_type": "fixed", "fixed_price": price,
                "product_id": ship_product.id, "rs_transit_days": days,
            })
        cls.ground = carrier("Ground", 10.0, 4)
        cls.express = carrier("Express", 15.0, 2)
        cls.economy = carrier("Economy", 8.0, 7)
        cls.profile = cls.env["delivery.rate.shop.profile"].create({
            "name": "Test profile",
            "carrier_ids": [(6, 0, (cls.ground | cls.express | cls.economy).ids)],
            "selection_rule": "cheapest",
            "customer_price_mode": "markup",
            "markup_percent": 10.0,
        })
        cls.env.company.rs_default_profile_id = cls.profile
        cls.partner = cls.env["res.partner"].create({"name": "Rate Customer"})
        cls.product = cls.env["product.product"].create({
            "name": "Boxed Item", "type": "consu", "is_storable": True,
            "list_price": 50.0, "weight": 1.0})
        warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.env["stock.quant"]._update_available_quantity(cls.product, warehouse.lot_stock_id, 100)

    def _order(self, **vals):
        return self.env["sale.order"].create(dict({
            "partner_id": self.partner.id,
            "order_line": [(0, 0, {"product_id": self.product.id, "product_uom_qty": 2})],
        }, **vals))

    def _best(self, quotes):
        return quotes.filtered("is_recommended")

    def test_cheapest(self):
        order = self._order()
        self.assertEqual(order.rs_profile_id, self.profile)
        quotes = order._rs_shop()
        self.assertEqual(len(quotes), 3)
        self.assertEqual(self._best(quotes).carrier_id, self.economy)
        self.assertAlmostEqual(self._best(quotes).customer_price, 8.8)

    def test_fastest(self):
        self.profile.selection_rule = "fastest"
        quotes = self._order()._rs_shop()
        self.assertEqual(self._best(quotes).carrier_id, self.express)

    def test_cheapest_on_time(self):
        self.profile.selection_rule = "cheapest_on_time"
        order = self._order(commitment_date=fields.Datetime.now() + timedelta(days=5))
        self.assertEqual(self._best(order._rs_shop()).carrier_id, self.ground)

    def test_best_value(self):
        self.profile.write({"selection_rule": "best_value", "value_day_cost": 2.0})
        # ground 10+8=18, express 15+4=19, economy 8+14=22
        self.assertEqual(self._best(self._order()._rs_shop()).carrier_id, self.ground)

    def test_max_days_and_exclusions(self):
        self.profile.write({"max_transit_days": 5, "excluded_services": "Ground"})
        quotes = self._order()._rs_shop()
        self.assertEqual(self._best(quotes).carrier_id, self.express)
        self.assertEqual(set(quotes.filtered(lambda q: q.state == "excluded").carrier_id.ids),
                         {self.ground.id, self.economy.id})

    def test_preferred_carrier_breaks_ties(self):
        self.express.fixed_price = 8.0
        self.express.rs_transit_days = 7
        self.profile.preferred_carrier_ids = self.express
        self.assertEqual(self._best(self._order()._rs_shop()).carrier_id, self.express)

    def test_customer_price_rules(self):
        self.profile.write({"customer_price_mode": "flat", "flat_amount": 5.0})
        quotes = self._order()._rs_shop()
        self.assertTrue(all(q.customer_price == 5.0 for q in quotes))
        self.profile.write({"customer_price_mode": "markup", "markup_percent": 0,
                            "markup_fixed": 1.13, "round_up_to": 0.5})
        quotes = self._order()._rs_shop()
        self.assertEqual(self._best(quotes).customer_price, 9.5)  # 8 + 1.13 -> 9.5
        self.profile.free_over_amount = 50.0
        quotes = self._order()._rs_shop()
        self.assertTrue(all(q.customer_price == 0.0 for q in quotes))

    def test_select_quote_sets_delivery_line(self):
        order = self._order()
        best = self._best(order._rs_shop())
        best.action_select()
        self.assertEqual(order.carrier_id, self.economy)
        line = order.order_line.filtered("is_delivery")
        self.assertEqual(line.price_unit, 8.8)
        self.assertEqual(order.rs_selected_quote_id, best)
        order.action_confirm()
        picking = order.picking_ids
        self.assertEqual(picking._rs_effective_quote(), best)

    def test_picking_shop_and_auto_select(self):
        self.profile.selection_rule = "fastest"
        order = self._order()
        order.action_confirm()
        picking = order.picking_ids
        self.assertTrue(picking.rs_can_shop)
        picking.move_ids.quantity = 2
        picking.move_ids.picked = True
        picking.button_validate()
        self.assertEqual(picking.state, "done")
        self.assertEqual(picking.carrier_id, self.express)
        self.assertTrue(picking.rs_selected_quote_id.is_selected)

    def test_errors_do_not_block_other_carriers(self):
        broken = self.env["delivery.carrier"].create({
            "name": "Rules only", "delivery_type": "base_on_rule",
            "product_id": self.ground.product_id.id})
        self.profile.carrier_ids |= broken
        quotes = self._order()._rs_shop()
        self.assertEqual(len(quotes.filtered(lambda q: q.state == "valid")), 3)
        self.assertEqual(self._best(quotes).carrier_id, self.economy)

    def test_bulk_action(self):
        orders = self._order() | self._order()
        orders.action_confirm()
        pickings = orders.picking_ids
        pickings.action_rs_shop_and_pick_best()
        self.assertEqual(pickings.carrier_id, self.economy)
