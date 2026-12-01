from odoo import fields, models
from odoo.exceptions import UserError

from odoo.addons.delivery_easypost.models.easypost_request import EasypostRequest


class DeliveryCarrier(models.Model):
    _inherit = "delivery.carrier"

    def _rs_easypost_request(self):
        self.ensure_one()
        key = self.sudo().easypost_production_api_key if self.prod_environment \
            else self.sudo().easypost_test_api_key
        return EasypostRequest(key, self.log_xml)

    def _rs_easypost_get_rates(self, order=None, picking=None):
        """One quote per EasyPost service returned for the shipment."""
        self.ensure_one()
        request = self._rs_easypost_request()
        if picking:
            target = picking.sale_id.currency_id or picking.company_id.currency_id
            company = picking.company_id
            shipper = picking.picking_type_id.warehouse_id.partner_id or company.partner_id
            response = request.rate_request(self, picking.partner_id, shipper, picking=picking)
        else:
            target = order.currency_id
            company = order.company_id
            response = request.rate_request(
                self, order.partner_shipping_id, order.warehouse_id.partner_id, order=order)
        rates = response.get("rates") or []
        if not rates:
            return [self._rs_error_vals(
                response.get("error_message") or self.env._("EasyPost returned no rates."),
                order, picking)]
        Currency = self.env["res.currency"].with_context(active_test=False)
        today = fields.Date.context_today(self)
        quotes = []
        for rate in rates:
            currency = Currency.search([("name", "=", rate.get("currency"))], limit=1) or target
            cost = currency._convert(float(rate.get("rate") or 0.0), target, company, today)
            date = rate.get("delivery_date")
            service = rate.get("service") or ""
            quotes.append({
                "carrier_id": self.id,
                "service_code": service,
                "service_name": "%s %s" % (rate.get("carrier") or self.easypost_delivery_type or "",
                                           service.replace("_", " ").title()),
                "cost": cost,
                "currency_id": target.id,
                "transit_days": rate.get("delivery_days") or rate.get("est_delivery_days") or 0,
                "delivery_date": fields.Date.to_date(date[:10]) if date else False,
                "state": "valid",
                "warning_message": response.get("warning_message") or False,
            })
        return quotes

    def _rs_easypost_service(self, code):
        self.ensure_one()
        Service = self.env["easypost.service"].sudo()
        service = Service.search([
            ("name", "=", code), ("easypost_carrier", "=", self.easypost_delivery_type)], limit=1)
        return service or Service.create({"name": code, "easypost_carrier": self.easypost_delivery_type})

    def _easypost_usd_insured_value(self, package_value, currency):
        ratio = self.env.context.get("rs_insurance_ratio")
        share = self.env.context.get("rs_insurance_share")
        if ratio is None and share is None:
            return super()._easypost_usd_insured_value(package_value, currency)
        usd = self.env.ref("base.USD")
        if ratio is not None:
            value, source = package_value * ratio, currency
        else:
            value = share
            source = self.env["res.currency"].browse(self.env.context.get("rs_insurance_currency")) or currency
        return source._convert(value, usd, self.env.company, fields.Date.context_today(self))

    def easypost_send_shipping(self, pickings):
        results = []
        for picking in pickings:
            results += self._rs_easypost_send_one(picking)
        return results

    def _rs_easypost_send_one(self, picking):
        self.ensure_one()
        context = {}
        # chosen service
        temporary = {}
        quote = picking._rs_effective_quote()
        if quote and quote.carrier_id == self and quote.service_code:
            service = self._rs_easypost_service(quote.service_code)
            if service != self.easypost_default_service_id:
                temporary["easypost_default_service_id"] = service.id
        # who pays
        payment = self.env.context.get("rs_payment", picking._shipping_payment_values())
        context["rs_payment"] = payment
        # declared value
        if picking.insurance_policy_id:
            declared = picking._insurance_declared_value()
            temporary["shipping_insurance"] = 100 if declared else 0
            if declared:
                packages = self._get_packages_from_picking(picking, self.easypost_default_package_type_id)
                total = sum(p.total_cost for p in packages)
                if total:
                    context["rs_insurance_ratio"] = declared / total
                else:
                    context["rs_insurance_share"] = declared / (len(packages) or 1)
                    context["rs_insurance_currency"] = picking.insurance_currency_id.id
        original = {name: self[name] for name in temporary}
        try:
            if temporary:
                self.sudo().write(temporary)
            return super(DeliveryCarrier, self.with_context(**context)).easypost_send_shipping(picking)
        finally:
            if temporary:
                self.sudo().write({
                    name: (value.id if isinstance(value, models.BaseModel) else value)
                    for name, value in original.items()})
