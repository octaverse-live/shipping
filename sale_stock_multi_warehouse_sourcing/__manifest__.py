# Copyright 2026 Octaverse
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
{
    "name": "Multi-Warehouse Sourcing",
    "summary": "Split and ship one sales order from several warehouses, "
               "automatically or by hand, and tell the customer up front.",
    "version": "20.0.1.0.0",
    "category": "Inventory/Inventory",
    "author": "Octaverse",
    "license": "LGPL-3",
    "depends": ["sale_stock"],
    "data": [
        "security/ir.access.csv",
        "views/stock_warehouse_views.xml",
        "views/res_config_settings_views.xml",
        "views/sale_order_views.xml",
        "report/sale_report_templates.xml",
        "views/sourcing_report_views.xml",
    ],
    "images": [
        "static/description/banner.png",
        "static/description/main_screenshot.png",
        "static/description/screenshot_1.png",
        "static/description/screenshot_2.png",
        "static/description/screenshot_3.png",
        "static/description/screenshot_4.png",
        "static/description/screenshot_5.png",
        "static/description/screenshot_6.png",
    ],
    "installable": True,
    "application": True,
}
