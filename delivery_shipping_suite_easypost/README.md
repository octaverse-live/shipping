<p align="center"><img src="static/description/banner.png" alt="Odoo EasyPost Rate Shopping: Every EasyPost Service in One Rate List (Odoo 20)" width="100%"></p>

# Odoo EasyPost Rate Shopping: Every EasyPost Service in One Rate List (Odoo 20)

Connects the Octaverse Shipping Suite to Odoo's EasyPost connector: one rate request returns every service on your EasyPost account, and the label is bought for the service you chose. It needs Odoo Enterprise, because Odoo's EasyPost connector is an Enterprise module.

Octaverse EasyPost Rate Shopping is a free, open-source module by [Octaverse](https://octaverse.live) for Odoo 20 Enterprise.

> **Step-by-step guide:** [EasyPost rate shopping in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#easypost), with screenshots and the Shipping Suite's 2:45 video walkthrough.

<p align="center"><a href="https://www.youtube.com/watch?v=T-qTJDQl1-U"><img src="static/description/video.jpg" alt="Odoo 20 EasyPost Rate Shopping video walkthrough (2:45)" width="70%"></a><br><em>Watch the 2:45 demo on YouTube</em></p>

## Features

- **One quote per service:** ground, 2-day, overnight and more, from every carrier on your EasyPost account, each
  as its own line in the rate list.
- **The right service on the label:** the chosen service is used when the label is bought; your delivery method's
  settings stay unchanged.
- **Ships from the right warehouse:** rates use the shipping warehouse's address, so it works with multi-warehouse
  orders.
- **Recipient and third-party billing:** the customer's carrier account is sent to EasyPost.
- **Declared value:** the insured value from the Shipping Suite's insurance is declared with the shipment.

## Screenshots

<p align="center"><img src="static/description/screenshot_1.png" alt="Odoo 20 EasyPost Rate Shopping: Every EasyPost service in one list: the chosen service ranked first, one line per carrier service" width="100%"><br><em>Every EasyPost service in one list: the chosen service ranked first, one line per carrier service</em></p>

<p align="center"><img src="static/description/screenshot_2.png" alt="Odoo 20 EasyPost Rate Shopping: The same rate list as the Shipping Suite: recommended rate, customer price, choose" width="100%"><br><em>The same rate list as the Shipping Suite: recommended rate, customer price, choose</em></p>

## Setup

1. Set up Odoo's EasyPost delivery method (API keys, carrier, default package).
2. Install this app. It installs itself when the Shipping Suite and EasyPost Shipping are both installed.
3. Add the EasyPost delivery methods to a rate shopping profile.

## In the guide

The guide shows each step in Odoo 20 with screenshots. Jump to:

- [Rate shopping](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#rates)
- [Rate shopping profiles](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#profile)
- [Recipient and third-party billing](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#billing)

## FAQ

### Does this work on Odoo Community?

No. It builds on Odoo's EasyPost connector, which is an Enterprise module.

### Do I need one delivery method per EasyPost service?

No. One EasyPost delivery method returns every service on your account as its own line in the rate list.

### Which service is used for the label?

The one you chose in the rate list. Your delivery method's settings stay unchanged.

## Requirements

| | |
| --- | --- |
| Odoo version | 20.0 |
| Editions | Enterprise |
| Needs | EasyPost Shipping (`delivery_easypost`, Odoo Enterprise), Octaverse Shipping Suite (`delivery_shipping_suite`) |
| Price | Free |
| License | LGPL-3 |

## Installation

1. Copy the `delivery_shipping_suite_easypost` folder into your addons path, or install it from the [Odoo Apps store](https://apps.odoo.com/apps/modules/20.0/delivery_shipping_suite_easypost).
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Search for **EasyPost Rate Shopping** and click **Activate**.

## Running the tests

```bash
odoo-bin -d <database> -i delivery_shipping_suite_easypost --test-tags /delivery_shipping_suite_easypost --stop-after-init
```

2 automated tests.

## More Odoo 20 shipping and inventory apps

- **Octaverse Shipping Suite**: Carrier rate shopping, recipient and third-party billing, shipping insurance and freight cost accounting, in one app. Guide: [Rate shopping, third-party billing and real freight costs in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20).
- **Octaverse Dual Units and Offcuts**: A second unit with fixed, catch-weight or size-based ratios, sized lots, cutting orders with offcuts, and orders in two units. Guide: [Dual units, catch weight and offcuts in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-dual-units-offcuts-odoo-20).
- **Octaverse Multi-Warehouse Sourcing**: Split and ship one sales order from several warehouses, automatically or by hand, and tell the customer up front. Guide: [Shipping one sales order from several warehouses in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-multi-warehouse-sourcing-odoo-20).

## Support

Questions, bug reports or ideas: open an issue in this repository, or use the contact button on the app's page in
the Odoo Apps store. More Odoo guides on the [Octaverse knowledge hub](https://octaverse.live/knowledge-hub/).

## License

LGPL-3.
