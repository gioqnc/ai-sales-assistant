from __future__ import annotations

from datetime import datetime
import json
from typing import Any
from zoneinfo import ZoneInfo

from src.config import OUTPUT_DIR


FOLLOWUP_OUTPUT = OUTPUT_DIR / "saved_followups.json"


def load_saved_followups() -> list[dict[str, Any]]:
    if not FOLLOWUP_OUTPUT.exists():
        return []
    with FOLLOWUP_OUTPUT.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_followup(record: dict[str, Any]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    records = load_saved_followups()
    records.append(
        {
            "saved_at": datetime.now(ZoneInfo("Asia/Shanghai")).strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            **record,
        }
    )
    with FOLLOWUP_OUTPUT.open("w", encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False, indent=2)

