from collections import defaultdict

from odoo import api, fields, models

from .res_company import SOURCING_STRATEGIES


class SaleOrder(models.Model):
    _inherit = "sale.order"

    mws_feature_enabled = fields.Boolean(related="company_id.mws_enabled")
    mws_allow_split = fields.Boolean(
        string="Allow Multi-Warehouse Shipping",
        compute="_compute_mws_defaults", store=True, readonly=False,
        help="Let this order ship from more than one warehouse.",
    )
    mws_strategy = fields.Selection(
        SOURCING_STRATEGIES, string="Sourcing Strategy",
        compute="_compute_mws_strategy", store=True, readonly=False,
    )
    mws_sourcing_ids = fields.One2many(
        "sale.order.line.sourcing", "order_id", string="Warehouse Split")
    mws_shipment_count = fields.Integer(
        string="Planned Shipments", compute="_compute_mws_shipment_plan", store=True)
    mws_shipment_plan = fields.Text(
        string="Shipment Plan", compute="_compute_mws_shipment_plan")

    @api.depends("company_id")
    def _compute_mws_defaults(self):
        for order in self:
            order.mws_allow_split = order.company_id.mws_enabled

    @api.depends("company_id")
    def _compute_mws_strategy(self):
        for order in self:
            order.mws_strategy = order.company_id.mws_strategy or "fewest_shipments"

    @api.depends("mws_sourcing_ids.warehouse_id", "mws_sourcing_ids.product_uom_qty",
                 "order_line.product_uom_qty", "order_line.warehouse_id", "warehouse_id")
    def _compute_mws_shipment_plan(self):
        for order in self:
            plan = order._mws_get_plan()
            order.mws_shipment_count = len(plan)
            if len(plan) <= 1:
                order.mws_shipment_plan = (
                    self.env._("This order ships in one shipment.") if plan else False)
                continue
            parts = []
            for index, (warehouse, qty) in enumerate(plan.items(), start=1):
                parts.append(self.env._(
                    "Shipment %(index)s of %(count)s: %(qty)s item(s) from %(place)s",
                    index=index, count=len(plan), qty=_fmt_qty(qty),
                    place=warehouse._mws_public_place(),
                ))
            order.mws_shipment_plan = "\n".join(
                [self.env._("This order ships in %s separate shipments.", len(plan))] + parts)

    # ------------------------------------------------------------------
    # Plan helpers
    # ------------------------------------------------------------------
    def _mws_is_active(self):
        self.ensure_one()
        return bool(self.company_id.mws_enabled and self.mws_allow_split)

    def _mws_get_plan(self):
        """Return {warehouse: total qty} as planned for this order.

        Lines that are not split stay with the order's own warehouse."""
        self.ensure_one()
        plan = defaultdict(float)
        for line in self.order_line.filtered(lambda l: l._mws_is_sourceable()):
            split = sum(line.mws_sourcing_ids.mapped("product_uom_qty"))
            for src in line.mws_sourcing_ids:
                if src.product_uom_qty > 0:
                    plan[src.warehouse_id] += src.product_uom_qty
            rest = line.product_uom_qty - split
            if rest > 0 and line.warehouse_id:
                plan[line.warehouse_id] += rest
        return dict(plan)

    def _mws_candidate_warehouses(self):
        self.ensure_one()
        main = self.warehouse_id
        if main.mws_alternative_ids:
            warehouses = main | main.mws_alternative_ids
        else:
            warehouses = self.env["stock.warehouse"].search(
                [("company_id", "=", self.company_id.id)])
        partner = self.partner_shipping_id
        warehouses = warehouses.filtered(
            lambda w: w == main or (w.mws_sourcing_enabled and w._mws_serves(partner)))
        strategy = self.mws_strategy or "fewest_shipments"
        if strategy == "nearest":
            key = lambda w: (w._mws_distance_rank(partner), w != main, w.mws_priority, w.id)
        elif strategy == "priority":
            key = lambda w: (w.mws_priority, w != main, w.id)
        else:
            key = lambda w: (w != main, w.mws_priority, w.id)
        return warehouses.sorted(key=key)

    def _mws_allocate(self, needs):
        """Decide where to ship ``needs``.

        :param needs: dict {sale.order.line: qty in the line's unit}
        :return: dict {sale.order.line: [(warehouse, qty in line unit), ...]}
        """
        self.ensure_one()
        warehouses = self._mws_candidate_warehouses()
        main = self.warehouse_id
        strategy = self.mws_strategy or "fewest_shipments"

        free_cache = {}
        # stock already promised to this order's not-yet-released split lines
        promised = defaultdict(float)
        for src in self.mws_sourcing_ids:
            pending = src.product_uom_qty - src.procured_qty
            if pending > 0:
                promised[(src.warehouse_id.id, src.product_id.id)] += \
                    src.product_uom_id._compute_quantity(pending, src.product_id.uom_id)

        def free(warehouse, product):
            key = (warehouse.id, product.id)
            if key not in free_cache:
                qty = product.with_context(warehouse_id=warehouse.id).free_qty
                free_cache[key] = max(qty - promised[key], 0.0)
            return free_cache[key]

        remaining = {}
        for line, qty in needs.items():
            if qty > 0:
                remaining[line] = line.product_uom_id._compute_quantity(qty, line.product_id.uom_id)
        result = defaultdict(lambda: defaultdict(float))

        def take(line, warehouse, qty):
            if qty <= 0:
                return
            result[line][warehouse] += qty
            remaining[line] -= qty
            free_cache[(warehouse.id, line.product_id.id)] -= qty

        def is_left(line):
            return not line.product_id.uom_id.is_zero(remaining[line])

        if strategy == "fewest_shipments":
            single = next((w for w in warehouses if all(
                free(w, l.product_id) >= remaining[l] - 1e-9 for l in remaining)), None)
            if single:
                for line in list(remaining):
                    take(line, single, remaining[line])
            else:
                while any(is_left(l) for l in remaining):
                    best, best_score = None, 0.0
                    for warehouse in warehouses:
                        score = sum(
                            min(remaining[l], free(warehouse, l.product_id)) * max(l.price_unit, 0.01)
                            for l in remaining if is_left(l))
                        if score > best_score + 1e-9:
                            best, best_score = warehouse, score
                    if not best:
                        break
                    for line in remaining:
                        if is_left(line):
                            take(line, best, min(remaining[line], free(best, line.product_id)))
                # keep each line in one warehouse when one of the chosen ones can hold it all
                chosen = [w for w in warehouses if any(w in parts for parts in result.values())]
                for line, parts in result.items():
                    if len(parts) < 2:
                        continue
                    total = sum(parts.values())
                    for warehouse in chosen:
                        room = free(warehouse, line.product_id) + parts.get(warehouse, 0.0)
                        if room >= total - 1e-9:
                            for other, qty in list(parts.items()):
                                if other != warehouse:
                                    free_cache[(other.id, line.product_id.id)] += qty
                                    del parts[other]
                            free_cache[(warehouse.id, line.product_id.id)] -= total - parts.get(warehouse, 0.0)
                            parts[warehouse] = total
                            break
        else:
            for line in remaining:
                ordered = warehouses
                if strategy == "most_stock":
                    ordered = warehouses.sorted(lambda w: (-free(w, line.product_id), w != main))
                for warehouse in ordered:
                    if not is_left(line):
                        break
                    take(line, warehouse, min(remaining[line], free(warehouse, line.product_id)))

        # whatever no warehouse can cover waits at the main warehouse
        for line in remaining:
            if is_left(line):
                result[line][main] += remaining[line]
                remaining[line] = 0.0

        # small parts are not worth a separate parcel
        threshold = self.company_id.mws_min_split_amount
        if threshold:
            for line, parts in result.items():
                unit_value = line.price_unit / (line.product_uom_id._compute_quantity(
                    1.0, line.product_id.uom_id) or 1.0)
                for warehouse in list(parts):
                    if warehouse != main and len(parts) > 1 and parts[warehouse] * unit_value < threshold:
                        parts[main] += parts.pop(warehouse)

        final = {}
        for line, parts in result.items():
            final[line] = [
                (warehouse, line.product_id.uom_id._compute_quantity(qty, line.product_uom_id))
                for warehouse, qty in parts.items() if qty > 0
            ]
        return final

    def _mws_fill_sourcing(self, reset_auto=False):
        """Make sure every sourceable line is fully split across warehouses."""
        Sourcing = self.env["sale.order.line.sourcing"]
        for order in self.filtered(lambda o: o._mws_is_active()):
            lines = order.order_line.filtered(lambda l: l._mws_is_sourceable())
            if reset_auto:
                order.mws_sourcing_ids.filtered(
                    lambda s: s.origin == "auto" and not s.procured_qty).unlink()
            needs = {}
            for line in lines:
                split = line.mws_sourcing_ids.sorted("id", reverse=True)
                total = sum(split.mapped("product_uom_qty"))
                excess = total - line.product_uom_qty
                for src in split:
                    if line.product_uom_id.compare(excess, 0.0) <= 0:
                        break
                    reducible = src.product_uom_qty - src.procured_qty
                    cut = min(excess, reducible)
                    if cut > 0:
                        src.product_uom_qty -= cut
                        excess -= cut
                missing = line.product_uom_qty - sum(line.mws_sourcing_ids.mapped("product_uom_qty"))
                if line.product_uom_id.compare(missing, 0.0) > 0:
                    needs[line] = missing
            if needs:
                allocation = order._mws_allocate(needs)
                vals = []
                for line, parts in allocation.items():
                    for warehouse, qty in parts:
                        existing = line.mws_sourcing_ids.filtered(
                            lambda s: s.warehouse_id == warehouse)[:1]
                        if existing:
                            existing.product_uom_qty += qty
                        else:
                            vals.append({
                                "order_line_id": line.id, "warehouse_id": warehouse.id,
                                "product_uom_qty": qty, "origin": "auto",
                            })
                Sourcing.create(vals)
            order.mws_sourcing_ids.filtered(
                lambda s: s.product_id.uom_id.is_zero(s.product_uom_qty) and not s.procured_qty).unlink()

    def action_mws_compute_sourcing(self):
        self._mws_fill_sourcing(reset_auto=True)
        return True

    def action_mws_reset_sourcing(self):
        self.mws_sourcing_ids.filtered(lambda s: not s.procured_qty).unlink()
        return True

    def action_confirm(self):
        self._mws_fill_sourcing()
        return super().action_confirm()


def _fmt_qty(qty):
    return ("%.2f" % qty).rstrip("0").rstrip(".")

