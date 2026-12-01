from odoo import fields, models


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    mws_sourcing_enabled = fields.Boolean(
        string="Can Source Orders", default=True,
        help="Uncheck to never ship order lines from this warehouse "
             "unless it is the order's own warehouse.",
    )
    mws_priority = fields.Integer(
        string="Sourcing Priority", default=10,
        help="Lower numbers are tried first.",
    )
    mws_alternative_ids = fields.Many2many(
        "stock.warehouse", "stock_warehouse_mws_alternative_rel",
        "warehouse_id", "alternative_id",
        string="Alternative Warehouses",
        domain="[('id', '!=', id), ('company_id', '=', company_id)]",
        help="Warehouses that may ship lines of orders placed on this "
             "warehouse. Leave empty to allow every warehouse of the company.",
    )
    mws_country_ids = fields.Many2many(
        "res.country", "stock_warehouse_mws_country_rel",
        string="Serves Countries",
        help="Only ship to these countries from this warehouse. Empty: anywhere.",
    )
    mws_state_ids = fields.Many2many(
        "res.country.state", "stock_warehouse_mws_state_rel",
        string="Serves States",
        help="Only ship to these states/regions. Empty: the whole country.",
    )

    def _mws_serves(self, partner):
        """Return True when this warehouse may ship to ``partner``."""
        self.ensure_one()
        if self.mws_country_ids and partner.country_id not in self.mws_country_ids:
            return False
        if self.mws_state_ids and partner.state_id and partner.state_id not in self.mws_state_ids:
            return False
        return True

    def _mws_distance_rank(self, partner):
        """Cheap proximity rank: same state 0, same country 1, other 2."""
        self.ensure_one()
        address = self.partner_id
        if partner.state_id and address.state_id == partner.state_id:
            return 0
        if partner.country_id and address.country_id == partner.country_id:
            return 1
        return 2

    def _mws_public_place(self):
        """Where the parcel leaves from, as shown to customers."""
        self.ensure_one()
        address = self.partner_id
        parts = [p for p in (address.city, address.country_id.name) if p]
        return ", ".join(parts) if parts else self.name
