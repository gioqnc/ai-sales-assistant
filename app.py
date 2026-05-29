from __future__ import annotations

from dataclasses import replace
from html import escape
from typing import Any

import streamlit as st

from src.agent import run_sales_agent
from src.config import load_settings, missing_required_keys
from src.data_loader import get_customer_context, load_customers
from src.schemas import AgentRunOutput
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


def main() -> None:
    st.set_page_config(
        page_title="SalesPilot AI",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_style()

    settings = load_settings()
    customers = load_customers()

    sidebar_state = _render_sidebar(settings, customers)
    customer_context = get_customer_context(sidebar_state["customer_id"])
    active_settings = replace(
        settings,
        retrieval_top_k=sidebar_state["top_k"],
        min_retrieval_score=sidebar_state["min_score"],
    )
    missing_keys = missing_required_keys(active_settings)

    _render_header(
        api_ready=not missing_keys,
        scenario=sidebar_state["scenario"],
        retrieval_top_k=active_settings.retrieval_top_k,
    )

    _render_customer_snapshot(customer_context)
    user_input = _render_input_area(sidebar_state["scenario"])

    generate_disabled = bool(missing_keys) or not user_input.strip()

    if missing_keys:
        _notice(
            "API 未配置完整",
            "缺少 "
            + "、".join(missing_keys)
            + "。请按 .env.example 配置后再生成。",
            level="warning",
        )

    action_cols = st.columns([1.2, 1, 4])
    with action_cols[0]:
        generate_clicked = st.button(
            "生成建议",
            type="primary",
            use_container_width=True,
            disabled=generate_disabled,
        )
    with action_cols[1]:
        if st.button("清空结果", use_container_width=True):
            st.session_state.pop("agent_output", None)
            st.session_state.pop("last_input", None)
            st.rerun()

    if generate_clicked:
        with st.spinner("正在检索知识库并生成销售建议..."):
            try:
                st.session_state["agent_output"] = run_sales_agent(
                    customer_id=sidebar_state["customer_id"],
                    user_input=user_input,
                    scenario=sidebar_state["scenario"],
                    settings=active_settings,
                )
                st.session_state["last_input"] = user_input
            except Exception as exc:
                st.error(f"生成失败：{exc}")

    output = st.session_state.get("agent_output")
    if output:
        _render_agent_output(
            output,
            customer_id=sidebar_state["customer_id"],
            scenario=sidebar_state["scenario"],
            user_input=st.session_state.get("last_input", user_input),
        )
    else:
        _render_empty_state()


def _render_sidebar(settings: Any, customers: list[dict[str, Any]]) -> dict[str, Any]:
    with st.sidebar:
        st.markdown("### SalesPilot AI")
        st.caption("销售场景与检索配置")

        customer_options = {
            f"{customer['name']}｜{customer['industry']}": customer["customer_id"]
            for customer in customers
        }
        selected_customer = st.selectbox(
            "客户",
            options=list(customer_options.keys()),
        )
        scenario = st.selectbox("场景", options=SCENARIOS)

        st.divider()
        st.markdown("**检索参数**")
        top_k = st.slider(
            "召回片段数",
            min_value=3,
            max_value=8,
            value=int(settings.retrieval_top_k),
            step=1,
        )
        min_score = st.slider(
            "最低相关度",
            min_value=0.0,
            max_value=0.8,
            value=float(settings.min_retrieval_score),
            step=0.05,
        )

        st.divider()
        st.markdown("**模型状态**")
        missing_keys = missing_required_keys(settings)
        if missing_keys:
            st.error("API 未就绪")
            for key in missing_keys:
                st.caption(f"缺少 {key}")
        else:
            st.success("API 已配置")
            st.caption(f"LLM：{settings.llm_model}")
            st.caption(f"Embedding：{settings.embedding_model}")

    return {
        "customer_id": customer_options[selected_customer],
        "scenario": scenario,
        "top_k": top_k,
        "min_score": min_score,
    }


def _render_customer_snapshot(customer_context: dict[str, Any]) -> None:
    customer = customer_context["customer"]
    opportunity = _first_or_empty(customer_context["opportunities"])
    followup = _first_or_empty(customer_context["followups"])

    st.markdown("#### 客户与商机")
    metric_cols = st.columns(4)
    with metric_cols[0]:
        _metric_card("客户", customer["name"], customer.get("region", ""))
    with metric_cols[1]:
        _metric_card("行业", customer["industry"], customer.get("size", ""))
    with metric_cols[2]:
        _metric_card("销售团队", f"{customer['sales_team_size']} 人", "当前团队规模")
    with metric_cols[3]:
        _metric_card("商机阶段", opportunity.get("stage", "待确认"), opportunity.get("amount", ""))

    left, right = st.columns([1.08, 1])
    with left:
        with st.container(border=True):
            st.markdown("**客户痛点**")
            for item in customer.get("pain_points", []):
                st.markdown(f"<div class='list-row'>{escape(item)}</div>", unsafe_allow_html=True)

    with right:
        with st.container(border=True):
            st.markdown("**当前商机**")
            _kv("金额范围", opportunity.get("amount", "待确认"))
            _kv("竞品情况", opportunity.get("competitor", "待确认"))
            _kv("下一步", opportunity.get("next_step", "待确认"))
            if followup:
                st.markdown(
                    f"<div class='muted-block'>最近跟进：{escape(followup.get('summary', ''))}</div>",
                    unsafe_allow_html=True,
                )


def _render_input_area(scenario: str) -> str:
    st.markdown("#### 客户输入")
    if "sales_input" not in st.session_state:
        st.session_state["sales_input"] = DEMO_INPUTS[scenario]

    with st.container(border=True):
        input_head_left, input_head_right = st.columns([4, 1])
        with input_head_left:
            st.caption(f"当前场景：{scenario}")
        with input_head_right:
            use_demo = st.button("填入演示输入", use_container_width=True)
        if use_demo:
            st.session_state["sales_input"] = DEMO_INPUTS[scenario]

        return st.text_area(
            "客户问题或沟通记录",
            key="sales_input",
            height=150,
            label_visibility="collapsed",
            placeholder="粘贴客户问题、微信沟通内容、电话纪要或拜访记录。",
        )


def _render_agent_output(
    output: AgentRunOutput,
    customer_id: str,
    scenario: str,
    user_input: str,
) -> None:
    result = output.result

    st.markdown("#### AI 输出")
    _render_result_summary(output)
    tabs = st.tabs(["客户回复", "回复依据", "跟进记录", "风险判断", "主管摘要"])

    with tabs[0]:
        left, right = st.columns([1.25, 0.75])
        with left:
            with st.container(border=True):
                st.markdown("**推荐客户回复**")
                st.write(result.customer_reply)
        with right:
            with st.container(border=True):
                st.markdown("**回复策略**")
                st.write(result.reply_strategy)

    with tabs[1]:
        cite_col, retrieve_col = st.columns([0.85, 1.15])
        with cite_col:
            with st.container(border=True):
                st.markdown("**模型引用来源**")
                if result.cited_sources:
                    for source in result.cited_sources:
                        _source_row(source.source, source.chunk_id, source.reason)
                else:
                    _notice("缺少有效引用", "模型输出没有有效引用来源，已标记为需要人工确认。", level="warning")

        with retrieve_col:
            with st.container(border=True):
                st.markdown("**RAG 召回片段**")
                for chunk in output.retrieved_chunks:
                    with st.expander(
                        f"{chunk['source']} / {chunk['chunk_id']} / score {chunk['score']}"
                    ):
                        st.caption(chunk["title"])
                        st.write(chunk["content"])

    with tabs[2]:
        record = result.followup_record
        record_cols = st.columns(2)
        with record_cols[0]:
            with st.container(border=True):
                st.markdown("**客户侧信息**")
                _kv("客户需求", record.customer_need)
                _kv("客户异议", record.customer_objection)
                _kv("商机阶段", record.opportunity_stage)
        with record_cols[1]:
            with st.container(border=True):
                st.markdown("**行动记录**")
                _kv("沟通摘要", record.communication_summary)
                _kv("下一步动作", record.next_step)
                _kv("建议跟进日期", record.next_followup_date)

        if st.button("保存跟进记录", type="primary"):
            save_followup(
                {
                    "customer_id": customer_id,
                    "scenario": scenario,
                    "user_input": user_input,
                    "agent_result": result.model_dump(),
                    "retrieved_chunks": output.retrieved_chunks,
                    "risk_check": output.risk_check,
                }
            )
            st.success("跟进记录已保存。")

    with tabs[3]:
        risk_cols = st.columns([0.7, 1.3])
        with risk_cols[0]:
            with st.container(border=True):
                st.markdown("**风险状态**")
                _risk_badge(result.risk_level)
                st.write("人工确认：", "需要" if result.need_human_review else "不需要")
        with risk_cols[1]:
            with st.container(border=True):
                st.markdown("**风险原因**")
                if result.risk_reasons:
                    for reason in result.risk_reasons:
                        st.markdown(f"<div class='list-row'>{escape(reason)}</div>", unsafe_allow_html=True)
                else:
                    st.write("暂无明显风险。")

                st.markdown("**下一步行动**")
                for action in result.next_actions:
                    st.markdown(f"<div class='list-row'>{escape(action)}</div>", unsafe_allow_html=True)

    with tabs[4]:
        saved = load_saved_followups()
        with st.container(border=True):
            st.markdown("**主管视角摘要**")
            st.write(_build_manager_summary(saved, output))
            st.caption(f"已保存跟进记录数量：{len(saved)}")


def _render_empty_state() -> None:
    st.markdown("#### 待生成")
    _notice("等待输入", "选择客户和场景，输入客户问题后生成销售建议。", level="info")


def _build_manager_summary(
    saved_records: list[dict[str, Any]],
    current_output: AgentRunOutput,
) -> str:
    high_risk_count = sum(
        1
        for record in saved_records
        if record.get("agent_result", {}).get("risk_level") == "high"
    )
    current = current_output.result
    return (
        f"当前商机风险等级为 {current.risk_level}。"
        f"本次建议下一步为：{'；'.join(current.next_actions) or '待确认'}。"
        f"历史已保存记录中，高风险记录 {high_risk_count} 条。"
        "主管应优先关注需要人工确认的报价、交付周期、合同和定制化承诺问题。"
    )


def _first_or_empty(items: list[dict[str, Any]]) -> dict[str, Any]:
    return items[0] if items else {}


def _render_header(
    api_ready: bool,
    scenario: str,
    retrieval_top_k: int,
) -> None:
    status = "API 已配置" if api_ready else "API 未配置"
    status_class = "status-ok" if api_ready else "status-warn"
    st.markdown(
        f"""
        <div class="app-header">
          <div>
            <div class="eyebrow">SalesPilot AI</div>
            <h1>AI 销售赋能助手</h1>
            <p>基于企业知识库生成客户回复、跟进记录和商机风险建议。</p>
          </div>
          <div class="header-meta">
            <span class="status-pill {status_class}">{escape(status)}</span>
            <span class="status-pill">场景：{escape(scenario)}</span>
            <span class="status-pill">TopK：{retrieval_top_k}</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_result_summary(output: AgentRunOutput) -> None:
    result = output.result
    risk_label = {
        "low": "低风险",
        "medium": "中风险",
        "high": "高风险",
    }.get(result.risk_level, result.risk_level)
    review_label = "需要人工确认" if result.need_human_review else "可由销售确认"
    summary_cols = st.columns(4)
    with summary_cols[0]:
        _metric_card("风险等级", risk_label, "规则 + 模型综合判断")
    with summary_cols[1]:
        _metric_card("引用来源", f"{len(result.cited_sources)} 条", "模型有效引用")
    with summary_cols[2]:
        _metric_card("召回片段", f"{len(output.retrieved_chunks)} 条", "RAG TopK")
    with summary_cols[3]:
        _metric_card("审核状态", review_label, "输出护栏")


def _metric_card(label: str, value: str, caption: str = "") -> None:
    st.markdown(
        f"""
        <div class="metric-card">
          <div class="metric-label">{escape(str(label))}</div>
          <div class="metric-value">{escape(str(value))}</div>
          <div class="metric-caption">{escape(str(caption))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _kv(label: str, value: Any) -> None:
    st.markdown(
        f"""
        <div class="kv-row">
          <span>{escape(str(label))}</span>
          <strong>{escape(str(value))}</strong>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _source_row(source: str, chunk_id: str, reason: str) -> None:
    st.markdown(
        f"""
        <div class="source-row">
          <div><strong>{escape(source)}</strong><span>{escape(chunk_id)}</span></div>
          <p>{escape(reason or "用于支撑当前回复")}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _risk_badge(level: str) -> None:
    label = {
        "low": "低风险",
        "medium": "中风险",
        "high": "高风险",
    }.get(level, level)
    st.markdown(
        f"<div class='risk-badge risk-{escape(level)}'>{escape(label)}</div>",
        unsafe_allow_html=True,
    )


def _notice(title: str, body: str, level: str = "info") -> None:
    st.markdown(
        f"""
        <div class="notice notice-{escape(level)}">
          <strong>{escape(title)}</strong>
          <span>{escape(body)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _inject_style() -> None:
    st.markdown(
        """
        <style>
        :root {
            --bg: #f6f8fb;
            --panel: #ffffff;
            --line: #e5e7eb;
            --text: #111827;
            --muted: #64748b;
            --blue: #2563eb;
            --green: #0f766e;
            --amber: #b45309;
            --red: #b91c1c;
        }
        .stApp {
            background: var(--bg);
            color: var(--text);
        }
        .block-container {
            padding-top: 1.25rem;
            padding-bottom: 2rem;
            max-width: 1240px;
        }
        section[data-testid="stSidebar"] {
            background: #ffffff;
            border-right: 1px solid var(--line);
        }
        h1, h2, h3, h4 {
            letter-spacing: 0;
        }
        .app-header {
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 1rem;
            background: #ffffff;
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 1.1rem 1.2rem;
            margin-bottom: 1rem;
        }
        .app-header h1 {
            margin: 0.1rem 0 0.35rem 0;
            font-size: 1.55rem;
            line-height: 1.25;
            font-weight: 750;
        }
        .app-header p {
            color: var(--muted);
            margin: 0;
            font-size: 0.95rem;
        }
        .eyebrow {
            color: var(--blue);
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
        }
        .header-meta {
            display: flex;
            justify-content: flex-end;
            flex-wrap: wrap;
            gap: 0.45rem;
            min-width: 280px;
        }
        .status-pill {
            display: inline-flex;
            align-items: center;
            min-height: 28px;
            padding: 0.25rem 0.55rem;
            border: 1px solid var(--line);
            border-radius: 999px;
            background: #f8fafc;
            color: #334155;
            font-size: 0.78rem;
            font-weight: 650;
            white-space: nowrap;
        }
        .status-ok {
            color: var(--green);
            border-color: #99f6e4;
            background: #f0fdfa;
        }
        .status-warn {
            color: var(--amber);
            border-color: #fde68a;
            background: #fffbeb;
        }
        .metric-card {
            background: var(--panel);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 0.85rem 0.95rem;
            min-height: 96px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            margin-bottom: 0.35rem;
        }
        .metric-label {
            color: var(--muted);
            font-size: 0.78rem;
            font-weight: 650;
        }
        .metric-value {
            color: var(--text);
            font-size: 1.08rem;
            line-height: 1.25;
            font-weight: 760;
            margin-top: 0.25rem;
            overflow-wrap: anywhere;
        }
        .metric-caption {
            color: #94a3b8;
            font-size: 0.76rem;
            margin-top: 0.25rem;
        }
        .kv-row {
            display: grid;
            grid-template-columns: 88px 1fr;
            gap: 0.8rem;
            align-items: start;
            border-top: 1px solid #f1f5f9;
            padding: 0.55rem 0;
        }
        .kv-row:first-of-type {
            border-top: 0;
        }
        .kv-row span {
            color: var(--muted);
            font-size: 0.82rem;
        }
        .kv-row strong {
            color: var(--text);
            font-size: 0.9rem;
            font-weight: 600;
            overflow-wrap: anywhere;
        }
        .list-row {
            padding: 0.48rem 0;
            border-top: 1px solid #f1f5f9;
            color: #334155;
            font-size: 0.92rem;
            line-height: 1.5;
        }
        .list-row:first-of-type {
            border-top: 0;
        }
        .muted-block {
            margin-top: 0.6rem;
            padding: 0.65rem;
            background: #f8fafc;
            border: 1px solid #e5e7eb;
            border-radius: 8px;
            color: #64748b;
            font-size: 0.84rem;
            line-height: 1.55;
        }
        .source-row {
            border: 1px solid #e5e7eb;
            border-radius: 8px;
            padding: 0.7rem;
            margin-bottom: 0.55rem;
            background: #ffffff;
        }
        .source-row div {
            display: flex;
            justify-content: space-between;
            gap: 0.75rem;
            color: #0f172a;
            font-size: 0.88rem;
        }
        .source-row span {
            color: #64748b;
            font-size: 0.78rem;
            white-space: nowrap;
        }
        .source-row p {
            margin: 0.35rem 0 0 0;
            color: #64748b;
            font-size: 0.84rem;
            line-height: 1.45;
        }
        .risk-badge {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            min-width: 96px;
            border-radius: 999px;
            padding: 0.45rem 0.75rem;
            font-weight: 760;
            font-size: 0.9rem;
            margin-bottom: 0.8rem;
        }
        .risk-low {
            color: var(--green);
            background: #f0fdfa;
            border: 1px solid #99f6e4;
        }
        .risk-medium {
            color: var(--amber);
            background: #fffbeb;
            border: 1px solid #fde68a;
        }
        .risk-high {
            color: var(--red);
            background: #fef2f2;
            border: 1px solid #fecaca;
        }
        .notice {
            display: flex;
            flex-direction: column;
            gap: 0.2rem;
            border-radius: 8px;
            border: 1px solid var(--line);
            padding: 0.75rem 0.85rem;
            margin: 0.45rem 0 0.75rem 0;
            background: #ffffff;
        }
        .notice strong {
            font-size: 0.9rem;
        }
        .notice span {
            color: var(--muted);
            font-size: 0.86rem;
            line-height: 1.45;
        }
        .notice-info {
            border-color: #bfdbfe;
            background: #eff6ff;
        }
        .notice-warning {
            border-color: #fde68a;
            background: #fffbeb;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.25rem;
            border-bottom: 1px solid var(--line);
        }
        .stTabs [data-baseweb="tab"] {
            height: 2.5rem;
            padding-left: 0.9rem;
            padding-right: 0.9rem;
            font-weight: 650;
        }
        .stButton > button {
            border-radius: 8px;
            min-height: 2.5rem;
            font-weight: 700;
        }
        textarea {
            border-radius: 8px !important;
            border-color: #cbd5e1 !important;
        }
        @media (max-width: 760px) {
            .app-header {
                flex-direction: column;
            }
            .header-meta {
                min-width: 0;
                justify-content: flex-start;
            }
            .kv-row {
                grid-template-columns: 1fr;
                gap: 0.2rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
