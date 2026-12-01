from odoo import api, fields, models
from odoo.exceptions import UserError


class StockCuttingOrder(models.Model):
    _name = "stock.cutting.order"
    _description = "Cutting Order"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(default="New", readonly=True, copy=False, required=True)
    state = fields.Selection([
        ("draft", "Draft"), ("planned", "Planned"), ("done", "Done"), ("cancel", "Cancelled"),
    ], default="draft", required=True, tracking=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True)
    product_id = fields.Many2one(
        "product.product", required=True, domain="[('dim_mode', '=', 'dimensional')]",
        tracking=True)
    dim_shape = fields.Selection(related="product_id.dim_shape")
    uom_id = fields.Many2one(related="product_id.uom_id")
    location_id = fields.Many2one(
        "stock.location", required=True, domain="[('usage', '=', 'internal')]",
        default=lambda self: self.env["stock.warehouse"].search(
            [("company_id", "=", self.env.company.id)], limit=1).lot_stock_id)
    source_lot_id = fields.Many2one(
        "stock.lot", string="Cut From", domain="[('product_id', '=', product_id)]", tracking=True)
    source_length = fields.Float(related="source_lot_id.dim_length", string="Length (mm)")
    source_width = fields.Float(related="source_lot_id.dim_width", string="Width (mm)")
    source_qty = fields.Float(compute="_compute_source_qty", string="Stock Quantity", digits="Product Unit")
    planned_qty = fields.Float(digits="Product Unit", readonly=True, copy=False,
                               string="Quantity Cut")
    kerf = fields.Float(string="Saw Cut Width (mm)", digits=(16, 1), compute="_compute_kerf", store=True, readonly=False)
    cut_line_ids = fields.One2many("stock.cutting.line", "order_id", string="Pieces to Cut", copy=True)
    output_ids = fields.One2many("stock.cutting.output", "order_id", string="Result")
    scrap_qty = fields.Float(compute="_compute_totals", digits="Product Unit", string="Scrap")
    yield_percent = fields.Float(compute="_compute_totals", string="Yield (%)")
    move_ids = fields.One2many("stock.move", "cutting_order_id", string="Stock Moves")
    note = fields.Html()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("stock.cutting.order") or "New"
        return super().create(vals_list)

    @api.depends("product_id")
    def _compute_kerf(self):
        for order in self:
            order.kerf = order.product_id.dim_kerf

    @api.depends("source_lot_id", "location_id")
    def _compute_source_qty(self):
        for order in self:
            if order.source_lot_id and order.location_id:
                quants = self.env["stock.quant"].search([
                    ("lot_id", "=", order.source_lot_id.id),
                    ("location_id", "child_of", order.location_id.id)])
                order.source_qty = sum(quants.mapped("quantity"))
            else:
                order.source_qty = 0.0

    @api.depends("output_ids.quantity", "output_ids.kind", "planned_qty")
    def _compute_totals(self):
        for order in self:
            total = order.planned_qty
            kept = sum(order.output_ids.filtered(lambda o: o.kind != "scrap").mapped("quantity"))
            pieces = sum(order.output_ids.filtered(lambda o: o.kind == "piece").mapped("quantity"))
            order.scrap_qty = max(total - kept, 0.0) if order.output_ids else 0.0
            order.yield_percent = (pieces / total * 100.0) if total else 0.0

    def action_suggest_source(self):
        """Pick the smallest piece in stock that fits the biggest cut, offcuts first."""
        for order in self:
            if not order.cut_line_ids:
                raise UserError(self.env._("Add the pieces to cut first."))
            biggest = max(order.cut_line_ids, key=lambda c: (c.length * (c.width or 1)))
            lots = order.product_id.product_tmpl_id._dim_find_pieces(
                biggest.length, biggest.width, location=order.location_id)
            for lot in lots:
                order.source_lot_id = lot
                try:
                    order._plan_layout()
                    break
                except UserError:
                    continue
            else:
                raise UserError(self.env._("No piece in stock is big enough for these cuts."))
        return True

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _plan_layout(self):
        """Return (pieces, remnants, waste_note) as lists of (length, width)."""
        self.ensure_one()
        lot = self.source_lot_id
        if not lot or not lot.dim_length:
            raise UserError(self.env._("Choose a piece with a known size to cut from."))
        kerf = self.kerf or 0.0
        product = self.product_id
        pieces = []
        for cut in self.cut_line_ids:
            pieces += [(cut.length, cut.width, cut)] * int(cut.quantity)
        if not pieces:
            raise UserError(self.env._("Add the pieces to cut first."))
        if product.dim_shape == "bar":
            used = sum(p[0] for p in pieces) + kerf * len(pieces)
            if used - kerf > lot.dim_length + 1e-6:
                raise UserError(self.env._("The cuts (%(used)s mm) are longer than the bar (%(bar)s mm).",
                                           used=used, bar=lot.dim_length))
            rest = lot.dim_length - used
            remnants = [(rest, 0.0)] if rest > 0 else []
            return [(p[0], 0.0, p[2]) for p in pieces], remnants
        length, width = lot.dim_length, lot.dim_width
        placed, shelves = [], []  # shelf: [start, height, used_width]
        used_length = 0.0
        for plen, pwid, cut in sorted(pieces, key=lambda p: (-max(p[0], p[1]), -min(p[0], p[1]))):
            if pwid > width and plen <= width:
                plen, pwid = pwid, plen
            if pwid > width:
                raise UserError(self.env._("A %(l)s x %(w)s mm piece does not fit the %(W)s mm width.",
                                           l=plen, w=pwid, W=width))
            for shelf in shelves:
                if plen <= shelf[1] + 1e-6 and shelf[2] + pwid <= width + 1e-6:
                    shelf[2] += pwid + kerf
                    placed.append((plen, pwid, cut))
                    break
            else:
                if used_length + plen > length + 1e-6:
                    raise UserError(self.env._("The pieces do not fit on %s.", lot.display_name))
                shelves.append([used_length, plen, pwid + kerf])
                used_length += plen + kerf
                placed.append((plen, pwid, cut))
        remnants = []
        for start, height, used_w in shelves:
            rest_w = width - used_w
            if rest_w > 0:
                remnants.append((height, rest_w))
        end = length - used_length
        if end > 0:
            remnants.append((end, width))
        return placed, remnants

    def _keep_remnant(self, rem_length, rem_width):
        template = self.product_id.product_tmpl_id
        if self.product_id.dim_shape == "bar":
            return rem_length >= template.dim_min_remnant_length
        long_side, short_side = max(rem_length, rem_width), min(rem_length, rem_width)
        return long_side >= template.dim_min_remnant_length and short_side >= template.dim_min_remnant_width

    def action_plan(self):
        Output = self.env["stock.cutting.output"]
        for order in self:
            if not order.source_lot_id:
                order.action_suggest_source()
            placed, remnants = order._plan_layout()
            if order.source_qty <= 0:
                raise UserError(self.env._("%s is not in stock at this location.", order.source_lot_id.display_name))
            lot = order.source_lot_id
            source_measure = order._measure(lot.dim_length, lot.dim_width)
            order.output_ids.unlink()
            vals, index = [], 0
            for plen, pwid, cut in placed:
                index += 1
                vals.append({
                    "order_id": order.id, "kind": "piece", "length": plen, "width": pwid,
                    "cut_line_id": cut.id, "lot_name": "%s-%02d" % (lot.name, index),
                    "quantity": order.source_qty * order._measure(plen, pwid) / source_measure,
                })
            rem_index = 0
            for rlen, rwid in remnants:
                keep = order._keep_remnant(rlen, rwid)
                if keep:
                    rem_index += 1
                vals.append({
                    "order_id": order.id, "kind": "remnant" if keep else "scrap",
                    "length": rlen, "width": rwid,
                    "lot_name": "%s-R%d" % (lot.name, rem_index) if keep else False,
                    "quantity": order.source_qty * order._measure(rlen, rwid) / source_measure,
                })
            Output.create(vals)
            order.write({"state": "planned", "planned_qty": order.source_qty})
        return True

    def _measure(self, length, width):
        if self.product_id.dim_shape == "bar":
            return length or 0.0
        return (length or 0.0) * (width or 0.0)

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def action_done(self):
        cutting_location = self.env.ref("product_dual_uom_suite.location_cutting")
        for order in self:
            if order.state != "planned":
                order.action_plan()
            lot = order.source_lot_id
            product = order.product_id
            Move = self.env["stock.move"]
            if product.uom_id.compare(order.source_qty, order.planned_qty) != 0:
                raise UserError(self.env._(
                    "The stock of %s changed since the cuts were planned. Plan again.", lot.display_name))
            consume = Move.create({
                "product_id": product.id, "product_uom_qty": order.source_qty, "uom_id": product.uom_id.id,
                "location_id": order.location_id.id, "location_dest_id": cutting_location.id,
                "company_id": order.company_id.id, "cutting_order_id": order.id,
                "origin": order.name,
            })
            consume._action_confirm()
            consume.move_line_ids.unlink()
            self.env["stock.move.line"].create({
                "move_id": consume.id, "product_id": product.id, "lot_id": lot.id,
                "quantity": order.source_qty, "uom_id": product.uom_id.id,
                "location_id": order.location_id.id, "location_dest_id": cutting_location.id,
            })
            consume.picked = True
            consume._action_done()
            keep = order.output_ids.filtered(lambda o: o.kind != "scrap")
            if keep:
                new_lots = self.env["stock.lot"].create([{
                    "name": out.lot_name, "product_id": product.id, "company_id": order.company_id.id,
                    "dim_length": out.length, "dim_width": out.width,
                    "dim_thickness": lot.dim_thickness, "is_remnant": out.kind == "remnant",
                    "remnant_parent_id": lot.id,
                } for out in keep])
                produce = Move.create({
                    "product_id": product.id, "product_uom_qty": sum(keep.mapped("quantity")),
                    "uom_id": product.uom_id.id, "location_id": cutting_location.id,
                    "location_dest_id": order.location_id.id, "company_id": order.company_id.id,
                    "cutting_order_id": order.id, "origin": order.name,
                })
                produce._action_confirm()
                produce.move_line_ids.unlink()
                self.env["stock.move.line"].create([{
                    "move_id": produce.id, "product_id": product.id, "lot_id": new_lot.id,
                    "quantity": out.quantity, "uom_id": product.uom_id.id,
                    "location_id": cutting_location.id, "location_dest_id": order.location_id.id,
                } for out, new_lot in zip(keep, new_lots)])
                for out, new_lot in zip(keep, new_lots):
                    out.lot_id = new_lot
                produce.picked = True
                produce._action_done()
            order.state = "done"
            order.message_post(body=self.env._(
                "Cut %(lot)s into %(pieces)s piece(s) and %(rem)s offcut(s); scrap %(scrap).3f %(uom)s.",
                lot=lot.display_name,
                pieces=len(order.output_ids.filtered(lambda o: o.kind == "piece")),
                rem=len(order.output_ids.filtered(lambda o: o.kind == "remnant")),
                scrap=order.scrap_qty, uom=product.uom_id.name))
        return True

    def action_cancel(self):
        if any(order.state == "done" for order in self):
            raise UserError(self.env._("A done cutting order cannot be cancelled."))
        self.write({"state": "cancel"})

    def action_reset(self):
        self.filtered(lambda o: o.state in ("planned", "cancel")).write({"state": "draft"})
        self.output_ids.filtered(lambda o: not o.lot_id).unlink()


