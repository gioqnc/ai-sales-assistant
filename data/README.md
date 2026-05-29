# Data Guide

本目录包含 SalesPilot AI MVP 的模拟数据。

## crm

- `customers.json`：客户画像、联系人、痛点和当前系统情况。
- `opportunities.json`：商机阶段、金额、竞品、风险标签和下一步动作。
- `followups.json`：历史跟进记录，用于给 Agent 提供上下文。

## knowledge

- `product_overview.md`：产品定位、核心模块、适用和不适用场景。
- `sales_sop.md`：销售流程 SOP 和阶段推进规则。
- `objection_playbook.md`：常见客户异议处理话术。
- `competitor_compare.md`：竞品对比口径。
- `case_studies.md`：客户成功案例。
- `pricing_rules.md`：报价、折扣、交付和合同风险边界。

这些文件会在后续步骤中被切分、向量化，并作为 RAG 检索来源。

