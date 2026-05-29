from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config import CRM_DIR


def _read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_customers() -> list[dict[str, Any]]:
    return _read_json(CRM_DIR / "customers.json")


def load_opportunities() -> list[dict[str, Any]]:
    return _read_json(CRM_DIR / "opportunities.json")


def load_followups() -> list[dict[str, Any]]:
    return _read_json(CRM_DIR / "followups.json")


def get_customer_context(customer_id: str) -> dict[str, Any]:
    customers = load_customers()
    opportunities = load_opportunities()
    followups = load_followups()

    customer = next(
        (item for item in customers if item["customer_id"] == customer_id),
        None,
    )
    if customer is None:
        raise ValueError(f"Customer not found: {customer_id}")

    customer_opportunities = [
        item for item in opportunities if item["customer_id"] == customer_id
    ]
    customer_followups = [
        item for item in followups if item["customer_id"] == customer_id
    ]

    return {
        "customer": customer,
        "opportunities": customer_opportunities,
        "followups": customer_followups,
    }

