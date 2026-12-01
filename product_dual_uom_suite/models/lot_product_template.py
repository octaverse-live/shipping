from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    dim_secondary_on_hand = fields.Float(
        string="On Hand (2nd Unit)", compute="_compute_dim_secondary_on_hand", digits=(16, 3))
    dim_remnant_count = fields.Integer(string="Offcuts", compute="_compute_dim_secondary_on_hand")

    def _compute_dim_secondary_on_hand(self):
        for template in self:
            if template.dim_mode == "none" or not template.ids:
                template.dim_secondary_on_hand = 0.0
                template.dim_remnant_count = 0
                continue
            quants = self.env["stock.quant"].search([
                ("product_id.product_tmpl_id", "=", template.id),
                ("location_id.usage", "=", "internal")])
            template.dim_secondary_on_hand = sum(quants.mapped("dim_secondary_qty"))
            template.dim_remnant_count = len(quants.filtered(lambda q: q.lot_id.is_remnant).lot_id)

    def action_dim_open_remnants(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": self.env._("Offcuts"),
            "res_model": "stock.lot", "view_mode": "list,form",
            "domain": [("product_id.product_tmpl_id", "=", self.id), ("is_remnant", "=", True),
                       ("product_qty", ">", 0)],
        }

    def _dim_find_pieces(self, length, width=0.0, location=None, remnants_first=True):
        """Lots in stock that a ``length`` x ``width`` piece can be cut from.

        Smallest fitting area first, offcuts before full sheets."""
        self.ensure_one()
        domain = [("product_id.product_tmpl_id", "=", self.id), ("quantity", ">", 0),
                  ("lot_id", "!=", False), ("location_id.usage", "=", "internal")]
        if location:
            domain.append(("location_id", "child_of", location.id))
        quants = self.env["stock.quant"].search(domain)
        lots = quants.filtered(lambda q: q.quantity - q.reserved_quantity > 0).lot_id
        lots = lots.filtered(lambda l: l._dim_fits(length, width))
        return lots.sorted(lambda l: (
            0 if (remnants_first and l.is_remnant) else 1,
            (l.dim_area or l.dim_length), l.id))
