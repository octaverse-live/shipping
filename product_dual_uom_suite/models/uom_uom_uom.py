from odoo import models
from odoo.exceptions import UserError


class UomUom(models.Model):
    _inherit = "uom.uom"

    def _dim_is_related(self, other):
        """True when both units share a reference unit (e.g. g and kg)."""
        self.ensure_one()
        return bool(other) and (self == other or self._has_common_reference(other))

    def _dim_convert(self, qty, to_unit, raise_if_failure=True):
        """Convert only between related units.

        Odoo converts any two units by their factors; this guard stops kg
        silently becoming m².
        """
        self.ensure_one()
        if not to_unit or self == to_unit:
            return qty
        if not self._dim_is_related(to_unit):
            if raise_if_failure:
                raise UserError(self.env._(
                    "%(a)s and %(b)s are not related units.", a=self.name, b=to_unit.name))
            return None
        return self._compute_quantity(qty, to_unit, round=False)
