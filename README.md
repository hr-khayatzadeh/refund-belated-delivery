# Refund Belated Delivery

Late Delivery Refund Checker

A small Python code challenge: read orders from JSON, compare delivered orders
with a promised delivery window, and report delivery-cost refunds. The project
uses only the Python standard library.

## Run it

From this directory:

```bash
python refund_delivery.py sample_orders.json
```

Run the unit tests:

```bash
python -m unittest -v
```

## Input data

Use one JSON object with:

- `delivery_window_hours`: the promised delivery time in hours.
- `edge_cases`: optional order-name-to-reason mapping for manual exclusions.
- `orders`: an array of orders with `order_name`, `price`, `delivery_cost`,
  `ordered_at`, `delivered_at`, and `status`.

Timestamps must be ISO 8601 and include a timezone (for example,
`2026-03-01T10:00:00Z`). A dispatched or cancelled order may use `null` for
`delivered_at`; delivered orders must have a delivery timestamp. Order names
must be unique. See [sample_orders.json](sample_orders.json) for a complete
example.

## Decision rules

1. An order listed in `edge_cases` is skipped with its configured reason.
2. Cancelled orders are skipped.
3. Dispatched (not yet delivered) orders are skipped.
4. A delivered order is refunded when its delivery took **more than** the
   configured window. The refund is the delivery cost, not the order price.
5. Delivery exactly at the deadline is on time.

Invalid input is reported as an error rather than silently ignored. The report
lists each order and summarizes refunded, skipped, and on-time counts and the
total refund amount.

See [BRD.md](docs/BRD.md) for the requirements and [USER_GUIDE.md](docs/USER_GUIDE.md)
for a non-technical explanation.
