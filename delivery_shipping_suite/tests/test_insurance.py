from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestShippingInsurance(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.currency = cls.env.company.currency_id
        cls.policy = cls.env["delivery.insurance.policy"].create({
            "name": "Carrier cover", "provider_type": "carrier",
            "rate_type": "percent", "rate_percent": 2.0, "minimum_premium": 3.0,
            "auto_insure_over": 500.0, "value_basis": "sale",
            "charge_customer": True,
            "product_id": cls.env.ref("delivery_shipping_suite.product_shipping_insurance").id,
            "currency_id": cls.currency.id,
        })
        cls.env.company.insurance_policy_id = cls.policy
        cls.partner = cls.env["res.partner"].create({"name": "Insured Customer"})
        cls.excluded_categ = cls.env["product.category"].create({"name": "Not insurable"})
        cls.watch = cls.env["product.product"].create({
            "name": "Watch", "type": "consu", "is_storable": True, "list_price": 300.0, "standard_price": 100})
        cls.paper = cls.env["product.product"].create({
            "name": "Brochure", "type": "consu", "is_storable": True, "list_price": 50.0,
            "categ_id": cls.excluded_categ.id})
        wh = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        for product in (cls.watch, cls.paper):
            cls.env["stock.quant"]._update_available_quantity(product, wh.lot_stock_id, 20)
        product = cls.env["product.product"].create({"name": "Freight (ins)", "type": "service"})
        cls.carrier = cls.env["delivery.carrier"].create({
            "name": "Insured Ground", "delivery_type": "fixed", "fixed_price": 5.0, "product_id": product.id})

    def _order(self, qty, **vals):
        lines = [(0, 0, {"product_id": self.watch.id, "product_uom_qty": qty, "price_unit": 300.0})]
        return self.env["sale.order"].create(dict({"partner_id": self.partner.id, "order_line": lines}, **vals))

    def test_percent_premium_and_minimum(self):
        self.assertEqual(self.policy._premium(1000.0), 20.0)
        self.assertEqual(self.policy._premium(50.0), 3.0)

    def test_table_premium_and_cap(self):
        self.policy.write({"rate_type": "table", "max_insured_value": 1500.0, "rate_line_ids": [
            (0, 0, {"value_from": 0, "value_to": 1000, "premium": 8}),
            (0, 0, {"value_from": 1000.01, "value_to": 0, "premium": 15}),
        ]})
        self.assertEqual(self.policy._premium(400.0), 8.0)
        self.assertEqual(self.policy._premium(5000.0), 15.0)
        self.assertEqual(self.policy._insured_value(5000.0), 1500.0)

    def test_auto_insure_over_threshold(self):
        small = self._order(1)
        self.assertEqual(small.insurance_premium, 0.0)
        big = self._order(2)
        self.assertEqual(big.insurance_value, 600.0)
        self.assertEqual(big.insurance_premium, 12.0)
        big.action_confirm()
        line = big.order_line.filtered("insurance_line")
        self.assertEqual(line.price_unit, 12.0)
        picking = big.picking_ids
        self.assertTrue(picking.is_insured)
        self.assertEqual(picking.insured_value, 600.0)
        self.assertEqual(picking._insurance_declared_value(), 600.0)

    def test_excluded_category(self):
        self.policy.excluded_categ_ids = self.excluded_categ
        order = self._order(2)
        order.order_line = [(0, 0, {"product_id": self.paper.id, "product_uom_qty": 4, "price_unit": 50.0})]
        self.assertEqual(order.insurance_value, 600.0)

    def test_requested_insurance_below_threshold(self):
        order = self._order(1, insure_shipment=True)
        self.assertEqual(order.insurance_premium, 6.0)
        order.action_confirm()
        self.assertTrue(order.picking_ids.is_insured)

    def test_third_party_not_declared_to_carrier(self):
        self.policy.provider_type = "third_party"
        order = self._order(2)
        order.action_confirm()
        self.assertEqual(order.picking_ids._insurance_declared_value(), 0.0)

    def test_claim_flow(self):
        order = self._order(2, carrier_id=self.carrier.id)
        order.action_confirm()
        picking = order.picking_ids
        picking.move_ids.quantity = 2
        picking.move_ids.picked = True
        picking.button_validate()
        action = picking.action_open_insurance_claims()
        claim = self.env["delivery.insurance.claim"].with_context(action["context"]).create({
            "incident_type": "lost"})
        self.assertTrue(claim.name.startswith("CLM/"))
        self.assertEqual(claim.amount_claimed, 600.0)
        claim.action_submit()
        claim.action_approve()
        claim.action_paid()
        self.assertEqual(claim.state, "paid")
        self.assertEqual(claim.amount_paid, 600.0)
        self.assertEqual(picking.insurance_claim_count, 1)
