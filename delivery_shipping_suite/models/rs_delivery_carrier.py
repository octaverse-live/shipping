import logging

from odoo import fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class DeliveryCarrier(models.Model):
    _inherit = "delivery.carrier"

    rs_transit_days = fields.Integer(
        string="Typical Days in Transit",
        help="Used for rate shopping when the carrier does not return a delivery estimate.",
    )

    # ------------------------------------------------------------------
    # Rate shopping API
    # ------------------------------------------------------------------
    def _rs_get_rates(self, order=None, picking=None):
        """Return a list of quote values for this delivery method.

        Each dict holds: carrier_id, service_code, service_name, cost,
        currency_id, transit_days, delivery_date, state, error_message,
        warning_message.

        Connector modules add a ``_rs_<delivery_type>_get_rates`` method
        to return one entry per carrier service.
        """
        self.ensure_one()
        try:
            hook = getattr(self, "_rs_%s_get_rates" % self.delivery_type, None)
            if hook:
                return hook(order=order, picking=picking)
            return self._rs_generic_rates(order=order, picking=picking)
        except UserError as error:
            return [self._rs_error_vals(str(error.args[0] if error.args else error), order, picking)]
        except Exception as error:  # noqa: BLE001 - a carrier must never block the others
            _logger.exception("Rate shopping failed for carrier %s", self.display_name)
            return [self._rs_error_vals(str(error), order, picking)]

    def _rs_error_vals(self, message, order=None, picking=None):
        currency = (order or picking.sale_id).currency_id if (order or (picking and picking.sale_id)) \
            else (picking.company_id.currency_id if picking else self.env.company.currency_id)
        return {
            "carrier_id": self.id, "service_name": False, "cost": 0.0,
            "currency_id": currency.id, "state": "error", "error_message": message,
        }

    def _rs_generic_rates(self, order=None, picking=None):
        """Use the standard ``rate_shipment`` API (one rate per method)."""
        sale = order or (picking and picking.sale_id)
        if not sale:
            return [self._rs_error_vals(
                self.env._("This delivery method can only be rated for transfers linked to a sales order."),
                order, picking)]
        carrier = self.with_context(rs_picking_id=picking.id if picking else False)
        res = carrier.rate_shipment(sale)
        if not res.get("success"):
            return [self._rs_error_vals(res.get("error_message") or self.env._("No rate returned."), sale)]
        return [{
            "carrier_id": self.id,
            "service_code": False,
            "service_name": False,
            "cost": res.get("carrier_price", res.get("price", 0.0)),
            "currency_id": sale.currency_id.id,
            "transit_days": self.rs_transit_days,
            "state": "valid",
            "warning_message": res.get("warning_message") or False,
        }]

    def _get_packages_from_order(self, order, default_package_type):
        picking_id = self.env.context.get("rs_picking_id")
        if picking_id:
            picking = self.env["stock.picking"].browse(picking_id)
            return self._get_packages_from_picking(picking, default_package_type)
        return super()._get_packages_from_order(order, default_package_type)
