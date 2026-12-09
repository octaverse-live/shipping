<p align="center"><img src="static/description/banner.png" alt="Odoo Multi-Warehouse Order Fulfillment: Ship One Sales Order From Several Warehouses (Odoo 20)" width="100%"></p>

# Odoo Multi-Warehouse Order Fulfillment: Ship One Sales Order From Several Warehouses (Odoo 20)

Odoo ships a sales order from one warehouse. This app lets one order ship from several warehouses at once, picks the split for you, and tells the customer up front how many parcels to expect.

Octaverse Multi-Warehouse Sourcing is a free, open-source module by [Octaverse](https://octaverse.live) for Odoo 20 Community and Enterprise.

> **Step-by-step guide:** [shipping one sales order from several warehouses in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-multi-warehouse-sourcing-odoo-20), with screenshots and a 2:09 video walkthrough.

<p align="center"><a href="https://www.youtube.com/watch?v=h3mAWb6mLg0"><img src="static/description/video.jpg" alt="Odoo 20 Multi-Warehouse Sourcing video walkthrough (2:09)" width="70%"></a><br><em>Watch the 2:09 demo on YouTube</em></p>

## Features

- **Automatic split** with four strategies: fewest shipments, warehouse priority, most stock first, or nearest to
  the customer.
- **Manual control:** edit the split line by line, before or after confirming the order.
- **Customer shipment plan:** quotations and order confirmations say "Delivery in 2 shipments" and where each one
  leaves from.
- **Standard Odoo flows:** each warehouse uses its own routes, so 1-step delivery and pick, pack, ship both work.
- **Quantity changes handled:** raise or lower a confirmed line, and only the right warehouse is updated.
- **Service areas:** limit each warehouse to the countries or states it can serve, and choose which warehouses may
  help it.
- **Sourcing reports:** quantity and value shipped per warehouse, and how many orders ship in more than one parcel.

## Screenshots

<p align="center"><img src="static/description/screenshot_1.png" alt="Odoo 20 Multi-Warehouse Sourcing: The split planned on the quotation: one line per warehouse, with free stock" width="100%"><br><em>The split planned on the quotation: one line per warehouse, with free stock</em></p>

<p align="center"><img src="static/description/screenshot_2.png" alt="Odoo 20 Multi-Warehouse Sourcing: Ships From on each order line, and one delivery order per warehouse" width="100%"><br><em>Ships From on each order line, and one delivery order per warehouse</em></p>

<p align="center"><img src="static/description/screenshot_3.png" alt="Odoo 20 Multi-Warehouse Sourcing: The printed quotation lists each shipment for the customer" width="100%"><br><em>The printed quotation lists each shipment for the customer</em></p>

<p align="center"><img src="static/description/screenshot_4.png" alt="Odoo 20 Multi-Warehouse Sourcing: Rules per warehouse: priority, helper warehouses and service area" width="100%"><br><em>Rules per warehouse: priority, helper warehouses and service area</em></p>

## Setup

1. Install the app and open *Inventory › Configuration › Settings*.
2. Tick *Multi-Warehouse Order Sourcing* and choose the default strategy.
3. Optional: on each warehouse, set its priority, helper warehouses and service area.
4. Create a quotation. The *Shipments* tab shows the planned split; confirm the order as usual.

## In the guide

The guide shows each step in Odoo 20 with screenshots. Jump to:

- [Why one warehouse per order breaks](https://octaverse.live/knowledge-hub/octaverse-multi-warehouse-sourcing-odoo-20#why)
- [Setup in three steps](https://octaverse.live/knowledge-hub/octaverse-multi-warehouse-sourcing-odoo-20#setup)
- [Walkthrough: one order, two warehouses](https://octaverse.live/knowledge-hub/octaverse-multi-warehouse-sourcing-odoo-20#walkthrough)
- [Choosing a strategy](https://octaverse.live/knowledge-hub/octaverse-multi-warehouse-sourcing-odoo-20#strategies)

## FAQ

### Can one sales order ship from two warehouses in Odoo 20?

Not by default: an order has one warehouse. This module splits the order across warehouses, automatically or by hand, with one delivery order per warehouse.

### How does it choose the warehouse?

With the strategy you pick: fewest shipments, warehouse priority, most stock first, or nearest to the customer, within each warehouse's service area.

### Does the customer know the order ships in several parcels?

Yes. Quotations and order confirmations say how many shipments to expect and where each one leaves from.

## Requirements

| | |
| --- | --- |
| Odoo version | 20.0 |
| Editions | Community and Enterprise |
| Needs | Sales and Inventory (`sale_stock`) |
| Price | Free |
| License | LGPL-3 |

## Installation

1. Copy the `sale_stock_multi_warehouse_sourcing` folder into your addons path, or install it from the [Odoo Apps store](https://apps.odoo.com/apps/modules/20.0/sale_stock_multi_warehouse_sourcing).
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Search for **Multi-Warehouse Sourcing** and click **Activate**.

## Running the tests

```bash
odoo-bin -d <database> -i sale_stock_multi_warehouse_sourcing --test-tags /sale_stock_multi_warehouse_sourcing --stop-after-init
```

12 automated tests.

## More Odoo 20 shipping and inventory apps

- **Octaverse Shipping Suite**: Carrier rate shopping, recipient and third-party billing, shipping insurance and freight cost accounting, in one app. Guide: [Rate shopping, third-party billing and real freight costs in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20).
- **Octaverse EasyPost Rate Shopping**: Every EasyPost service in one rate list, with the label bought for the service you chose. Guide: [EasyPost rate shopping in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#easypost).
- **Octaverse Dual Units and Offcuts**: A second unit with fixed, catch-weight or size-based ratios, sized lots, cutting orders with offcuts, and orders in two units. Guide: [Dual units, catch weight and offcuts in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-dual-units-offcuts-odoo-20).

## Support

Questions, bug reports or ideas: open an issue in this repository, or use the contact button on the app's page in
the Odoo Apps store. More Odoo guides on the [Octaverse knowledge hub](https://octaverse.live/knowledge-hub/).

## License

LGPL-3.
