import base64
import csv
import io

from odoo import fields, models
from odoo.exceptions import UserError

TRACKING = ("tracking", "tracking number", "tracking_number", "tracking ref", "tracking no", "awb", "shipment")
AMOUNT = ("amount", "charge", "charges", "total", "net charge", "net amount", "cost")
DATE = ("date", "ship date", "shipment date")
DESC = ("description", "service", "reference", "notes")


class DeliveryCarrierBillImport(models.TransientModel):
    _name = "delivery.carrier.bill.import"
    _description = "Import Carrier Invoice"

    file = fields.Binary(required=True, string="CSV File")
    filename = fields.Char()
    carrier_id = fields.Many2one("delivery.carrier", string="Delivery Method")
    partner_id = fields.Many2one("res.partner", string="Carrier", required=True)
    name = fields.Char(string="Invoice Reference", required=True)
    date = fields.Date(default=fields.Date.context_today, required=True)

    def _column(self, header, names):
        for i, col in enumerate(header):
            if col.strip().lower() in names:
                return i
        return None

    def action_import(self):
        self.ensure_one()
        value = self.file
        raw = value.content if hasattr(value, "content") else base64.b64decode(value or b"")
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        dialect = csv.Sniffer().sniff(text.splitlines()[0], delimiters=",;\t") if text else csv.excel
        rows = list(csv.reader(io.StringIO(text), dialect))
        if len(rows) < 2:
            raise UserError(self.env._("The file has no lines."))
        header = rows[0]
        it, ia = self._column(header, TRACKING), self._column(header, AMOUNT)
        idt, ids = self._column(header, DATE), self._column(header, DESC)
        if it is None or ia is None:
            raise UserError(self.env._(
                "The file needs a tracking number column and an amount column. Found: %s", ", ".join(header)))
        lines = []
        for row in rows[1:]:
            if not row or not any(c.strip() for c in row):
                continue
            amount = row[ia].strip().replace("$", "").replace("€", "").replace(" ", "")
            if amount.count(",") == 1 and amount.count(".") == 0:
                amount = amount.replace(",", ".")
            amount = amount.replace(",", "")
            vals = {"tracking_ref": row[it].strip(), "amount": float(amount or 0.0)}
            if ids is not None and ids < len(row):
                vals["description"] = row[ids].strip()
            if idt is not None and idt < len(row) and row[idt].strip():
                try:
                    vals["ship_date"] = fields.Date.to_date(row[idt].strip())
                except ValueError:
                    pass
            lines.append((0, 0, vals))
        bill = self.env["delivery.carrier.bill"].create({
            "name": self.name, "carrier_id": self.carrier_id.id, "partner_id": self.partner_id.id,
            "date": self.date, "line_ids": lines,
        })
        bill.action_match()
        return {"type": "ir.actions.act_window", "res_model": "delivery.carrier.bill",
                "res_id": bill.id, "view_mode": "form"}
