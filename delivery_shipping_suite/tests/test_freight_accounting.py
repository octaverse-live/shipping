from odoo.tests import TransactionCase, tagged
from odoo.tools.binary import BinaryBytes


@tagged("post_install", "-at_install")
class TestFreightAccounting(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        Account = cls.env["account.account"]
        cls.expense = Account.create({"name": "Freight expense", "code": "611099", "account_type": "expense"})
        cls.accrual = Account.create({"name": "Accrued freight", "code": "211099",
                                      "account_type": "liability_current"})
        cls.journal = cls.env["account.journal"].search(
            [("type", "=", "general"), ("company_id", "=", cls.company.id)], limit=1)
        cls.company.write({"ship_accrual_enabled": True, "ship_expense_account_id": cls.expense.id,
                           "ship_accrual_account_id": cls.accrual.id, "ship_journal_id": cls.journal.id})
        cls.vendor = cls.env["res.partner"].create({"name": "Parcel Carrier Inc."})
        product = cls.env["product.product"].create({"name": "Freight (acc)", "type": "service"})
        cls.carrier = cls.env["delivery.carrier"].create({
            "name": "Ground (acc)", "delivery_type": "fixed", "fixed_price": 12.0,
            "product_id": product.id, "ship_vendor_id": cls.vendor.id})
        cls.customer = cls.env["res.partner"].create({"name": "Freight Customer"})
        cls.item = cls.env["product.product"].create({
            "name": "Freight Item", "type": "consu", "is_storable": True, "weight": 2.0, "list_price": 40})
        wh = cls.env["stock.warehouse"].search([("company_id", "=", cls.company.id)], limit=1)
        cls.env["stock.quant"]._update_available_quantity(cls.item, wh.lot_stock_id, 50)

    def _ship(self, partner=None, charge=15.0, qty=2):
        order = self.env["sale.order"].create({
            "partner_id": (partner or self.customer).id,
            "order_line": [(0, 0, {"product_id": self.item.id, "product_uom_qty": qty})],
        })
        order.set_delivery_line(self.carrier, charge)
        order.action_confirm()
        picking = order.picking_ids
        picking.move_ids.quantity = qty
        picking.move_ids.picked = True
        picking.button_validate()
        if not picking.ship_cost_state or picking.ship_cost_state == "none":
            picking.send_to_shipper()
        return order, picking

    def test_cost_charged_margin_and_accrual(self):
        _order, picking = self._ship()
        self.assertEqual(picking.ship_cost_actual, 12.0)
        self.assertEqual(picking.ship_charged, 15.0)
        self.assertEqual(picking.ship_margin, 3.0)
        self.assertEqual(picking.ship_cost_state, "accrued")
        move = picking.ship_accrual_move_id
        self.assertEqual(move.state, "posted")
        debit = move.line_ids.filtered(lambda l: l.account_id == self.expense)
        credit = move.line_ids.filtered(lambda l: l.account_id == self.accrual)
        self.assertEqual((debit.debit, credit.credit), (12.0, 12.0))

    def test_third_party_has_no_cost(self):
        payer = self.env["res.partner"].create({"name": "Collect Co", "shipping_payer": "recipient"})
        self.env["delivery.billing.account"].create({
            "partner_id": payer.id, "carrier_name": "Ground", "account_number": "X1"})
        _order, picking = self._ship(partner=payer)
        self.assertEqual(picking.ship_cost_actual, 0.0)
        self.assertFalse(picking.ship_accrual_move_id)

    def test_import_match_and_bill(self):
        _o1, p1 = self._ship()
        _o2, p2 = self._ship(charge=20.0)
        p1.carrier_tracking_ref = "1Z999AA10123456784"
        p2.carrier_tracking_ref = "1Z999AA10123456785,1Z999AA10123456786"
        csv_data = ("Tracking Number;Service;Net Charge\n"
                    "1Z999AA10123456784;Ground;13,50\n"
                    "1Z999AA10123456786;Ground;12.00\n"
                    "1Z000000000000000;Address correction;4.00\n")
        wizard = self.env["delivery.carrier.bill.import"].create({
            "file": BinaryBytes(csv_data.encode()), "filename": "ups.csv",
            "partner_id": self.vendor.id, "carrier_id": self.carrier.id, "name": "UPS-INV-1"})
        action = wizard.action_import()
        bill = self.env["delivery.carrier.bill"].browse(action["res_id"])
        self.assertEqual(bill.matched_count, 2)
        self.assertEqual(bill.unmatched_count, 1)
        self.assertEqual(bill.line_ids[0].picking_id, p1)
        self.assertEqual(bill.line_ids[1].picking_id, p2)
        self.assertAlmostEqual(bill.amount_variance, 13.5 + 12 + 4 - 24)
        bill.action_create_bill()
        move = bill.move_id
        self.assertEqual(move.move_type, "in_invoice")
        self.assertEqual(move.partner_id, self.vendor)
        self.assertAlmostEqual(move.amount_untaxed, 29.5)
        accrual_lines = move.invoice_line_ids.filtered(lambda l: l.account_id == self.accrual)
        self.assertEqual(sum(accrual_lines.mapped("price_subtotal")), 24.0)
        self.assertEqual(p1.ship_cost_state, "billed")
        self.assertEqual(p1.ship_cost_billed, 13.5)
        self.assertEqual(p1.ship_margin, 1.5)
        self.env.flush_all()
        report = self.env["delivery.shipping.report"].search([("picking_id", "=", p1.id)])
        self.assertEqual(report.margin, 1.5)
        self.assertEqual(report.billed, 13.5)

    def test_charge_split_by_weight_between_shipments(self):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [(0, 0, {"product_id": self.item.id, "product_uom_qty": 4})],
        })
        order.set_delivery_line(self.carrier, 30.0)
        order.action_confirm()
        picking = order.picking_ids
        picking.move_ids.quantity = 1
        picking.move_ids.picked = True
        picking.with_context(cancel_backorder=False)._action_done()
        backorder = order.picking_ids - picking
        self.assertTrue(backorder)
        self.assertAlmostEqual(picking.ship_charged + backorder.ship_charged, 30.0, places=2)
        self.assertAlmostEqual(picking.ship_charged, 7.5, places=2)
