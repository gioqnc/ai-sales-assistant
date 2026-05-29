<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import {
  AlertTriangle,
  BadgeCheck,
  BookOpenCheck,
  BriefcaseBusiness,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  DatabaseZap,
  FileText,
  Loader2,
  MessageSquareText,
  Save,
  Send,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Target,
  Users,
} from 'lucide-vue-next'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const loading = ref(true)
const generating = ref(false)
const saving = ref(false)
const error = ref('')
const saveMessage = ref('')
const activeTab = ref('reply')
const bootstrap = ref({
  customers: [],
  scenarios: [],
  demo_inputs: {},
  settings: {},
  saved_count: 0,
})
const customerContext = ref(null)
const output = ref(null)

const form = reactive({
  customer_id: '',
  scenario: '',
  top_k: 5,
  min_score: 0.25,
  user_input: '',
})

const customers = computed(() => bootstrap.value.customers || [])
const scenarios = computed(() => bootstrap.value.scenarios || [])
const settings = computed(() => bootstrap.value.settings || {})
const selectedCustomer = computed(() => customerContext.value?.customer || {})
const selectedOpportunity = computed(
  () => customerContext.value?.opportunities?.[0] || {},
)
const recentFollowup = computed(() => customerContext.value?.followups?.[0] || null)
const contacts = computed(() => selectedCustomer.value.contacts || [])
const missingKeys = computed(() => settings.value.missing_keys || [])
const apiReady = computed(() => missingKeys.value.length === 0)
const result = computed(() => output.value?.result || null)
const retrievedChunks = computed(() => output.value?.retrieved_chunks || [])

const riskMeta = computed(() => {
  const level = result.value?.risk_level || 'low'
  return {
    low: { label: '低风险', className: 'risk-low' },
    medium: { label: '中风险', className: 'risk-medium' },
    high: { label: '高风险', className: 'risk-high' },
  }[level] || { label: level, className: 'risk-low' }
})

const managerSummary = computed(() => {
  if (!result.value) return '暂无主管摘要。'
  const actions = result.value.next_actions?.join('；') || '待确认'
  return `当前商机风险等级为 ${riskMeta.value.label}。本次建议下一步为：${actions}。主管应优先关注报价、交付周期、合同与定制化承诺问题。`
})

const businessMetrics = computed(() => [
  {
    label: '销售团队',
    value: selectedCustomer.value.sales_team_size
      ? `${selectedCustomer.value.sales_team_size} 人`
      : '待确认',
    detail: selectedCustomer.value.region || '区域待确认',
    icon: Users,
  },
  {
    label: '商机金额',
    value: selectedOpportunity.value.amount || '待确认',
    detail: selectedOpportunity.value.stage || '阶段待确认',
    icon: BriefcaseBusiness,
  },
  {
    label: '引用来源',
    value: result.value ? `${result.value.cited_sources?.length || 0} 条` : '未生成',
    detail: '模型有效引用',
    icon: BookOpenCheck,
  },
  {
    label: '保存记录',
    value: `${bootstrap.value.saved_count || 0} 条`,
    detail: '本地跟进沉淀',
    icon: ClipboardCheck,
  },
])

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(payload.detail || '请求失败')
  }
  return payload
}

