from odoo import api, fields, models
from odoo.exceptions import ValidationError

DIM_MODES = [
    ("none", "Single unit"),
    ("fixed", "Fixed second unit"),
    ("catch_weight", "Catch weight (ratio varies by lot)"),
    ("dimensional", "Pieces with dimensions (sheets, bars, rolls)"),
]


class ProductTemplate(models.Model):
    _inherit = "product.template"

    dim_mode = fields.Selection(DIM_MODES, string="Second Unit Mode", default="none", required=True)
    dim_secondary_uom_id = fields.Many2one(
        "uom.uom", string="Second Unit",
        help="The other unit you count this product in, e.g. m² for steel bought in kg.")
    dim_factor = fields.Float(
        string="Second Units per Stock Unit", digits=(16, 6), default=1.0,
        help="Nominal ratio. For catch weight and dimensional products the "
             "real ratio of each lot replaces it once known.")
    dim_shape = fields.Selection([
        ("sheet", "Sheet / plate"),
        ("bar", "Bar / tube / profile"),
        ("roll", "Roll / coil"),
    ], string="Shape", default="sheet")
    dim_thickness = fields.Float(string="Thickness (mm)", digits=(16, 2))
    dim_density = fields.Float(
        string="Density (kg/m³)", digits=(16, 3),
        help="Steel 7850, aluminium 2700, stainless 8000.")
    dim_linear_density = fields.Float(string="Weight per Metre (kg/m)", digits=(16, 4))
    dim_default_length = fields.Float(string="Standard Length (mm)", digits=(16, 0))
    dim_default_width = fields.Float(string="Standard Width (mm)", digits=(16, 0))
    dim_min_remnant_length = fields.Float(
        string="Keep Offcuts Longer Than (mm)", digits=(16, 0), default=300.0,
        help="Smaller offcuts are scrapped.")
    dim_min_remnant_width = fields.Float(string="Keep Offcuts Wider Than (mm)", digits=(16, 0), default=200.0)
    dim_kerf = fields.Float(string="Saw / Cut Width (mm)", default=3.0, digits=(16, 1))
    dim_price_basis = fields.Selection([
        ("stock", "Per stock unit"),
        ("secondary", "Per second unit"),
    ], string="Price Per", default="stock", required=True)
    dim_invoice_basis = fields.Selection([
        ("ordered", "Nominal ratio"),
        ("actual", "Actual measured quantity"),
    ], string="Invoice On", default="actual", required=True,
        help="Actual: invoices use the real measured second quantity shipped (catch weight).")
    dim_tolerance = fields.Float(
        string="Weight Tolerance (%)", default=10.0,
        help="Warn when a measured ratio differs from nominal by more than this.")

    @api.constrains("dim_mode", "dim_secondary_uom_id", "dim_factor")
    def _check_dim_config(self):
        for template in self:
            if template.dim_mode == "none":
                continue
            if not template.dim_secondary_uom_id:
                raise ValidationError(self.env._("%s: choose a second unit.", template.display_name))
            if template.dim_factor <= 0:
                raise ValidationError(self.env._("%s: the ratio must be positive.", template.display_name))
            if template.dim_secondary_uom_id._dim_is_related(template.uom_id) and template.dim_mode == "fixed":
                # a related unit is a plain Odoo packaging/UoM, not a second unit
                raise ValidationError(self.env._(
                    "%s: use a second unit unrelated to the stock unit (e.g. m² for kg). "
                    "For related units use Odoo's units and packagings.", template.display_name))

    @api.onchange("dim_mode", "dim_shape", "dim_thickness", "dim_density", "dim_linear_density",
                  "dim_default_length", "dim_default_width")
    def _onchange_dim_nominal(self):
        for template in self:
            if template.dim_mode == "dimensional":
                ratio = template._dim_ratio_from_dims(
                    template.dim_default_length or 1000.0, template.dim_default_width or 1000.0,
                    template.dim_thickness)
                if ratio:
                    template.dim_factor = ratio

    # ------------------------------------------------------------------
    # Geometry
    # ------------------------------------------------------------------
    def _dim_measures(self, length, width=0.0, thickness=None):
        """Measures of one piece: dict with area (m²), length (m), weight (kg)."""
        self.ensure_one()
        thickness = self.dim_thickness if thickness is None else thickness
        length_m = (length or 0.0) / 1000.0
        width_m = (width or 0.0) / 1000.0
        if self.dim_shape == "bar":
            area = 0.0
            weight = length_m * (self.dim_linear_density or 0.0)
        else:
            area = length_m * width_m
            weight = area * (thickness or 0.0) / 1000.0 * (self.dim_density or 0.0)
        return {"area": area, "length": length_m, "weight": weight}

    def _dim_secondary_from_measures(self, measures):
        """Second-unit quantity of a piece (m² or m, converted to the second unit)."""
        self.ensure_one()
        env = self.env
        sec = self.dim_secondary_uom_id
        area_uom = env.ref("uom.product_uom_square_meter", raise_if_not_found=False)
        meter = env.ref("uom.product_uom_meter", raise_if_not_found=False)
        kg = env.ref("uom.product_uom_kgm", raise_if_not_found=False)
        if area_uom and sec._dim_is_related(area_uom):
            return area_uom._dim_convert(measures["area"], sec)
        if meter and sec._dim_is_related(meter):
            return meter._dim_convert(measures["length"], sec)
        if kg and sec._dim_is_related(kg):
            return kg._dim_convert(measures["weight"], sec)
        return 1.0  # counted in pieces

    def _dim_primary_from_measures(self, measures):
        """Stock-unit quantity of a piece: its weight for weight-based stock, else 1 piece."""
        self.ensure_one()
        kg = self.env.ref("uom.product_uom_kgm", raise_if_not_found=False)
        if kg and self.uom_id._dim_is_related(kg):
            return kg._dim_convert(measures["weight"], self.uom_id)
        area_uom = self.env.ref("uom.product_uom_square_meter", raise_if_not_found=False)
        if area_uom and self.uom_id._dim_is_related(area_uom):
            return area_uom._dim_convert(measures["area"], self.uom_id)
        meter = self.env.ref("uom.product_uom_meter", raise_if_not_found=False)
        if meter and self.uom_id._dim_is_related(meter):
            return meter._dim_convert(measures["length"], self.uom_id)
        return 1.0

    def _dim_ratio_from_dims(self, length, width=0.0, thickness=None, weight=None):
        """Second units per stock unit for a piece of the given size."""
        self.ensure_one()
        measures = self._dim_measures(length, width, thickness)
        if weight:
            measures["weight"] = weight
        primary = self._dim_primary_from_measures(measures)
        secondary = self._dim_secondary_from_measures(measures)
        return secondary / primary if primary else 0.0

    # ------------------------------------------------------------------
    # Conversions
    # ------------------------------------------------------------------
    def _dim_ratio(self, lot=None):
        self.ensure_one()
        ratio = lot and "dim_ratio" in lot._fields and lot.dim_ratio
        return ratio or self.dim_factor or 1.0

    def _dim_to_secondary(self, qty, uom=None, lot=None):
        """Stock quantity (in ``uom``, default stock unit) to second-unit quantity."""
        self.ensure_one()
        if self.dim_mode == "none":
            return 0.0
        if uom and uom != self.uom_id:
            qty = uom._dim_convert(qty, self.uom_id)
        return qty * self._dim_ratio(lot)

    def _dim_to_primary(self, secondary_qty, uom=None, lot=None):
        """Second-unit quantity to stock quantity (in ``uom``, default stock unit)."""
        self.ensure_one()
        if self.dim_mode == "none":
            return 0.0
        qty = secondary_qty / self._dim_ratio(lot)
        if uom and uom != self.uom_id:
            qty = self.uom_id._dim_convert(qty, uom)
        return qty


class ProductProduct(models.Model):
    _inherit = "product.product"

    def _dim_to_secondary(self, qty, uom=None, lot=None):
        return self.product_tmpl_id._dim_to_secondary(qty, uom=uom, lot=lot)

    def _dim_to_primary(self, secondary_qty, uom=None, lot=None):
        return self.product_tmpl_id._dim_to_primary(secondary_qty, uom=uom, lot=lot)

    def _dim_measures(self, length, width=0.0, thickness=None):
        return self.product_tmpl_id._dim_measures(length, width, thickness)

    def _dim_ratio_from_dims(self, length, width=0.0, thickness=None, weight=None):
        return self.product_tmpl_id._dim_ratio_from_dims(length, width, thickness, weight)
