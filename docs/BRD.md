# Business Requirements: Late Delivery Refund Checker

## Purpose

Provide a small, repeatable way to identify delivered orders that missed their
promised delivery window and calculate the delivery charge to refund.

## Business need

The delivery promise is configurable. When a delivered order takes longer than
that promise, the delivery amount is refunded. Orders that should not be
assessed are skipped, with a reason visible in the report.

## Scope

### In scope

- Read a batch of orders and settings from one JSON file.
- Configure the promised delivery time in hours.
- Exclude specific orders through an optional list of order-name/reason pairs.
- Skip cancelled and not-yet-delivered (dispatched) orders.
- Classify delivered orders as late/refundable or on time.
- Refund the delivery cost only.
- Print per-order decisions and totals.
- Reject malformed or incomplete data with a clear error.

### Out of scope

- Reading orders from an online store or database.
- Issuing payments or contacting customers.
- Currency conversion, tax calculations, or a user interface.
- Deciding exceptions automatically.

## Inputs

The JSON dataset contains:

| Field | Meaning |
| --- | --- |
| `delivery_window_hours` | Positive number of hours in the delivery promise |
| `edge_cases` | Optional mapping of order names to reasons for skipping |
| `order_name` | Unique order label |
| `price` | Product/order price; informational, not refunded |
| `delivery_cost` | Amount eligible for refund if delivery is late |
| `ordered_at` | Time the order was placed, as timezone-aware ISO 8601 |
| `delivered_at` | Delivery time, or `null` when not delivered |
| `status` | `cancelled`, `delivered`, or `dispatched` |

## Business rules

1. A configured edge-case exclusion takes precedence and is skipped using its
   configured reason.
2. A cancelled order is skipped because it was not completed.
3. A dispatched order is skipped because it has not been delivered yet.
4. A delivered order is late only when
   `delivered_at - ordered_at > delivery_window_hours`.
5. Exactly meeting the delivery window counts as on time.
6. A late order's refund is its `delivery_cost`; its `price` is never included.
7. Report totals include all orders in the batch, including skipped and on-time
   counts, but the refund sum includes only late delivered orders.
8. Invalid records fail the dataset with a clear error; they are not silently
   omitted from the calculation.

## Output

For each order, print its category (`REFUND`, `SKIPPED`, or `ON_TIME`) and the
reason. Finish with counts of refunded, skipped, and on-time orders, plus the
total delivery refund.

## Acceptance criteria

- The delivery promise can be changed in the JSON file.
- A late delivered order is refunded its delivery cost only.
- An on-time delivered order is not refunded, including one delivered exactly
  at the deadline.
- Cancelled, dispatched, and configured edge-case orders are skipped with
  reasons.
- The summary counts and refund total match the per-order decisions.
- Invalid timestamps, amounts, statuses, and required fields produce a visible
  error and a non-zero command exit.

## Assumptions

- All timestamps include timezone offsets and are comparable as instants.
- Money values use the same unspecified currency and at most two decimal places.
- Each order name is unique within one dataset and can therefore identify an
  edge-case exclusion.
