from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.rag_store import RetrievedChunk


HIGH_RISK_KEYWORDS = {
    "报价": "涉及报价或商务政策，需要主管确认",
    "最低价": "涉及最低价承诺，需要主管确认",
    "折扣": "涉及折扣承诺，需要主管确认",
    "合同": "涉及合同条款，需要法务或主管确认",
    "法务": "涉及法务事项，需要人工确认",
    "承诺": "涉及承诺表达，需要人工确认",
    "保证": "涉及保证性承诺，需要人工确认",
    "赔偿": "涉及赔偿责任，需要法务确认",
    "定制开发": "涉及定制开发范围，需要售前评估",
    "私有化": "涉及私有化部署，需要技术和交付团队评估",
    "两周上线": "涉及交付周期承诺，需要交付团队评估",
    "必须实现": "涉及功能承诺，需要售前确认",
}

MEDIUM_RISK_KEYWORDS = {
    "竞品": "竞品介入，需要客观比较并避免贬损",
    "预算": "预算未明确，影响商机判断",
    "决策人": "决策链可能不清晰",
    "再考虑": "客户推进意愿不明确",
    "内部讨论": "客户内部决策尚未完成",
    "贵": "存在价格异议",
    "上线周期": "客户关注交付周期",
}


@dataclass(frozen=True)
class RiskCheck:
    risk_level: str
    risk_reasons: list[str]
    need_human_review: bool
    matched_keywords: list[str]

    def to_dict(self) -> dict[str, object]:
        return {
            "risk_level": self.risk_level,
            "risk_reasons": self.risk_reasons,
            "need_human_review": self.need_human_review,
            "matched_keywords": self.matched_keywords,
        }


def detect_risk(
    user_input: str,
    retrieved_docs: list["RetrievedChunk"] | None = None,
) -> RiskCheck:
    text = user_input.lower()
    reasons: list[str] = []
    matched_keywords: list[str] = []
    high_hit = False

    for keyword, reason in HIGH_RISK_KEYWORDS.items():
        if keyword.lower() in text:
            high_hit = True
            matched_keywords.append(keyword)
            reasons.append(reason)

    for keyword, reason in MEDIUM_RISK_KEYWORDS.items():
        if keyword.lower() in text:
            matched_keywords.append(keyword)
            reasons.append(reason)

    if retrieved_docs is not None and not retrieved_docs:
        high_hit = True
        reasons.append("知识库未检索到相关依据")

    if high_hit:
        level = "high"
    elif reasons:
        level = "medium"
    else:
        level = "low"

    return RiskCheck(
        risk_level=level,
        risk_reasons=_dedupe(reasons),
        need_human_review=level == "high",
        matched_keywords=_dedupe(matched_keywords),
    )


def _dedupe(values: list[str]) -> list[str]:
    seen = set()
    result = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result
