# SalesPilot AI

基于企业知识库的 AI 销售回复与跟进助手 MVP。

## 当前状态

项目骨架和模拟数据已创建，后续会按模块逐步实现：

1. 模拟 CRM 数据与企业知识库：已完成
2. RAG 检索模块：已完成
3. Agent 编排与风险规则：已完成
4. Streamlit 操作界面：已完成
5. Vue 商业化工作台：已完成
6. 测试、演示和打包：待实现

## 本地运行

### Streamlit 版本

```powershell
cd ai-sales-assistant
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```

运行前需要在 `.env` 中配置真实的大模型 API Key。Embedding 默认使用本地 Ollama 的 `bge-m3:latest`。

启动后访问：

```text
http://localhost:8501
```

### Vue 工作台版本

先启动 Python API：

```powershell
cd ai-sales-assistant
.venv\Scripts\activate
uvicorn api:app --reload --port 8000
```

再启动 Vue 前端：

```powershell
cd ai-sales-assistant\frontend
npm install
npm run dev
```

访问：

```text
http://127.0.0.1:5173
```

Vue 版本复用原有 `src/agent.py`、RAG、风险规则和本地保存逻辑，只把前端升级为更接近 B 端 SaaS 的工作台。

## 目录结构

```text
ai-sales-assistant/
  app.py
  api.py
  requirements.txt
  .env.example
  frontend/
  src/
  data/
    crm/
    knowledge/
    output/
  docs/
```

## 模拟数据

`data/crm` 中包含 3 个模拟客户、3 个商机和 3 条历史跟进记录。

`data/knowledge` 中包含产品介绍、销售 SOP、异议处理、竞品对比、客户案例和报价边界 6 类企业知识库文档。

## RAG 模块

核心文件：

- `src/text_splitter.py`：读取 Markdown 知识库并切分为 chunk。
- `src/embeddings.py`：调用 OpenAI-compatible embedding API。
- `src/rag_store.py`：构建 / 加载 Chroma 向量库，并提供检索接口。
- `src/data_loader.py`：读取模拟 CRM 数据，后续供 Agent 使用。

RAG 索引会在首次检索时自动构建。后续检索直接加载 `chroma_db`，避免每次请求重复 embedding 全部知识库。

### 本地 Ollama Embedding

Embedding 配置参考 DataAgent 的模型配置思路：通过 `baseUrl + modelName` 接入 OpenAI-compatible 服务。当前项目使用云端大模型负责生成，本地 Ollama `bge-m3` 负责知识库向量化。

当前推荐配置：

```text
EMBEDDING_BASE_URL=http://localhost:11434/v1
EMBEDDING_API_KEY=ollama
EMBEDDING_MODEL=bge-m3:latest
```

确认本地模型：

```powershell
ollama list
```

如果没有 `bge-m3:latest`，需要先拉取：

```powershell
ollama pull bge-m3
```

## Agent 模块

核心文件：

- `src/risk_rules.py`：识别报价、折扣、合同、交付周期、定制开发等高风险输入。
- `src/schemas.py`：定义并校验大模型结构化 JSON 输出。
- `src/agent.py`：编排客户上下文、RAG 检索、风险规则、Prompt、LLM 调用和结果护栏。
- `src/storage.py`：保存销售确认后的跟进记录。
- `api.py`：为 Vue 前端提供客户、场景、生成建议和保存跟进记录接口。

Agent 会在知识库检索不足时降级为人工确认，不让模型在缺少依据时自由编造。

## 操作界面

`app.py` 提供 Streamlit 销售工作台：

- 选择模拟客户和销售场景。
- 输入客户问题或沟通纪要。
- 调用 Agent 生成客户回复、引用来源、跟进记录、风险判断和主管摘要。
- 支持保存跟进记录到 `data/output/saved_followups.json`。
- 界面采用 B 端工作台布局：左侧配置、顶部状态栏、客户概览、输入区和结果分区。

如果 `.env` 缺少 API Key，界面仍可查看客户与商机数据，但不会允许生成 AI 建议。

`frontend/` 提供 Vue 3 + Vite 工作台：

- 左侧客户、场景和检索参数配置。
- 顶部模型状态和检索状态。
- 客户画像、商机详情、联系人、输入区和 AI 输出分栏展示。
- 输出区包含客户回复、回复依据、跟进记录、风险判断和主管摘要。
- 支持保存跟进记录到 `data/output/saved_followups.json`。

## 安全说明

`.env` 不应提交或打包。提交附件时只保留 `.env.example`。
