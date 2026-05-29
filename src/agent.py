from __future__ import annotations

import json
from typing import Any

from openai import OpenAI

from src.config import Settings, load_settings
from src.data_loader import get_customer_context
from src.rag_store import RetrievedChunk, retrieve
from src.risk_rules import detect_risk
from src.schemas import (
    AgentRunOutput,
    SalesAgentResult,
    fallback_result,
    parse_agent_result,
)


SYSTEM_PROMPT = """你是 XX科技销售团队的 AI 销售赋能助手，目标是帮助销售生成专业、准确、可追溯的客户回复和跟进建议。

你必须遵守以下规则：
1. 只能基于提供的企业知识库片段、客户上下文和销售规则回答。
2. 如果知识库没有依据，必须明确说明“当前知识库暂无足够依据”，不能编造。
3. 涉及价格、合同、交付周期、法律条款、功能承诺、竞品贬损时，必须标记为高风险，并建议人工确认。
4. 输出客户回复时，语气应专业、克制、面向 B 端客户，不夸大、不绝对化。
5. 每个关键结论必须尽量附带引用来源。
6. 输出必须是合法 JSON，不要输出 Markdown，不要输出额外解释。
"""


def run_sales_agent(
    customer_id: str,
    user_input: str,
    scenario: str,
    settings: Settings | None = None,
) -> AgentRunOutput:
    active_settings = settings or load_settings()
    clean_input = user_input.strip()
    if not clean_input:
        raise ValueError("user_input is required")

    customer_context = get_customer_context(customer_id)
    query = build_retrieval_query(customer_context, clean_input, scenario)
    retrieved_chunks = retrieve(
        query=query,
        top_k=active_settings.retrieval_top_k,
        settings=active_settings,
    )
    qualified_chunks = [
        chunk
        for chunk in retrieved_chunks
        if chunk.score >= active_settings.min_retrieval_score
    ]

    risk_check = detect_risk(clean_input, qualified_chunks)

    if not qualified_chunks:
        result = fallback_result(
            customer_reply="当前知识库暂无足够依据，建议补充相关资料后再回复客户，或升级给主管 / 售前确认。",
            reply_strategy="避免在缺少企业知识依据时编造信息。",
            risk_level="high",
            risk_reasons=["知识库缺少依据"],
            next_actions=["补充知识库", "升级主管或售前确认"],
            need_human_review=True,
        )
        return AgentRunOutput(
            result=result,
            retrieved_chunks=[_chunk_to_dict(chunk) for chunk in retrieved_chunks],
            risk_check=risk_check.to_dict(),
        )

    prompt = build_user_prompt(
        scenario=scenario,
        user_input=clean_input,
        customer_context=customer_context,
        retrieved_chunks=qualified_chunks,
        risk_check=risk_check.to_dict(),
    )

    raw_output = call_llm(active_settings, prompt)
    try:
        parsed = parse_agent_result(raw_output)
    except ValueError:
        repaired_prompt = build_repair_prompt(raw_output)
        repaired_output = call_llm(active_settings, repaired_prompt)
        parsed = parse_agent_result(repaired_output)
        raw_output = repaired_output

    result = enforce_guardrails(parsed, risk_check.to_dict(), qualified_chunks)
    return AgentRunOutput(
        result=result,
        retrieved_chunks=[_chunk_to_dict(chunk) for chunk in qualified_chunks],
        risk_check=risk_check.to_dict(),
        raw_model_output=raw_output,
    )


def build_retrieval_query(
    customer_context: dict[str, Any],
    user_input: str,
    scenario: str,
) -> str:
    customer = customer_context["customer"]
    opportunities = customer_context["opportunities"]
    opportunity_text = " ".join(
        [
            str(item.get("stage", ""))
            + " "
            + str(item.get("competitor", ""))
            + " "
            + " ".join(item.get("risk_tags", []))
            for item in opportunities
        ]
    )
    pain_points = " ".join(customer.get("pain_points", []))
    return f"{scenario}\n{user_input}\n{customer.get('industry', '')}\n{pain_points}\n{opportunity_text}"


