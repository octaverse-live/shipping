"""Add carrier billing options to EasyPost shipments.

EasypostRequest is a plain Python helper (not an Odoo model), so the payment
options are added by wrapping its ``_options`` method once. The wrapper only
acts when the carrier's context carries ``rs_payment``, which only this
module's flows set, so other databases on the same server are not affected.
"""
from odoo.addons.delivery_easypost.models.easypost_request import EasypostRequest

if not getattr(EasypostRequest, "_rs_payment_patched", False):
    _original_options = EasypostRequest._options

    def _options(self, shipment_id, carrier):
        options = _original_options(self, shipment_id, carrier)
        payment = carrier.env.context.get("rs_payment")
        if payment:
            for key, value in payment.items():
                if value:
                    options["order[shipments][%d][options][payment][%s]" % (shipment_id, key)] = value
        return options

    EasypostRequest._options = _options
    EasypostRequest._rs_payment_patched = True
