# Copyright 2026 Octaverse
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
{
    "name": "Shipping Suite",
    "summary": "Carrier rate shopping, recipient and third-party billing, shipping insurance and freight cost accounting, in one app.",
    "version": "20.0.1.0.0",
    "category": "Inventory/Delivery",
    "author": "Octaverse",
    "license": "LGPL-3",
    "depends": ["stock_delivery", "account"],
    "data": [
        "security/ir.access.csv",
        "data/rs_delivery_rate_shopping_data.xml",
        "views/rs_delivery_rate_quote_views.xml",
        "views/rs_delivery_rate_shop_profile_views.xml",
        "views/rs_delivery_carrier_views.xml",
        "views/rs_sale_order_views.xml",
        "views/rs_stock_picking_views.xml",
        "views/rs_stock_warehouse_views.xml",
        "views/rs_res_config_settings_views.xml",
        "views/tpb_delivery_billing_account_views.xml",
        "views/tpb_res_partner_views.xml",
        "views/tpb_sale_order_views.xml",
        "views/tpb_stock_picking_views.xml",
        "data/ins_delivery_insurance_data.xml",
        "views/ins_delivery_insurance_policy_views.xml",
        "views/ins_delivery_insurance_claim_views.xml",
        "views/ins_sale_order_views.xml",
        "views/ins_stock_picking_views.xml",
        "views/acc_freight_views.xml",
    ],
    "images": [
        "static/description/banner.png"
    ],
    "installable": True,
    "application": True,
}
