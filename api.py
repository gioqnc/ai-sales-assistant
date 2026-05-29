from __future__ import annotations

from dataclasses import replace
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.agent import run_sales_agent
from src.config import load_settings, missing_required_keys
from src.data_loader import get_customer_context, load_customers
from src.storage import load_saved_followups, save_followup


SCENARIOS = [
    "客户问题智能回复",
    "价格异议处理",
    "竞品比较回应",
    "定制化与交付风险确认",
    "沟通纪要整理",
]

DEMO_INPUTS = {
    "客户问题智能回复": "客户问：你们这个 AI 销售助手和我们现在的 CRM 有什么区别？如果只是记录客户信息，我们已经有系统了。",
    "价格异议处理": "客户说：你们这个方案比传统 CRM 贵不少，如果只是做销售记录和日报，我们为什么不买更便宜的系统？",
    "竞品比较回应": "客户问：我们也在看一家传统 CRM 厂商，你们相比他们的优势是什么？",
    "定制化与交付风险确认": "客户说：我们希望两周内按自己的销售流程定制上线，你们能不能保证？",
    "沟通纪要整理": "今天和星河制造王总沟通，对方主要关注新销售培养周期太长，希望新人能快速知道客户问题怎么答。王总觉得预算还要内部讨论，也提到他们正在看一家传统 CRM 厂商。下周希望我们发一个试点方案。",
}


class GenerateRequest(BaseModel):
    customer_id: str
    scenario: str
    user_input: str
    top_k: int = Field(default=5, ge=1, le=10)
    min_score: float = Field(default=0.25, ge=0, le=1)


class SaveFollowupRequest(BaseModel):
    customer_id: str
    scenario: str
    user_input: str
    agent_result: dict[str, Any]
    retrieved_chunks: list[dict[str, Any]] = Field(default_factory=list)
    risk_check: dict[str, Any] = Field(default_factory=dict)


app = FastAPI(title="SalesPilot AI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    settings = load_settings()
    return {
        "ok": True,
        "missing_keys": missing_required_keys(settings),
        "llm_model": settings.llm_model,
        "embedding_model": settings.embedding_model,
        "saved_count": len(load_saved_followups()),
    }


@app.get("/api/bootstrap")
def bootstrap() -> dict[str, Any]:
    settings = load_settings()
    return {
        "customers": load_customers(),
        "scenarios": SCENARIOS,
        "demo_inputs": DEMO_INPUTS,
        "settings": {
            "retrieval_top_k": settings.retrieval_top_k,
            "min_retrieval_score": settings.min_retrieval_score,
            "missing_keys": missing_required_keys(settings),
            "llm_model": settings.llm_model,
            "embedding_model": settings.embedding_model,
        },
        "saved_count": len(load_saved_followups()),
    }


@app.get("/api/customers/{customer_id}")
def customer_context(customer_id: str) -> dict[str, Any]:
    try:
        return get_customer_context(customer_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/generate")
def generate(request: GenerateRequest) -> dict[str, Any]:
    settings = load_settings()
    missing_keys = missing_required_keys(settings)
    if missing_keys:
        raise HTTPException(
            status_code=400,
            detail=f"API 未配置完整：缺少 {'、'.join(missing_keys)}",
        )
    active_settings = replace(
        settings,
        retrieval_top_k=request.top_k,
        min_retrieval_score=request.min_score,
    )

    try:
        output = run_sales_agent(
            customer_id=request.customer_id,
            scenario=request.scenario,
            user_input=request.user_input,
            settings=active_settings,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"生成失败：{exc}") from exc

    return output.model_dump()


@app.post("/api/followups")
def create_followup(request: SaveFollowupRequest) -> dict[str, Any]:
    save_followup(request.model_dump())
    saved = load_saved_followups()
    return {"ok": True, "saved_count": len(saved)}


@app.get("/api/followups")
def followups() -> dict[str, Any]:
    records = load_saved_followups()
    return {"records": records, "saved_count": len(records)}
