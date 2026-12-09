# Free Odoo 20 Shipping and Inventory Apps: Rate Shopping, Dual Units and Multi-Warehouse Sourcing

Free, open-source Odoo 20 modules by [Octaverse](https://octaverse.live) for shipping and inventory: carrier rate
shopping with third-party billing, shipping insurance and freight cost accounting; EasyPost rate shopping; a second
unit of measure with catch weight and offcuts; and shipping one sales order from several warehouses. Each app has a
step-by-step guide and a short video walkthrough. [See all three apps in 46 seconds](https://www.youtube.com/watch?v=gHAbsyvD7tA).

| App | Technical name | Editions | What it does | Step-by-step guide |
| --- | --- | --- | --- | --- |
| [Octaverse Shipping Suite](delivery_shipping_suite/) | `delivery_shipping_suite` | Community, Enterprise | Carrier rate shopping, recipient and third-party billing, shipping insurance and freight cost accounting, in one app. | [Rate shopping, third-party billing and real freight costs in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20) |
| [Octaverse EasyPost Rate Shopping](delivery_shipping_suite_easypost/) | `delivery_shipping_suite_easypost` | Enterprise | Every EasyPost service in one rate list, with the label bought for the service you chose. | [EasyPost rate shopping in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#easypost) |
| [Octaverse Dual Units and Offcuts](product_dual_uom_suite/) | `product_dual_uom_suite` | Community, Enterprise | A second unit with fixed, catch-weight or size-based ratios, sized lots, cutting orders with offcuts, and orders in two units. | [Dual units, catch weight and offcuts in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-dual-units-offcuts-odoo-20) |
| [Octaverse Multi-Warehouse Sourcing](sale_stock_multi_warehouse_sourcing/) | `sale_stock_multi_warehouse_sourcing` | Community, Enterprise | Split and ship one sales order from several warehouses, automatically or by hand, and tell the customer up front. | [Shipping one sales order from several warehouses in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-multi-warehouse-sourcing-odoo-20) |

## Installation

1. Clone the `20.0` branch and add the repository folder to your `addons_path`:
   ```bash
   git clone -b 20.0 https://github.com/octaverse-live/shipping.git
   ```
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Install the apps you need. The apps are independent, except EasyPost Rate Shopping, which installs itself when
   the Shipping Suite and Odoo's EasyPost connector (Enterprise) are both installed.

## Running the tests

```bash
odoo-bin -d <database> -i <module> --test-tags /<module> --stop-after-init
```

## Support

Open an issue in this repository, or use the contact button on the app's page in the Odoo Apps store.
More Odoo guides on the [Octaverse knowledge hub](https://octaverse.live/knowledge-hub/).

## License

LGPL-3.