class StockCuttingLine(models.Model):
    _name = "stock.cutting.line"
    _description = "Cutting Order Piece"

    order_id = fields.Many2one("stock.cutting.order", required=True, ondelete="cascade")
    length = fields.Float(string="Length (mm)", required=True, digits=(16, 0))
    width = fields.Float(string="Width (mm)", digits=(16, 0))
    quantity = fields.Integer(default=1, required=True)
    reference = fields.Char(help="Customer reference or drawing number.")


class StockCuttingOutput(models.Model):
    _name = "stock.cutting.output"
    _description = "Cutting Order Result"
    _order = "kind, id"

    order_id = fields.Many2one("stock.cutting.order", required=True, ondelete="cascade")
    kind = fields.Selection([("piece", "Piece"), ("remnant", "Offcut"), ("scrap", "Scrap")], required=True)
    cut_line_id = fields.Many2one("stock.cutting.line")
    length = fields.Float(string="Length (mm)", digits=(16, 0))
    width = fields.Float(string="Width (mm)", digits=(16, 0))
    quantity = fields.Float(digits="Product Unit", help="Share of the source quantity, by area or length.")
    uom_id = fields.Many2one(related="order_id.uom_id")
    lot_name = fields.Char(string="New Lot")
    lot_id = fields.Many2one("stock.lot", readonly=True)


class StockMove(models.Model):
    _inherit = "stock.move"

    cutting_order_id = fields.Many2one("stock.cutting.order", index="btree_not_null", readonly=True)
