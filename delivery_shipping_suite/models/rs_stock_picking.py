from odoo import api, fields, models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    rs_profile_id = fields.Many2one(
        "delivery.rate.shop.profile", string="Rate Shopping Profile",
        compute="_compute_rs_profile_id", store=True, readonly=False,
    )
    rs_quote_ids = fields.One2many("delivery.rate.quote", "picking_id", string="Shipping Rates")
    rs_selected_quote_id = fields.Many2one(
        "delivery.rate.quote", string="Chosen Rate", copy=False, readonly=True)
    rs_can_shop = fields.Boolean(compute="_compute_rs_can_shop")

    @api.depends("picking_type_id", "company_id", "sale_id.rs_profile_id")
    def _compute_rs_profile_id(self):
        for picking in self:
            picking.rs_profile_id = (
                picking.sale_id.rs_profile_id
                or picking.picking_type_id.warehouse_id.rs_profile_id
                or picking.company_id.rs_default_profile_id)

    @api.depends("picking_type_id", "state", "rs_profile_id")
    def _compute_rs_can_shop(self):
        for picking in self:
            warehouse = picking.picking_type_id.warehouse_id
            is_pack = bool(warehouse) and picking.picking_type_id == warehouse.pack_type_id
            picking.rs_can_shop = bool(
                picking.rs_profile_id
                and picking.state not in ("done", "cancel")
                and (picking.picking_type_code == "outgoing" or is_pack))

    def _rs_effective_quote(self):
        """Chosen rate for this transfer or for an earlier step of the same flow."""
        self.ensure_one()
        if self.rs_selected_quote_id:
            return self.rs_selected_quote_id
        seen = self.env["stock.picking"]
        todo = self.move_ids.move_orig_ids.picking_id
        while todo:
            picking = todo[0]
            todo -= picking
            if picking in seen:
                continue
            seen |= picking
            if picking.rs_selected_quote_id:
                return picking.rs_selected_quote_id
            todo |= picking.move_ids.move_orig_ids.picking_id
        sale_quote = self.sale_id.rs_selected_quote_id
        if sale_quote and sale_quote.carrier_id == self.carrier_id:
            return sale_quote
        return self.env["delivery.rate.quote"]

    def _rs_shop(self):
        self.ensure_one()
        profile = self.rs_profile_id
        if not profile or not profile.carrier_ids:
            raise UserError(self.env._("Set a rate shopping profile with carriers first."))
        self.rs_quote_ids.filtered(lambda q: not q.is_selected).unlink()
        carriers = profile.carrier_ids
        if self.partner_id:
            carriers = carriers.filtered(lambda c: c._match_address(self.partner_id))
        if not carriers:
            raise UserError(self.env._("None of the profile's carriers can ship to this address."))
        deadline = self.sale_id._rs_deadline() if self.sale_id else None
        if not deadline and self.date_deadline:
            deadline = fields.Date.to_date(self.date_deadline)
        return self.env["delivery.rate.quote"]._rs_run(
            profile, carriers, picking=self, deadline=deadline)

    def action_rs_shop(self):
        self.ensure_one()
        quotes = self._rs_shop()
        return quotes._rs_action_list(self.env._("Shipping rates for %s", self.name))

    def action_rs_shop_and_pick_best(self):
        """List action: shop rates and apply the recommended one for each transfer."""
        done = self.env["stock.picking"]
        for picking in self.filtered("rs_can_shop"):
            best = picking._rs_shop().filtered("is_recommended")[:1]
            if best:
                picking._rs_apply_quote(best)
                done |= picking
        return {
            "type": "ir.actions.client", "tag": "display_notification",
            "params": {
                "type": "success" if done else "warning",
                "message": self.env._("Rate chosen for %(done)s of %(total)s transfers.",
                                      done=len(done), total=len(self)),
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    def _rs_apply_quote(self, quote):
        self.ensure_one()
        (self.rs_quote_ids - quote).write({"is_selected": False})
        quote.is_selected = True
        self.write({"rs_selected_quote_id": quote.id, "carrier_id": quote.carrier_id.id})
        later = self.move_ids.move_dest_ids.picking_id.filtered(lambda p: p.state not in ("done", "cancel"))
        if later:
            later.carrier_id = quote.carrier_id
        self.message_post(body=self.env._(
            "Shipping rate chosen: %(rate)s, %(cost)s.",
            rate=quote.display_name, cost=quote.currency_id.format(quote.cost)))
        return True

    def _rs_auto_select(self):
        for picking in self:
            profile = picking.rs_profile_id
            if (picking.picking_type_code != "outgoing" or not profile
                    or not profile.auto_select_on_ship or not profile.carrier_ids
                    or picking.carrier_tracking_ref or picking._rs_effective_quote()):
                continue
            try:
                best = picking._rs_shop().filtered("is_recommended")[:1]
            except UserError:
                continue
            if best:
                picking._rs_apply_quote(best)

    def _send_confirmation_email(self):
        self._rs_auto_select()
        return super()._send_confirmation_email()
