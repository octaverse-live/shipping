# Copyright 2026 Octaverse
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
{
    "name": "Dual Units and Offcuts",
    "summary": "Second unit of measure with fixed, catch weight or size-based ratios, sized lots, cutting orders with offcuts, and sales and purchases in two units.",
    "version": "20.0.1.0.0",
    "category": "Inventory/Inventory",
    "author": "Octaverse",
    "license": "LGPL-3",
    "depends": ["sale_stock", "purchase_stock", "mail"],
    "data": [
        "security/ir.access.csv",
        "views/uom_product_template_views.xml",
        "views/lot_stock_lot_views.xml",
        "views/lot_stock_move_line_views.xml",
        "views/lot_stock_quant_views.xml",
        "views/lot_product_template_views.xml",
        "data/cut_stock_cutting_data.xml",
        "views/cut_stock_cutting_order_views.xml",
        "views/sale_sale_order_views.xml",
        "views/pur_purchase_order_views.xml",
    ],
    "images": [
        "static/description/banner.png",
        "static/description/main_screenshot.png",
        "static/description/screenshot_1.png",
        "static/description/screenshot_2.png",
        "static/description/screenshot_3.png",
        "static/description/screenshot_4.png",
        "static/description/screenshot_5.png",
    ],
    "installable": True,
    "application": True,
}
