# Late Delivery Refunds: A Simple Guide

## What does this program do?

It checks a list of orders against the delivery time promised to customers.
If an order was delivered after that time, the program says how much delivery
money should be refunded. It does not send money or change any order.

## What do I need?

- Python 3.10 or newer.
- An orders file written in JSON. There is a ready-to-use example in
  `sample_orders.json`.

## How do I use it?

Open a terminal in the `sudo-code` folder and run:

```bash
python refund_delivery.py sample_orders.json
```

To check your own data, replace the example file name with your JSON file name.

## How do I change the delivery promise?

Edit `delivery_window_hours` near the top of the JSON file. For example, `48`
means an order has two days to arrive. The program measures from `ordered_at`
to `delivered_at`.

## How are orders handled?

- **Delivered on time:** no refund.
- **Delivered late:** refund the delivery cost; the product price is not
  refunded.
- **Cancelled:** skipped because it was cancelled.
- **Dispatched:** skipped because it has not arrived yet.
- **Listed under `edge_cases`:** skipped for the reason written next to its
  order name.

Being exactly on the deadline counts as on time. Every date must include a
timezone, such as the `Z` at the end of `2026-03-01T10:00:00Z`.

## What will I see?

The program prints a decision and reason for each order, followed by totals for
refunded orders, skipped orders, on-time orders, and the delivery money to
refund. If the file contains invalid or missing information, it prints an error
instead of producing a misleading total.
