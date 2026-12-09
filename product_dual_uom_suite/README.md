<p align="center"><img src="static/description/banner.png" alt="Odoo Dual Unit of Measure, Catch Weight and Offcuts for Odoo 20" width="100%"></p>

# Odoo Dual Unit of Measure, Catch Weight and Offcuts for Odoo 20

Odoo converts units with fixed ratios. Steel bought by the kilo and sold by the square metre, or cheese sold per wheel and priced per kilo, need more. This app adds a second unit with a fixed, per-lot or size-based ratio, keeps each piece's real size, and turns offcuts back into stock.

Octaverse Dual Units and Offcuts is a free, open-source module by [Octaverse](https://octaverse.live) for Odoo 20 Community and Enterprise.

> **Step-by-step guide:** [dual units, catch weight and offcuts in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-dual-units-offcuts-odoo-20), with screenshots and a 2:13 video walkthrough.

<p align="center"><a href="https://www.youtube.com/watch?v=CHBCXuc0G90"><img src="static/description/video.jpg" alt="Odoo 20 Dual Units and Offcuts video walkthrough (2:13)" width="70%"></a><br><em>Watch the 2:13 demo on YouTube</em></p>

## Features

- **Three second-unit modes** (or a single unit, as standard): a fixed second unit; catch weight, where each
  lot has its own ratio; or pieces with dimensions (sheets and plates, bars and tubes, rolls and coils).
- **Real geometry:** area, length and weight from size, thickness and density (or weight per metre).
- **Sized lots:** every lot keeps its size, weight and second-unit quantity; stock shows both units.
- **Cutting orders:** find the smallest piece that fits, lay out the cuts with your saw width, and split the weight
  fairly between pieces.
- **Offcuts kept:** usable offcuts go back to stock as new lots with their size; anything below the smallest
  offcut worth keeping is scrap.
- **Sell and buy in two units:** type either quantity on quotations and purchase orders, enter cut sizes, and
  reserve an offcut. Price per stock unit or per second unit.
- **Invoice what you shipped:** catch-weight invoices use the measured quantity, and say so on the line. A warning
  when a measured weight is outside the tolerance.
- **Safe conversions:** unrelated units are never converted by accident; kg never silently becomes m².

## Screenshots

<p align="center"><img src="static/description/screenshot_1.png" alt="Odoo 20 Dual Units and Offcuts: Steel sheet: stocked in kg, sold in m², weight from density and thickness" width="100%"><br><em>Steel sheet: stocked in kg, sold in m², weight from density and thickness</em></p>

<p align="center"><img src="static/description/screenshot_2.png" alt="Odoo 20 Dual Units and Offcuts: Cheese: sold per wheel, priced per kg, each lot with its own weight" width="100%"><br><em>Cheese: sold per wheel, priced per kg, each lot with its own weight</em></p>

<p align="center"><img src="static/description/screenshot_4.png" alt="Odoo 20 Dual Units and Offcuts: A cutting order: the sheet to cut from, pieces, offcuts and scrap with their weight" width="100%"><br><em>A cutting order: the sheet to cut from, pieces, offcuts and scrap with their weight</em></p>

<p align="center"><img src="static/description/screenshot_5.png" alt="Odoo 20 Dual Units and Offcuts: A quotation in either unit, with cut sizes and number of pieces" width="100%"><br><em>A quotation in either unit, with cut sizes and number of pieces</em></p>

## Setup

1. Install the app and turn on *Lots & Serial Numbers* in Inventory settings.
2. On a product, open *Units & Dimensions* and pick a mode and the second unit.
3. For sheets or bars, enter thickness and density (or weight per metre), and the smallest offcut worth keeping.
4. On receipts, type each lot's size or measured weight. Cut from *Inventory › Operations › Cutting Orders*.

## In the guide

The guide shows each step in Odoo 20 with screenshots. Jump to:

- [Why one unit is not enough](https://octaverse.live/knowledge-hub/octaverse-dual-units-offcuts-odoo-20#why)
- [The second-unit modes](https://octaverse.live/knowledge-hub/octaverse-dual-units-offcuts-odoo-20#modes)
- [Example: a steel sheet](https://octaverse.live/knowledge-hub/octaverse-dual-units-offcuts-odoo-20#sheet)
- [Catch weight](https://octaverse.live/knowledge-hub/octaverse-dual-units-offcuts-odoo-20#catch-weight)

## FAQ

### Can Odoo 20 sell in one unit and stock in another with a variable ratio?

Odoo's units convert with fixed ratios. This module adds catch weight, where each lot has its own ratio, and pieces with dimensions, where the ratio comes from size, thickness and density.

### How are offcuts handled?

A cutting order picks the smallest piece that fits, and usable offcuts go back to stock as new lots with their size. Pieces below the smallest useful size are scrap.

### Are catch-weight products invoiced on the measured weight?

Yes, by default: the invoice uses the quantity actually shipped and says so on the line.

## Requirements

| | |
| --- | --- |
| Odoo version | 20.0 |
| Editions | Community and Enterprise |
| Needs | Sales, Purchase and Inventory (`sale_stock`, `purchase_stock`), Discuss (`mail`) |
| Price | Free |
| License | LGPL-3 |

## Installation

1. Copy the `product_dual_uom_suite` folder into your addons path, or install it from the [Odoo Apps store](https://apps.odoo.com/apps/modules/20.0/product_dual_uom_suite).
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Search for **Dual Units and Offcuts** and click **Activate**.

## Running the tests

```bash
odoo-bin -d <database> -i product_dual_uom_suite --test-tags /product_dual_uom_suite --stop-after-init
```

18 automated tests.

## More Odoo 20 shipping and inventory apps

- **Octaverse Shipping Suite**: Carrier rate shopping, recipient and third-party billing, shipping insurance and freight cost accounting, in one app. Guide: [Rate shopping, third-party billing and real freight costs in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20).
- **Octaverse EasyPost Rate Shopping**: Every EasyPost service in one rate list, with the label bought for the service you chose. Guide: [EasyPost rate shopping in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#easypost).
- **Octaverse Multi-Warehouse Sourcing**: Split and ship one sales order from several warehouses, automatically or by hand, and tell the customer up front. Guide: [Shipping one sales order from several warehouses in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-multi-warehouse-sourcing-odoo-20).

## Support

Questions, bug reports or ideas: open an issue in this repository, or use the contact button on the app's page in
the Odoo Apps store. More Odoo guides on the [Octaverse knowledge hub](https://octaverse.live/knowledge-hub/).

## License

LGPL-3.
