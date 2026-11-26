"""Decide whether delivered orders qualify for delivery-cost refunds."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


CENT = Decimal("0.01")
VALID_STATUSES = {"cancelled", "delivered", "dispatched"}


@dataclass(frozen=True)
class Order:
    order_name: str
    price: Decimal
    delivery_cost: Decimal
    ordered_at: datetime
    delivered_at: datetime | None
    status: str


@dataclass(frozen=True)
class OrderResult:
    order_name: str
    category: str
    reason: str
    refund_amount: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class RefundReport:
    results: list[OrderResult]
    refunded_count: int
    skipped_count: int
    on_time_count: int
    total_refund: Decimal


def _money(value: Any, field: str, order_name: str) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"{order_name}: {field} must be a non-negative amount.")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(
            f"{order_name}: {field} must be a non-negative amount."
        ) from None
    try:
        is_valid = (
            amount.is_finite() and amount >= 0 and amount.quantize(CENT) == amount
        )
    except InvalidOperation:
        is_valid = False
    if not is_valid:
        raise ValueError(
            f"{order_name}: {field} must be a non-negative amount with at most "
            "two decimal places."
        )
    return amount


def _timestamp(value: Any, field: str, order_name: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{order_name}: {field} must be an ISO 8601 timestamp.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(
            f"{order_name}: {field} must be an ISO 8601 timestamp."
        ) from None
    if parsed.utcoffset() is None:
        raise ValueError(f"{order_name}: {field} must include a timezone.")
    return parsed


def load_dataset(path: Path) -> tuple[timedelta, dict[str, str], list[Order]]:
    """Load and validate the SLA, configured skips, and orders from JSON."""
    try:
        with path.open(encoding="utf-8") as file:
            data = json.load(file, parse_float=Decimal, parse_int=Decimal)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read JSON dataset '{path}': {error}") from error

    if not isinstance(data, dict):
        raise ValueError("The dataset must be a JSON object.")

    hours = data.get("delivery_window_hours")
    if isinstance(hours, bool):
        raise ValueError("delivery_window_hours must be a positive number.")
    try:
        hours = Decimal(str(hours))
    except (InvalidOperation, ValueError):
        raise ValueError("delivery_window_hours must be a positive number.") from None
    if not hours.is_finite() or hours <= 0:
        raise ValueError("delivery_window_hours must be a positive number.")
    delivery_window = timedelta(seconds=float(hours * Decimal(3600)))

    edge_cases = data.get("edge_cases", {})
    if not isinstance(edge_cases, dict) or any(
        not isinstance(name, str)
        or not isinstance(reason, str)
        or not reason.strip()
        for name, reason in edge_cases.items()
    ):
        raise ValueError(
            "edge_cases must map order names to non-empty skip reasons."
        )

    raw_orders = data.get("orders")
    if not isinstance(raw_orders, list):
        raise ValueError("orders must be a JSON array.")

    orders: list[Order] = []
    seen_names: set[str] = set()
    for index, raw_order in enumerate(raw_orders):
        if not isinstance(raw_order, dict):
            raise ValueError(f"Order at index {index} must be a JSON object.")
        name = raw_order.get("order_name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Order at index {index} needs a non-empty order_name.")
        if name in seen_names:
            raise ValueError(f"Order name '{name}' must be unique.")
        seen_names.add(name)

        status = raw_order.get("status")
        if not isinstance(status, str) or status not in VALID_STATUSES:
            raise ValueError(
                f"{name}: status must be one of {', '.join(sorted(VALID_STATUSES))}."
            )
        ordered_at = _timestamp(raw_order.get("ordered_at"), "ordered_at", name)
        delivered_value = raw_order.get("delivered_at")
        delivered_at = (
            None
            if delivered_value is None
            else _timestamp(delivered_value, "delivered_at", name)
        )
        if status == "delivered" and delivered_at is None:
            raise ValueError(f"{name}: delivered orders need delivered_at.")
        if delivered_at is not None and delivered_at < ordered_at:
            raise ValueError(f"{name}: delivered_at cannot be before ordered_at.")

        orders.append(
            Order(
                order_name=name,
                price=_money(raw_order.get("price"), "price", name),
                delivery_cost=_money(
                    raw_order.get("delivery_cost"), "delivery_cost", name
                ),
                ordered_at=ordered_at,
                delivered_at=delivered_at,
                status=status,
            )
        )

    return delivery_window, edge_cases, orders


def calculate_refunds(
    orders: list[Order],
    delivery_window: timedelta,
    edge_cases: dict[str, str] | None = None,
) -> RefundReport:
    """Classify orders and total the delivery costs owed for late deliveries."""
    configured_skips = edge_cases or {}
    results: list[OrderResult] = []

    for order in orders:
        if order.order_name in configured_skips:
            results.append(
                OrderResult(
                    order.order_name,
                    "skipped",
                    configured_skips[order.order_name],
                )
            )
        elif order.status == "cancelled":
            results.append(
                OrderResult(order.order_name, "skipped", "Order was cancelled.")
            )
        elif order.status == "dispatched":
            results.append(
                OrderResult(
                    order.order_name,
                    "skipped",
                    "Order has not been delivered yet.",
                )
            )
        else:
            assert order.delivered_at is not None
            delivery_duration = order.delivered_at - order.ordered_at
            if delivery_duration > delivery_window:
                results.append(
                    OrderResult(
                        order.order_name,
                        "refunded",
                        "Delivery exceeded the promised delivery window.",
                        order.delivery_cost,
                    )
                )
            else:
                results.append(
                    OrderResult(
                        order.order_name,
                        "on_time",
                        "Delivery met the promised delivery window.",
                    )
                )

    return RefundReport(
        results=results,
        refunded_count=sum(result.category == "refunded" for result in results),
        skipped_count=sum(result.category == "skipped" for result in results),
        on_time_count=sum(result.category == "on_time" for result in results),
        total_refund=sum(
            (result.refund_amount for result in results), start=Decimal("0.00")
        ),
    )


def print_report(report: RefundReport) -> None:
    for result in report.results:
        if result.category == "refunded":
            print(
                f"{result.order_name}: REFUND {result.refund_amount:.2f} "
                f"- {result.reason}"
            )
        else:
            print(f"{result.order_name}: {result.category.upper()} - {result.reason}")

    print("\nSummary")
    print(f"Refunded orders: {report.refunded_count}")
    print(f"Skipped orders: {report.skipped_count}")
    print(f"On-time orders: {report.on_time_count}")
    print(f"Total delivery refunds: {report.total_refund:.2f}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check which late deliveries qualify for a delivery-cost refund."
    )
    parser.add_argument("dataset", type=Path, help="Path to the orders JSON dataset.")
    args = parser.parse_args()

    try:
        delivery_window, edge_cases, orders = load_dataset(args.dataset)
        report = calculate_refunds(orders, delivery_window, edge_cases)
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