def build_user_prompt(
    scenario: str,
    user_input: str,
    customer_context: dict[str, Any],
    retrieved_chunks: list[RetrievedChunk],
    risk_check: dict[str, object],
) -> str:
    return f"""请基于以下信息，帮助销售生成客户回复和跟进建议。

【场景】
{scenario}

【客户输入】
{user_input}

【客户上下文】
{json.dumps(customer_context, ensure_ascii=False, indent=2)}

【企业知识库检索结果】
{json.dumps([_chunk_to_dict(chunk) for chunk in retrieved_chunks], ensure_ascii=False, indent=2)}

【风险规则检测结果】
{json.dumps(risk_check, ensure_ascii=False, indent=2)}

请输出 JSON，字段如下：
{{
  "customer_reply": "面向客户的专业回复",
  "reply_strategy": "为什么这么回复",
  "cited_sources": [
    {{
      "source": "来源文件",
      "chunk_id": "片段ID",
      "reason": "引用原因"
    }}
  ],
  "followup_record": {{
    "customer_need": "客户需求",
    "customer_objection": "客户异议",
    "communication_summary": "本次沟通摘要",
    "opportunity_stage": "商机阶段",
    "next_step": "下一步动作",
    "next_followup_date": "建议跟进日期"
  }},
  "risk_level": "low | medium | high",
  "risk_reasons": ["风险原因"],
  "next_actions": ["下一步动作1", "下一步动作2"],
  "need_human_review": false
}}
"""


def build_repair_prompt(raw_output: str) -> str:
    return f"""请把下面内容修复为合法 JSON。

要求：
1. 只输出 JSON，不要输出 Markdown。
2. 字段必须包含 customer_reply、reply_strategy、cited_sources、followup_record、risk_level、risk_reasons、next_actions、need_human_review。
3. risk_level 只能是 low、medium、high。

待修复内容：
{raw_output}
"""


def call_llm(settings: Settings, user_prompt: str) -> str:
    if not settings.llm_api_key:
        raise ValueError("LLM_API_KEY is required to call the sales agent")

    client_kwargs = {"api_key": settings.llm_api_key}
    if settings.llm_base_url:
        client_kwargs["base_url"] = settings.llm_base_url
    client = OpenAI(**client_kwargs)

    response = client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
    )
    content = response.choices[0].message.content
    if not content:
        raise ValueError("LLM returned empty content")
    return content


def enforce_guardrails(
    result: SalesAgentResult,
    risk_check: dict[str, object],
    retrieved_chunks: list[RetrievedChunk],
) -> SalesAgentResult:
    available_ids = {chunk.chunk_id for chunk in retrieved_chunks}
    cited = [
        source
        for source in result.cited_sources
        if source.chunk_id in available_ids
    ]
    result.cited_sources = cited

    rule_level = str(risk_check.get("risk_level", "low"))
    if _risk_rank(rule_level) > _risk_rank(result.risk_level):
        result.risk_level = rule_level  # type: ignore[assignment]

    if rule_level == "high":
        result.need_human_review = True

    for reason in risk_check.get("risk_reasons", []):
        if isinstance(reason, str) and reason not in result.risk_reasons:
            result.risk_reasons.append(reason)

    if not result.cited_sources:
        result.need_human_review = True
        if "模型输出缺少有效引用来源" not in result.risk_reasons:
            result.risk_reasons.append("模型输出缺少有效引用来源")

    return result


def _risk_rank(level: str) -> int:
    return {"low": 0, "medium": 1, "high": 2}.get(level, 0)


def _chunk_to_dict(chunk: RetrievedChunk) -> dict[str, object]:
    return {
        "chunk_id": chunk.chunk_id,
        "source": chunk.source,
        "title": chunk.title,
        "content": chunk.content,
        "score": round(chunk.score, 4),
    }
