<p align="center"><img src="static/description/banner.png" alt="Odoo Shipping Rate Shopping, Third-Party Billing and Freight Cost Accounting for Odoo 20" width="100%"></p>

# Odoo Shipping Rate Shopping, Third-Party Billing and Freight Cost Accounting for Odoo 20

One app for everything after the quote: compare every carrier and service, bill freight to the customer's own account, insure valuable parcels, and know what each shipment really cost.

Octaverse Shipping Suite is a free, open-source module by [Octaverse](https://octaverse.live) for Odoo 20 Community and Enterprise.

> **Step-by-step guide:** [rate shopping, third-party billing and real freight costs in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20), with screenshots and a 2:45 video walkthrough.

<p align="center"><a href="https://www.youtube.com/watch?v=T-qTJDQl1-U"><img src="static/description/video.jpg" alt="Odoo 20 Shipping Suite video walkthrough (2:45)" width="70%"></a><br><em>Watch the 2:45 demo on YouTube</em></p>

## Features

### Rate shopping
- **Every carrier at once.** Ask all the delivery methods in a rate shopping profile for a rate, on the quotation or
  the delivery, and rank them.
- **Four ways to pick the recommended rate:** cheapest, fastest, cheapest that arrives on time, or best value (price
  plus a cost per day in transit).
- **Customer pricing:** carrier cost, cost plus a markup (percentage and/or fixed), or a flat amount, with free
  shipping above a threshold and rounding.
- **Rate at packing:** shop again with the real packages, or let Odoo apply the recommended rate when the delivery is
  validated.
- **Per-warehouse profiles:** each warehouse can use its own rate shopping profile.

### Recipient and third-party billing
- Store customers' carrier accounts (one default per carrier) on the contact.
- The freight line stays at zero, and the account goes with the label to carriers that support it.

### Shipping insurance and claims
- **Insurance policies:** carrier declared value or an outside insurer, priced as a percentage or from a table, for
  parcels above a value, optionally charged to the customer.
- **Claims:** track lost or damaged parcels from draft to paid.

### Freight cost accounting
- **Real cost, booked when the label is bought,** against an accrual account.
- **Carrier invoice matching:** import the carrier's CSV, match tracking numbers to deliveries, and create the
  vendor bill with every difference explained (billed vs expected, charges with no delivery).
- **Shipping cost report:** customer charged, carrier cost and margin by carrier, warehouse, customer or month.

## Screenshots

<p align="center"><img src="static/description/screenshot_1.png" alt="Odoo 20 Shipping Suite: Every rate side by side: the recommended rate first, with the customer price after your markup" width="100%"><br><em>Every rate side by side: the recommended rate first, with the customer price after your markup</em></p>

<p align="center"><img src="static/description/screenshot_2.png" alt="Odoo 20 Shipping Suite: A rate shopping profile: how the best rate is chosen, what the customer pays, which services to compare" width="100%"><br><em>A rate shopping profile: how the best rate is chosen, what the customer pays, which services to compare</em></p>

<p align="center"><img src="static/description/screenshot_5.png" alt="Odoo 20 Shipping Suite: The carrier's invoice matched to deliveries, with every difference explained" width="100%"><br><em>The carrier's invoice matched to deliveries, with every difference explained</em></p>

<p align="center"><img src="static/description/screenshot_6.png" alt="Odoo 20 Shipping Suite: Freight margin by carrier: customer charged, carrier cost and margin" width="100%"><br><em>Freight margin by carrier: customer charged, carrier cost and margin</em></p>

## Setup

1. Install the app and set up your delivery methods as usual.
2. *Inventory › Configuration › Rate Shopping Profiles*: list the carriers to compare, then set the default profile
   in *Inventory › Configuration › Settings*.
3. Optional: add customer carrier accounts (contact › *Shipping Billing*) and an insurance policy
   (*Inventory › Configuration › Insurance Policies*).
4. Optional: in Inventory settings, turn on *Freight Cost Accounting* and choose the expense and accrual accounts.
5. Import carrier invoices from *Inventory › Configuration › Carrier Invoices*.

## In the guide

The guide shows each step in Odoo 20 with screenshots. Jump to:

- [What standard Odoo leaves out](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#gap)
- [Rate shopping](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#rates)
- [Rate shopping profiles](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#profile)
- [The EasyPost connector](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#easypost)

## FAQ

### Can Odoo 20 compare shipping rates from several carriers?

Not out of the box. This module asks every delivery method in a rate shopping profile for a rate and ranks them: cheapest, fastest, cheapest on time, or best value.

### Can I ship on the customer's own carrier account?

Yes. Store the customer's carrier accounts on the contact; the freight line stays at zero and the account goes with the label to carriers that support it.

### How do I know what each shipment really cost?

Turn on freight cost accounting to book the carrier cost when the label is bought, then import the carrier's invoice to match it delivery by delivery.

## Requirements

| | |
| --- | --- |
| Odoo version | 20.0 |
| Editions | Community and Enterprise |
| Needs | Inventory delivery (`stock_delivery`), Accounting (`account`) |
| Price | Free |
| License | LGPL-3 |

## Installation

1. Copy the `delivery_shipping_suite` folder into your addons path, or install it from the [Odoo Apps store](https://apps.odoo.com/apps/modules/20.0/delivery_shipping_suite).
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Search for **Shipping Suite** and click **Activate**.

## Running the tests

```bash
odoo-bin -d <database> -i delivery_shipping_suite --test-tags /delivery_shipping_suite --stop-after-init
```

26 automated tests.

## More Odoo 20 shipping and inventory apps

- **Octaverse EasyPost Rate Shopping**: Every EasyPost service in one rate list, with the label bought for the service you chose. Guide: [EasyPost rate shopping in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-shipping-suite-odoo-20#easypost).
- **Octaverse Dual Units and Offcuts**: A second unit with fixed, catch-weight or size-based ratios, sized lots, cutting orders with offcuts, and orders in two units. Guide: [Dual units, catch weight and offcuts in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-dual-units-offcuts-odoo-20).
- **Octaverse Multi-Warehouse Sourcing**: Split and ship one sales order from several warehouses, automatically or by hand, and tell the customer up front. Guide: [Shipping one sales order from several warehouses in Odoo 20](https://octaverse.live/knowledge-hub/octaverse-multi-warehouse-sourcing-odoo-20).

## Support

Questions, bug reports or ideas: open an issue in this repository, or use the contact button on the app's page in
the Odoo Apps store. More Odoo guides on the [Octaverse knowledge hub](https://octaverse.live/knowledge-hub/).

## License

LGPL-3.
