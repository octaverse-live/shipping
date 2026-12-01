from markupsafe import Markup, escape

from odoo import models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _action_done(self):
        res = super()._action_done()
        self._dim_check_tolerance()
        return res

    def _dim_check_tolerance(self):
        """Post a warning when a measured ratio is far from nominal."""
        for picking in self:
            issues = []
            for line in picking.move_line_ids.filtered(
                    lambda l: l.product_id.dim_mode == "catch_weight" and l.quantity):
                product = line.product_id
                nominal = product.dim_factor
                measured = line._dim_measured_ratio()
                if nominal and measured and abs(measured / nominal - 1) * 100 > product.dim_tolerance:
                    issues.append(self.env._(
                        "%(product)s %(lot)s: %(measured).3f %(unit)s per unit, expected %(nominal).3f",
                        product=product.display_name, lot=line.lot_id.name or "",
                        measured=measured, unit=product.dim_secondary_uom_id.name, nominal=nominal))
                if line.lot_id and product.dim_mode == "catch_weight" and measured \
                        and picking.picking_type_code == "incoming":
                    line.lot_id.dim_ratio = measured
            if issues:
                body = Markup("<p>%s</p><ul>%s</ul>") % (
                    self.env._("Measured quantities outside tolerance:"),
                    Markup("").join(Markup("<li>%s</li>") % escape(i) for i in issues))
                picking.message_post(body=body)
