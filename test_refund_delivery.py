import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from refund_delivery import Order, calculate_refunds, load_dataset


def make_order(
    name: str,
    status: str = "delivered",
    delivery_hours: int = 49,
    delivery_cost: str = "4.50",
) -> Order:
    ordered_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    delivered_at = (
        ordered_at + timedelta(hours=delivery_hours) if status == "delivered" else None
    )
    return Order(
        order_name=name,
        price=Decimal("20.00"),
        delivery_cost=Decimal(delivery_cost),
        ordered_at=ordered_at,
        delivered_at=delivered_at,
        status=status,
    )


class CalculateRefundsTests(unittest.TestCase):
    def test_refunds_late_delivery_and_totals_only_delivery_cost(self) -> None:
        report = calculate_refunds(
            [make_order("Late", delivery_cost="5.25")], timedelta(hours=48)
        )

        self.assertEqual(report.refunded_count, 1)
        self.assertEqual(report.total_refund, Decimal("5.25"))
        self.assertEqual(report.results[0].category, "refunded")

    def test_order_delivered_exactly_at_deadline_is_on_time(self) -> None:
        report = calculate_refunds(
            [make_order("On deadline", delivery_hours=48)], timedelta(hours=48)
        )

        self.assertEqual(report.on_time_count, 1)
        self.assertEqual(report.total_refund, Decimal("0.00"))

    def test_cancelled_dispatched_and_configured_orders_are_skipped_with_reasons(
        self,
    ) -> None:
        orders = [
            make_order("Cancelled", status="cancelled"),
            make_order("Waiting", status="dispatched"),
            make_order("Manual review"),
        ]
        report = calculate_refunds(
            orders, timedelta(hours=48), {"Manual review": "Review requested."}
        )

        self.assertEqual(report.skipped_count, 3)
        self.assertEqual(
            [result.reason for result in report.results],
            [
                "Order was cancelled.",
                "Order has not been delivered yet.",
                "Review requested.",
            ],
        )
        self.assertEqual(report.total_refund, Decimal("0.00"))


class LoadDatasetTests(unittest.TestCase):
    def test_loads_valid_json_and_configurable_sla(self) -> None:
        dataset = {
            "delivery_window_hours": 24,
            "edge_cases": {},
            "orders": [
                {
                    "order_name": "A",
                    "price": 10,
                    "delivery_cost": 2.5,
                    "ordered_at": "2026-01-01T00:00:00Z",
                    "delivered_at": "2026-01-01T12:00:00Z",
                    "status": "delivered",
                }
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "orders.json"
            path.write_text(json.dumps(dataset), encoding="utf-8")

            window, edge_cases, orders = load_dataset(path)

        self.assertEqual(window, timedelta(hours=24))
        self.assertEqual(edge_cases, {})
        self.assertEqual(orders[0].delivery_cost, Decimal("2.5"))

    def test_rejects_timezone_naive_timestamps(self) -> None:
        dataset = {
            "delivery_window_hours": 24,
            "orders": [
                {
                    "order_name": "A",
                    "price": 10,
                    "delivery_cost": 2,
                    "ordered_at": "2026-01-01T00:00:00",
                    "delivered_at": "2026-01-01T12:00:00Z",
                    "status": "delivered",
                }
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "orders.json"
            path.write_text(json.dumps(dataset), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "must include a timezone"):
                load_dataset(path)

    def test_rejects_invalid_status_with_clear_error(self) -> None:
        dataset = {
            "delivery_window_hours": 24,
            "orders": [
                {
                    "order_name": "A",
                    "price": 10,
                    "delivery_cost": 2,
                    "ordered_at": "2026-01-01T00:00:00Z",
                    "delivered_at": None,
                    "status": [],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "orders.json"
            path.write_text(json.dumps(dataset), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "status must be one of"):
                load_dataset(path)


if __name__ == "__main__":
    unittest.main()