async function loadBootstrap() {
  loading.value = true
  error.value = ''
  try {
    const payload = await request('/api/bootstrap')
    bootstrap.value = payload
    form.customer_id = payload.customers?.[0]?.customer_id || ''
    form.scenario = payload.scenarios?.[0] || ''
    form.top_k = payload.settings?.retrieval_top_k || 5
    form.min_score = payload.settings?.min_retrieval_score ?? 0.25
    form.user_input = payload.demo_inputs?.[form.scenario] || ''
    await loadCustomer()
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

async function loadCustomer() {
  if (!form.customer_id) return
  customerContext.value = await request(`/api/customers/${form.customer_id}`)
}

function fillDemo() {
  form.user_input = bootstrap.value.demo_inputs?.[form.scenario] || ''
}

async function generate() {
  if (!form.user_input.trim() || generating.value) return
  generating.value = true
  error.value = ''
  saveMessage.value = ''
  try {
    output.value = await request('/api/generate', {
      method: 'POST',
      body: JSON.stringify(form),
    })
    activeTab.value = 'reply'
  } catch (err) {
    error.value = err.message
  } finally {
    generating.value = false
  }
}

async function saveRecord() {
  if (!output.value || saving.value) return
  saving.value = true
  error.value = ''
  saveMessage.value = ''
  try {
    const payload = await request('/api/followups', {
      method: 'POST',
      body: JSON.stringify({
        customer_id: form.customer_id,
        scenario: form.scenario,
        user_input: form.user_input,
        agent_result: output.value.result,
        retrieved_chunks: output.value.retrieved_chunks,
        risk_check: output.value.risk_check,
      }),
    })
    bootstrap.value.saved_count = payload.saved_count
    saveMessage.value = '跟进记录已保存'
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

watch(
  () => form.customer_id,
  async () => {
    error.value = ''
    output.value = null
    saveMessage.value = ''
    try {
      await loadCustomer()
    } catch (err) {
      error.value = err.message
    }
  },
)

watch(
  () => form.scenario,
  () => {
    fillDemo()
    output.value = null
    saveMessage.value = ''
  },
)

onMounted(loadBootstrap)
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">
          <Sparkles :size="20" />
        </div>
        <div>
          <strong>SalesPilot AI</strong>
          <span>销售智能工作台</span>
        </div>
      </div>

      <div class="status-strip" :class="{ ready: apiReady }">
        <CheckCircle2 v-if="apiReady" :size="18" />
        <AlertTriangle v-else :size="18" />
        <div>
          <strong>{{ apiReady ? 'API 已就绪' : 'API 未就绪' }}</strong>
          <span>{{ apiReady ? settings.llm_model : missingKeys.join('、') }}</span>
        </div>
      </div>

      <div class="side-section">
        <label for="customer">客户</label>
        <select id="customer" v-model="form.customer_id">
          <option
            v-for="customer in customers"
            :key="customer.customer_id"
            :value="customer.customer_id"
          >
            {{ customer.name }}｜{{ customer.industry }}
          </option>
        </select>
      </div>

      <div class="side-section">
        <label for="scenario">场景</label>
        <select id="scenario" v-model="form.scenario">
          <option v-for="scenario in scenarios" :key="scenario" :value="scenario">
            {{ scenario }}
          </option>
        </select>
      </div>

      <div class="side-section range-stack">
        <div class="section-heading">
          <SlidersHorizontal :size="17" />
          <span>检索参数</span>
        </div>
        <label for="topK">召回片段数：{{ form.top_k }}</label>
        <input id="topK" v-model.number="form.top_k" type="range" min="3" max="8" step="1" />
        <label for="minScore">最低相关度：{{ form.min_score.toFixed(2) }}</label>
        <input
          id="minScore"
          v-model.number="form.min_score"
          type="range"
          min="0"
          max="0.8"
          step="0.05"
        />
      </div>
    </aside>

    <main class="workspace">
      <header class="topbar">
        <div>
          <span class="eyebrow">Enterprise Sales Copilot</span>
          <h1>AI 销售赋能助手</h1>
        </div>
        <div class="topbar-actions">
          <span class="pill">
            <DatabaseZap :size="16" />
            {{ settings.embedding_model || 'Embedding 待配置' }}
          </span>
          <span class="pill accent">
            <ShieldCheck :size="16" />
            TopK {{ form.top_k }}
          </span>
        </div>
      </header>

      <div v-if="loading" class="loading-state">
        <Loader2 class="spin" :size="24" />
        <span>正在加载工作台</span>
      </div>

      <template v-else>
        <div v-if="error" class="alert">
          <AlertTriangle :size="18" />
          <span>{{ error }}</span>
        </div>

        <section class="metrics-grid">
          <article v-for="item in businessMetrics" :key="item.label" class="metric-panel">
            <component :is="item.icon" :size="20" />
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
            <small>{{ item.detail }}</small>
          </article>
        </section>

        <section class="overview-grid">
          <article class="panel account-panel">
            <div class="panel-title">
              <Building2 :size="19" />
              <h2>{{ selectedCustomer.name || '客户待选择' }}</h2>
            </div>
            <div class="summary-line">
              {{ selectedCustomer.industry }} · {{ selectedCustomer.size }} ·
              {{ selectedCustomer.current_system }}
            </div>
            <div class="tag-row">
              <span v-for="point in selectedCustomer.pain_points" :key="point">
                {{ point }}
              </span>
            </div>
          </article>

          <article class="panel opportunity-panel">
            <div class="panel-title">
              <Target :size="19" />
              <h2>{{ selectedOpportunity.title || '商机待确认' }}</h2>
            </div>
            <dl class="detail-list">
              <div>
                <dt>决策流程</dt>
                <dd>{{ selectedOpportunity.decision_process || '待确认' }}</dd>
              </div>
              <div>
                <dt>竞品情况</dt>
                <dd>{{ selectedOpportunity.competitor || '待确认' }}</dd>
              </div>
              <div>
                <dt>下一步</dt>
                <dd>{{ selectedOpportunity.next_step || '待确认' }}</dd>
              </div>
            </dl>
          </article>
        </section>

        <section class="work-grid">
          <article class="panel composer-panel">
            <div class="panel-title split">
              <div>
                <MessageSquareText :size="19" />
                <h2>客户输入</h2>
              </div>
              <button class="ghost-button" type="button" @click="fillDemo">
                <FileText :size="16" />
                演示输入
              </button>
            </div>

            <textarea
              v-model="form.user_input"
              rows="10"
              placeholder="粘贴客户问题、微信沟通内容、电话纪要或拜访记录。"
            />

            <div class="action-row">
              <button
                class="primary-button"
                type="button"
                :disabled="!form.user_input.trim() || generating || !apiReady"
                @click="generate"
              >
                <Loader2 v-if="generating" class="spin" :size="18" />
                <Send v-else :size="18" />
                {{ generating ? '生成中' : '生成建议' }}
              </button>
              <button
                class="secondary-button"
                type="button"
                :disabled="!output || saving"
                @click="saveRecord"
              >
                <Loader2 v-if="saving" class="spin" :size="18" />
                <Save v-else :size="18" />
                保存记录
              </button>
            </div>

            <div v-if="saveMessage" class="success-note">
              <BadgeCheck :size="17" />
              <span>{{ saveMessage }}</span>
            </div>

            <div class="contacts">
              <div v-for="contact in contacts" :key="contact.name" class="contact-row">
                <strong>{{ contact.name }}</strong>
                <span>{{ contact.role }} · {{ contact.influence }}</span>
              </div>
            </div>
          </article>

          <article class="panel result-panel">
            <div class="panel-title split">
              <div>
                <Sparkles :size="19" />
                <h2>AI 输出</h2>
              </div>
              <span v-if="result" class="risk-badge" :class="riskMeta.className">
                {{ riskMeta.label }}
              </span>
            </div>

            <div v-if="!result" class="empty-result">
              <BookOpenCheck :size="26" />
              <strong>等待生成</strong>
              <span>选择客户和场景后生成销售建议。</span>
            </div>

            <template v-else>
              <div class="tab-list">
                <button
                  v-for="tab in [
                    ['reply', '客户回复'],
                    ['basis', '回复依据'],
                    ['record', '跟进记录'],
                    ['risk', '风险判断'],
                    ['manager', '主管摘要'],
                  ]"
                  :key="tab[0]"
                  type="button"
                  :class="{ active: activeTab === tab[0] }"
                  @click="activeTab = tab[0]"
                >
                  {{ tab[1] }}
                </button>
              </div>

              <div v-if="activeTab === 'reply'" class="tab-content">
                <div class="content-block">
                  <span>推荐客户回复</span>
                  <p>{{ result.customer_reply }}</p>
                </div>
                <div class="content-block muted">
                  <span>回复策略</span>
                  <p>{{ result.reply_strategy }}</p>
                </div>
              </div>

              <div v-if="activeTab === 'basis'" class="tab-content two-col">
                <div class="content-block">
                  <span>模型引用来源</span>
                  <div
                    v-for="source in result.cited_sources"
                    :key="`${source.source}-${source.chunk_id}`"
                    class="source-item"
                  >
                    <strong>{{ source.source }}</strong>
                    <small>{{ source.chunk_id }}</small>
                    <p>{{ source.reason || '用于支撑当前回复' }}</p>
                  </div>
                  <p v-if="!result.cited_sources.length">模型输出缺少有效引用来源。</p>
                </div>
                <div class="content-block">
                  <span>RAG 召回片段</span>
                  <details
                    v-for="chunk in retrievedChunks"
                    :key="chunk.chunk_id"
                    class="chunk-item"
                  >
                    <summary>
                      {{ chunk.source }} / {{ chunk.chunk_id }} / score {{ chunk.score }}
                    </summary>
                    <p>{{ chunk.content }}</p>
                  </details>
                </div>
              </div>

              <div v-if="activeTab === 'record'" class="tab-content two-col">
                <dl class="detail-list stacked">
                  <div>
                    <dt>客户需求</dt>
                    <dd>{{ result.followup_record.customer_need }}</dd>
                  </div>
                  <div>
                    <dt>客户异议</dt>
                    <dd>{{ result.followup_record.customer_objection }}</dd>
                  </div>
                  <div>
                    <dt>商机阶段</dt>
                    <dd>{{ result.followup_record.opportunity_stage }}</dd>
                  </div>
                </dl>
                <dl class="detail-list stacked">
                  <div>
                    <dt>沟通摘要</dt>
                    <dd>{{ result.followup_record.communication_summary }}</dd>
                  </div>
                  <div>
                    <dt>下一步动作</dt>
                    <dd>{{ result.followup_record.next_step }}</dd>
                  </div>
                  <div>
                    <dt>建议日期</dt>
                    <dd>{{ result.followup_record.next_followup_date }}</dd>
                  </div>
                </dl>
              </div>

              <div v-if="activeTab === 'risk'" class="tab-content two-col">
                <div class="content-block">
                  <span>风险原因</span>
                  <ul class="clean-list">
                    <li v-for="reason in result.risk_reasons" :key="reason">{{ reason }}</li>
                    <li v-if="!result.risk_reasons.length">暂无明显风险。</li>
                  </ul>
                </div>
                <div class="content-block">
                  <span>下一步行动</span>
                  <ul class="clean-list">
                    <li v-for="action in result.next_actions" :key="action">{{ action }}</li>
                  </ul>
                </div>
              </div>

              <div v-if="activeTab === 'manager'" class="tab-content">
                <div class="content-block">
                  <span>主管视角摘要</span>
                  <p>{{ managerSummary }}</p>
                </div>
                <div v-if="recentFollowup" class="content-block muted">
                  <span>最近历史跟进</span>
                  <p>{{ recentFollowup.summary }}</p>
                </div>
              </div>
            </template>
          </article>
        </section>
      </template>
    </main>
  </div>
</template>
