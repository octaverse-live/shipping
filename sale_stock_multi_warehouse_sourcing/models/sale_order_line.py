from odoo import api, fields, models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    mws_sourcing_ids = fields.One2many(
        "sale.order.line.sourcing", "order_line_id", string="Warehouse Split")
    mws_sourcing_summary = fields.Char(
        string="Ships From", compute="_compute_mws_sourcing_summary")

    @api.depends("mws_sourcing_ids.warehouse_id", "mws_sourcing_ids.product_uom_qty", "warehouse_id")
    def _compute_mws_sourcing_summary(self):
        for line in self:
            parts = [
                "%s: %s" % (src.warehouse_id.code or src.warehouse_id.name,
                            ("%.2f" % src.product_uom_qty).rstrip("0").rstrip("."))
                for src in line.mws_sourcing_ids if src.product_uom_qty > 0
            ]
            line.mws_sourcing_summary = ", ".join(parts) or (
                line.warehouse_id.code if line._mws_is_sourceable() else False)

    def _mws_is_sourceable(self):
        self.ensure_one()
        return bool(
            not self.display_type
            and self.product_id
            and self.product_id.type == "consu"
            and self.product_id.is_storable
            and not self.route_ids
            and not getattr(self, "is_delivery", False)
        )

    def action_mws_open_sourcing(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Warehouse Split"),
            "res_model": "sale.order.line",
            "res_id": self.id,
            "view_mode": "form",
            "views": [(self.env.ref(
                "sale_stock_multi_warehouse_sourcing.view_order_line_mws_form").id, "form")],
            "target": "new",
        }

    # ------------------------------------------------------------------
    # Procurement
    # ------------------------------------------------------------------
    def _create_procurements(self, product_qty, procurement_uom, values):
        self.ensure_one()
        if (self.env.context.get("mws_skip") or not self.order_id._mws_is_active()
                or not self._mws_is_sourceable()):
            return super()._create_procurements(product_qty, procurement_uom, values)
        procurements = []
        for warehouse, qty in self._mws_split_procurement(product_qty, procurement_uom):
            wh_values = dict(values, warehouse_id=warehouse,
                             company_id=warehouse.company_id or values.get("company_id"))
            procurements += super()._create_procurements(qty, procurement_uom, wh_values)
        return procurements

    def _mws_split_procurement(self, product_qty, procurement_uom):
        """Return [(warehouse, qty in procurement_uom)] for a procurement."""
        self.ensure_one()
        line_uom = self.product_uom_id
        qty = procurement_uom._compute_quantity(product_qty, line_uom)
        result = []
        if line_uom.compare(qty, 0.0) > 0:
            pending_total = sum(
                s.product_uom_qty - s.procured_qty for s in self.mws_sourcing_ids)
            missing = qty - pending_total
            if line_uom.compare(missing, 0.0) > 0:
                allocation = self.order_id._mws_allocate({self: missing})
                for warehouse, part in allocation.get(self, []):
                    existing = self.mws_sourcing_ids.filtered(lambda s: s.warehouse_id == warehouse)[:1]
                    if existing:
                        existing.product_uom_qty += part
                    else:
                        self.env["sale.order.line.sourcing"].create({
                            "order_line_id": self.id, "warehouse_id": warehouse.id,
                            "product_uom_qty": part, "origin": "auto",
                        })
            for src in self.mws_sourcing_ids:
                if line_uom.compare(qty, 0.0) <= 0:
                    break
                pending = src.product_uom_qty - src.procured_qty
                part = min(pending, qty)
                if line_uom.compare(part, 0.0) > 0:
                    src.procured_qty += part
                    qty -= part
                    result.append((src.warehouse_id, line_uom._compute_quantity(part, procurement_uom)))
        elif line_uom.compare(qty, 0.0) < 0:
            need = -qty
            open_moves = self.move_ids.filtered(lambda m: m.state not in ("done", "cancel"))
            for src in self.mws_sourcing_ids.sorted("id", reverse=True):
                if line_uom.compare(need, 0.0) <= 0:
                    break
                undone = sum(
                    m.uom_id._compute_quantity(m.product_uom_qty, line_uom)
                    for m in open_moves if m.warehouse_id == src.warehouse_id
                    and m.location_dest_id.usage == "customer")
                part = min(need, src.procured_qty, undone)
                if line_uom.compare(part, 0.0) > 0:
                    src.procured_qty -= part
                    src.product_uom_qty -= part
                    need -= part
                    result.append((src.warehouse_id, -line_uom._compute_quantity(part, procurement_uom)))
            if line_uom.compare(need, 0.0) > 0:
                result.append((self.warehouse_id, -line_uom._compute_quantity(need, procurement_uom)))
        return result
