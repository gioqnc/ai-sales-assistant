from __future__ import annotations

import json
import re
from typing import Literal

from pydantic import BaseModel, Field, ValidationError


class CitedSource(BaseModel):
    source: str = Field(default="")
    chunk_id: str = Field(default="")
    reason: str = Field(default="")


class FollowupRecord(BaseModel):
    customer_need: str = Field(default="")
    customer_objection: str = Field(default="")
    communication_summary: str = Field(default="")
    opportunity_stage: str = Field(default="")
    next_step: str = Field(default="")
    next_followup_date: str = Field(default="")


class SalesAgentResult(BaseModel):
    customer_reply: str
    reply_strategy: str
    cited_sources: list[CitedSource] = Field(default_factory=list)
    followup_record: FollowupRecord
    risk_level: Literal["low", "medium", "high"]
    risk_reasons: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
    need_human_review: bool = False


class AgentRunOutput(BaseModel):
    result: SalesAgentResult
    retrieved_chunks: list[dict[str, object]]
    risk_check: dict[str, object]
    raw_model_output: str = ""


def parse_agent_result(raw_text: str) -> SalesAgentResult:
    payload = _extract_json_object(raw_text)
    try:
        return SalesAgentResult.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(f"Invalid agent JSON output: {exc}") from exc


def _extract_json_object(raw_text: str) -> dict[str, object]:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    try:
        loaded = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise ValueError("Model output does not contain a JSON object")
        loaded = json.loads(match.group(0))

    if not isinstance(loaded, dict):
        raise ValueError("Model output JSON must be an object")
    return loaded


def fallback_result(
    customer_reply: str,
    reply_strategy: str,
    risk_level: Literal["low", "medium", "high"],
    risk_reasons: list[str],
    next_actions: list[str],
    need_human_review: bool,
) -> SalesAgentResult:
    return SalesAgentResult(
        customer_reply=customer_reply,
        reply_strategy=reply_strategy,
        cited_sources=[],
        followup_record=FollowupRecord(
            customer_need="待补充",
            customer_objection="待补充",
            communication_summary=customer_reply,
            opportunity_stage="待确认",
            next_step="; ".join(next_actions),
            next_followup_date="待确认",
        ),
        risk_level=risk_level,
        risk_reasons=risk_reasons,
        next_actions=next_actions,
        need_human_review=need_human_review,
    )

