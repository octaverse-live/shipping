from contextlib import contextmanager
from unittest.mock import patch

import requests

from odoo.tests import TransactionCase, tagged

from odoo.addons.delivery_easypost.models.easypost_request import EasypostRequest

RATES = [
    {"service": "FEDEX_GROUND", "carrier": "FedEx", "rate": "17.27", "currency": "USD",
     "delivery_days": 4, "delivery_date": None},
    {"service": "FEDEX_2_DAY", "carrier": "FedEx", "rate": "45.05", "currency": "USD",
     "delivery_days": 2, "delivery_date": None},
    {"service": "PRIORITY_OVERNIGHT", "carrier": "FedEx", "rate": "136.15", "currency": "USD",
     "delivery_days": 1, "delivery_date": None},
]


@tagged("post_install", "-at_install")
class TestEasypostRateShopping(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        us = cls.env.ref("base.us")
        cls.env.company.partner_id.write({
            "street": "44 Wall Street", "city": "New York", "zip": "10005",
            "state_id": cls.env.ref("base.state_us_27").id, "country_id": us.id, "phone": "+19293526366"})
        cls.customer = cls.env["res.partner"].create({
            "name": "Jackson", "street": "1515 Main Street", "city": "Columbia", "zip": "29201",
            "state_id": cls.env.ref("base.state_us_41").id, "country_id": us.id, "phone": "3345021024",
            "shipping_payer": "recipient"})
        cls.env["delivery.billing.account"].create({
            "partner_id": cls.customer.id, "carrier_name": "FedEx", "account_number": "FX123",
            "postal_code": "29201", "country_id": us.id})
        package_type = cls.env["stock.package.type"].create({
            "name": "Box", "package_carrier_type": "easypost", "max_weight": 50,
            "height": 10, "packaging_length": 10, "width": 10})
        product = cls.env["product.product"].create({"name": "EasyPost freight", "type": "service"})
        cls.carrier = cls.env["delivery.carrier"].create({
            "name": "EasyPost FedEx", "delivery_type": "easypost", "product_id": product.id,
            "easypost_test_api_key": "test", "easypost_production_api_key": "prod",
            "easypost_delivery_type": "FedEx", "easypost_delivery_type_id": "ca_1",
            "easypost_default_package_type_id": package_type.id, "integration_level": "rate_and_ship",
        })
        cls.profile = cls.env["delivery.rate.shop.profile"].create({
            "name": "EasyPost", "carrier_ids": [(6, 0, cls.carrier.ids)],
            "selection_rule": "cheapest", "customer_price_mode": "cost"})
        cls.env.company.rs_default_profile_id = cls.profile
        cls.policy = cls.env["delivery.insurance.policy"].create({
            "name": "Declared value", "provider_type": "carrier", "rate_percent": 1.0,
            "currency_id": cls.env.ref("base.USD").id})
        cls.item = cls.env["product.product"].create({
            "name": "Server", "type": "consu", "is_storable": True, "weight": 3.0, "list_price": 400})
        wh = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.env["stock.quant"]._update_available_quantity(cls.item, wh.lot_stock_id, 10)

    @contextmanager
    def mock_easypost(self):
        calls = []

        def fake(request_self, endpoint, request_type="get", data=None):
            calls.append((endpoint, dict(data or {})))
            if endpoint == "orders":
                return {"id": "order_1", "rates": RATES, "messages": [], "shipments": [{"id": "shp_1"}]}
            if endpoint == "orders/order_1/buy":
                return {"messages": [], "shipments": [{
                    "tracking_code": "TRK1", "tracker": {"public_url": "https://track.example/TRK1"},
                    "postage_label": {"label_url": "https://label.example/TRK1.pdf"}, "forms": []}]}
            if endpoint == "users":
                return {"insurance_fee_rate": "0.01", "insurance_fee_minimum": "1"}
            return {}

        def no_download(*args, **kwargs):
            raise requests.ConnectionError("offline test")

        with patch.object(EasypostRequest, "_make_api_request", fake), \
                patch.object(requests.Session, "get", no_download):
            yield calls

    def _order(self):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [(0, 0, {"product_id": self.item.id, "product_uom_qty": 1, "price_unit": 400})],
        })
        return order

    def test_one_quote_per_service(self):
        order = self._order()
        with self.mock_easypost():
            quotes = order._rs_shop()
        self.assertEqual(len(quotes), 3)
        self.assertEqual(set(quotes.mapped("service_code")),
                         {"FEDEX_GROUND", "FEDEX_2_DAY", "PRIORITY_OVERNIGHT"})
        best = quotes.filtered("is_recommended")
        self.assertEqual(best.service_code, "FEDEX_GROUND")
        self.assertAlmostEqual(best.cost, 17.27, places=2)
        self.assertEqual(best.service_name, "FedEx Fedex Ground")

    def test_label_uses_chosen_service_billing_and_declared_value(self):
        self.profile.selection_rule = "fastest"
        order = self._order()
        order.insure_shipment = True
        order.insurance_policy_id = self.policy
        order.action_confirm()
        picking = order.picking_ids
        picking.carrier_id = self.carrier
        picking.move_ids.quantity = 1
        picking.move_ids.picked = True
        with self.mock_easypost() as calls:
            best = picking._rs_shop().filtered("is_recommended")
            self.assertEqual(best.service_code, "PRIORITY_OVERNIGHT")
            picking._rs_apply_quote(best)
            picking.button_validate()
        self.assertEqual(picking.state, "done")
        self.assertEqual(picking.carrier_tracking_ref, "TRK1")
        buy = [data for endpoint, data in calls if endpoint == "orders/order_1/buy"][-1]
        self.assertEqual(buy["service"], "PRIORITY_OVERNIGHT")
        order_payload = [data for endpoint, data in calls if endpoint == "orders"][-1]
        self.assertEqual(order_payload["order[shipments][0][options][payment][type]"], "RECEIVER")
        self.assertEqual(order_payload["order[shipments][0][options][payment][account]"], "FX123")
        insure = [data for endpoint, data in calls if endpoint.endswith("/insure")]
        self.assertTrue(insure)
        self.assertAlmostEqual(float(insure[0]["amount"]), 400.0, places=1)
        # the carrier keeps its own configuration afterwards
        self.assertFalse(self.carrier.easypost_default_service_id)
        self.assertEqual(self.carrier.shipping_insurance, 0)
        self.assertEqual(picking.carrier_price, 0.0)
