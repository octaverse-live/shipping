from odoo import fields, models, tools


class DeliveryShippingReport(models.Model):
    _name = "delivery.shipping.report"
    _description = "Shipping Cost Analysis"
    _auto = False
    _order = "date desc"

    date = fields.Datetime(readonly=True, string="Shipped On")
    picking_id = fields.Many2one("stock.picking", readonly=True, string="Transfer")
    sale_id = fields.Many2one("sale.order", readonly=True, string="Sales Order")
    partner_id = fields.Many2one("res.partner", readonly=True, string="Customer")
    carrier_id = fields.Many2one("delivery.carrier", readonly=True, string="Delivery Method")
    warehouse_id = fields.Many2one("stock.warehouse", readonly=True)
    company_id = fields.Many2one("res.company", readonly=True)
    currency_id = fields.Many2one("res.currency", readonly=True)
    shipping_payer = fields.Selection([("sender", "Sender (us)"), ("recipient", "Recipient's account"),
                                       ("third_party", "Third-party account")], readonly=True)
    is_insured = fields.Boolean(readonly=True, string="Insured")
    weight = fields.Float(readonly=True)
    cost = fields.Monetary(readonly=True, string="Carrier Cost")
    billed = fields.Monetary(readonly=True, string="Carrier Billed")
    charged = fields.Monetary(readonly=True, string="Customer Charged")
    margin = fields.Monetary(readonly=True, string="Freight Margin")
    cost_state = fields.Selection([("none", "No cost"), ("known", "Cost known"), ("accrued", "Accrued"),
                                   ("billed", "Billed")], readonly=True, string="Cost Status")
    nbr = fields.Integer(readonly=True, string="Shipments")

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                SELECT p.id AS id,
                       p.date_done AS date,
                       p.id AS picking_id,
                       p.sale_id AS sale_id,
                       p.partner_id AS partner_id,
                       p.carrier_id AS carrier_id,
                       pt.warehouse_id AS warehouse_id,
                       p.company_id AS company_id,
                       c.currency_id AS currency_id,
                       p.shipping_payer AS shipping_payer,
                       COALESCE(p.is_insured, false) AS is_insured,
                       p.weight AS weight,
                       COALESCE(p.ship_cost_actual, 0) AS cost,
                       COALESCE(p.ship_cost_billed, 0) AS billed,
                       COALESCE(p.ship_charged, 0) AS charged,
                       COALESCE(p.ship_margin, 0) AS margin,
                       COALESCE(p.ship_cost_state, 'none') AS cost_state,
                       1 AS nbr
                  FROM stock_picking p
                  JOIN stock_picking_type pt ON pt.id = p.picking_type_id
                  JOIN res_company c ON c.id = p.company_id
                 WHERE p.state = 'done'
                   AND pt.code = 'outgoing'
                   AND p.carrier_id IS NOT NULL
            )""" % self._table)
