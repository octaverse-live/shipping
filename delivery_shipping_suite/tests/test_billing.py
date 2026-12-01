from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestThirdPartyBilling(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        product = cls.env["product.product"].create({"name": "Freight (test)", "type": "service"})
        cls.carrier = cls.env["delivery.carrier"].create({
            "name": "UPS Ground", "delivery_type": "fixed", "fixed_price": 12.0,
            "product_id": product.id, "invoice_policy": "real"})
        cls.customer = cls.env["res.partner"].create({
            "name": "Collect Customer", "zip": "10005",
            "country_id": cls.env.ref("base.us").id, "shipping_payer": "recipient"})
        cls.account = cls.env["delivery.billing.account"].create({
            "partner_id": cls.customer.id, "carrier_name": "UPS",
            "account_number": "AB12345", "is_default": True})
        cls.item = cls.env["product.product"].create({
            "name": "Billing Item", "type": "consu", "is_storable": True, "weight": 1})
        warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.env["stock.quant"]._update_available_quantity(cls.item, warehouse.lot_stock_id, 10)

    def _order(self, partner):
        order = self.env["sale.order"].create({
            "partner_id": partner.id,
            "order_line": [(0, 0, {"product_id": self.item.id, "product_uom_qty": 1})],
        })
        order.set_delivery_line(self.carrier, 12.0)
        return order

    def test_recipient_billing_no_charge(self):
        order = self._order(self.customer)
        self.assertEqual(order.shipping_payer, "recipient")
        self.assertEqual(order.shipping_billing_account_id, self.account)
        line = order.order_line.filtered("is_delivery")
        self.assertEqual(line.price_unit, 0.0)
        self.assertIn("*****2345"[-4:], line.name)
        order.action_confirm()
        picking = order.picking_ids
        self.assertEqual(picking.shipping_payer, "recipient")
        payment = picking._shipping_payment_values()
        self.assertEqual(payment["type"], "RECEIVER")
        self.assertEqual(payment["account"], "AB12345")
        self.assertEqual(payment["postal_code"], "10005")
        picking.send_to_shipper()
        self.assertEqual(picking.carrier_price, 0.0)
        self.assertEqual(order.order_line.filtered("is_delivery").price_unit, 0.0)

    def test_third_party(self):
        payer = self.env["res.partner"].create({"name": "Logistics Partner", "zip": "75001",
                                                "country_id": self.env.ref("base.fr").id})
        self.env["delivery.billing.account"].create({
            "partner_id": payer.id, "carrier_name": "UPS", "account_number": "TP999"})
        customer = self.env["res.partner"].create({
            "name": "Dropship Customer", "shipping_payer": "third_party",
            "shipping_third_party_id": payer.id})
        order = self._order(customer)
        self.assertEqual(order.shipping_billing_account_id.account_number, "TP999")
        order.action_confirm()
        payment = order.picking_ids._shipping_payment_values()
        self.assertEqual(payment, {"type": "THIRD_PARTY", "account": "TP999",
                                   "postal_code": "75001", "country": "FR"})

    def test_missing_account_blocks_shipping(self):
        customer = self.env["res.partner"].create({"name": "No Account", "shipping_payer": "recipient"})
        order = self._order(customer)
        order.action_confirm()
        with self.assertRaises(UserError):
            order.picking_ids._shipping_payment_values()

    def test_sender_pays_as_usual(self):
        customer = self.env["res.partner"].create({"name": "Prepaid Customer"})
        order = self._order(customer)
        self.assertEqual(order.shipping_payer, "sender")
        order.action_confirm()
        self.assertIsNone(order.picking_ids._shipping_payment_values())
