<template>
  <div class="workbench page">
    <div class="page-header">
      <div>
        <h2 class="page-title">复盘工作台</h2>
        <p class="page-sub">{{ report ? `${report.report_date} ${report.weekday}` : '加载中...' }}</p>
      </div>
      <div class="header-actions">
        <el-button size="small" @click="goAssistant">
          <el-icon style="margin-right:4px"><ChatDotRound /></el-icon>AI 助手
        </el-button>
        <el-button size="small" @click="goScreening">
          <el-icon style="margin-right:4px"><Search /></el-icon>策略筛选
        </el-button>
        <el-button size="small" @click="goIntraday">
          <el-icon style="margin-right:4px"><Odometer /></el-icon>盘中监控
        </el-button>
        <el-button type="primary" size="small" @click="goImport">
          <el-icon style="margin-right:4px"><Upload /></el-icon>导入对账单
        </el-button>
        <el-button size="small" :loading="generating" @click="onGenerate">重新生成</el-button>
      </div>
    </div>

    <el-skeleton :loading="loading" animated :rows="6" v-if="loading" />

    <template v-else-if="report">
      <div class="comment-card">
        <span class="comment-icon">💬</span>
        <span class="comment-text">{{ report.comment }}</span>
      </div>

      <div class="stat-grid">
        <div class="stat-card">
          <span class="stat-label">总资产</span>
          <span class="stat-value" :class="pnl.total_assets >= 0 ? 'up' : 'down'">¥{{ fmt(pnl.total_assets) }}</span>
        </div>
        <div class="stat-card">
          <span class="stat-label">今日盈亏</span>
          <span class="stat-value" :class="pnl.today_pnl >= 0 ? 'up' : 'down'">{{ fmtSigned(pnl.today_pnl) }}</span>
        </div>
        <div class="stat-card">
          <span class="stat-label">已实现</span>
          <span class="stat-value" :class="pnl.realized_pnl >= 0 ? 'up' : 'down'">{{ fmtSigned(pnl.realized_pnl) }}</span>
        </div>
        <div class="stat-card">
          <span class="stat-label">风险预警</span>
          <span class="stat-value" :class="sec.risks.length ? 'warn' : ''">{{ sec.risks.length }} 条</span>
        </div>
      </div>

      <div class="section-card">
        <h3 class="section-title">① 今日操作</h3>
        <template v-if="sec.trades.length">
          <div v-for="t in sec.trades" :key="t.id" class="trade-row">
            <el-tag :type="t.action === 'buy' ? 'danger' : 'success'" size="small" effect="dark">
              {{ t.action === 'buy' ? '买' : '卖' }}
            </el-tag>
            <span class="trade-name">{{ t.stock_name }}</span>
            <span class="trade-detail">{{ t.stock_code }} · {{ t.quantity }}股 @ {{ t.price }} · 费{{ t.fee }}</span>
            <el-tag v-if="!t.has_plan" type="warning" size="small">计划外</el-tag>
          </div>
        </template>
        <el-empty v-else description="今日无交易" :image-size="50" />
      </div>

      <div class="section-card">
        <h3 class="section-title">③ 风险预警</h3>
        <template v-if="sec.risks.length">
          <div v-for="(r, i) in sec.risks" :key="i" class="risk-row">
            <span class="risk-dot" />{{ r.stock_name }}({{ r.stock_code }})
            <span class="risk-detail">{{ r.detail }}</span>
          </div>
        </template>
        <el-empty v-else description="无风险预警" :image-size="50" />
      </div>

      <div class="section-card">
        <h3 class="section-title">⑤ 错误识别</h3>
        <template v-if="sec.errors.length">
          <div v-for="(e, i) in sec.errors" :key="i" class="error-row">
            <el-tag type="danger" size="small">{{ e.type }}</el-tag>
            <span class="error-detail">{{ e.detail }}</span>
          </div>
        </template>
        <el-empty v-else description="今日无错误操作" :image-size="50" />
      </div>

      <div class="grid-2">
        <div class="section-card">
          <h3 class="section-title">④ T+N 命中</h3>
          <template v-if="sec.tn_hits.length">
            <div v-for="(h, i) in sec.tn_hits" :key="i" class="hit-row">
              <span class="hit-emoji">{{ h.verdict === 'hit' ? '🎯' : '❌' }}</span>
              {{ h.stock_name }}({{ h.stock_code }}) {{ signed(h.return_rate) }}%
            </div>
          </template>
          <el-empty v-else description="暂无结算" :image-size="50" />
        </div>
        <div class="section-card">
          <h3 class="section-title">⑥ 明日建议</h3>
          <template v-if="sec.suggestions.length">
            <div v-for="(s, i) in sec.suggestions" :key="i" class="sug-row">
              <el-tag size="small" type="warning">{{ s.action }}</el-tag>
              <span class="sug-detail">{{ s.stock_name }}：{{ s.detail }}</span>
            </div>
          </template>
          <el-empty v-else description="暂无建议" :image-size="50" />
        </div>
      </div>

      <div v-if="history.length" class="section-card history-card">
        <h3 class="section-title">历史日报</h3>
        <el-timeline>
          <el-timeline-item v-for="h in history" :key="h.report_date" :timestamp="h.report_date">
            <span class="history-item" @click="loadHistoryReport(h.report_date)">{{ h.report_date }}</span>
          </el-timeline-item>
        </el-timeline>
      </div>
    </template>

    <el-empty v-else description="暂无日报数据" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Upload, Odometer, ChatDotRound, Search } from '@element-plus/icons-vue'
import { getDailyReport, generateReport, listReports } from '../api/report'

const router = useRouter()
const loading = ref(true)
const generating = ref(false)
const report = ref(null)
const history = ref([])

const pnl = computed(() => report.value?.sections?.pnl || {})
const sec = computed(() => report.value?.sections || {})

const fmt = (v) => (v == null ? '-' : Number(v).toLocaleString('zh-CN', { minimumFractionDigits: 2 }))
const fmtSigned = (v) => (v == null ? '-' : `${v >= 0 ? '+' : ''}${Number(v).toFixed(2)}`)
const signed = (v) => (v >= 0 ? `+${v}` : `${v}`)

const loadReport = async () => {
  loading.value = true
  try {
    const today = new Date().toISOString().slice(0, 10)
    const d = await getDailyReport(today)
    report.value = d.report
    history.value = await listReports(10)
  } catch (e) {
    /* 错误由拦截器提示 */
  } finally {
    loading.value = false
  }
}

const onGenerate = async () => {
  generating.value = true
  try {
    const d = await generateReport()
    report.value = d.report
    ElMessage.success('日报已重新生成')
  } finally {
    generating.value = false
  }
}

const goImport = () => router.push('/import')
const goIntraday = () => router.push('/intraday')
const goAssistant = () => router.push('/assistant')
const goScreening = () => router.push('/screening')

const loadHistoryReport = async (date) => {
  loading.value = true
  try {
    const d = await getDailyReport(date)
    report.value = d.report
  } finally {
    loading.value = false
  }
}

onMounted(loadReport)
</script>

<style scoped>
.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 10px;
  margin-bottom: 14px;
}
.stat-card {
  background: var(--bg-card, #fff);
  border: 1px solid var(--border, #e2e8f0);
  border-radius: var(--radius-lg, 12px);
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.stat-label { font-size: 12px; color: var(--text-muted, #64748b); }
.stat-value { font-size: 18px; font-weight: 600; font-variant-numeric: tabular-nums; }
.section-card {
  background: var(--bg-card, #fff);
  border: 1px solid var(--border, #e2e8f0);
  border-radius: var(--radius-lg, 12px);
  padding: 12px 14px;
  margin-bottom: 12px;
}
.section-title { font-size: 13px; font-weight: 600; margin: 0 0 10px; color: var(--text-primary, #0f172a); }
.grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 640px) { .grid-2 { grid-template-columns: 1fr; } }
.trade-row, .risk-row, .error-row, .hit-row, .sug-row {
  display: flex; align-items: center; gap: 8px; padding: 6px 0;
  font-size: 13px; border-bottom: 1px dashed var(--border, #e2e8f0);
}
.trade-row:last-child, .risk-row:last-child, .error-row:last-child,
.hit-row:last-child, .sug-row:last-child { border-bottom: none; }
.trade-detail, .risk-detail, .error-detail, .sug-detail { color: var(--text-muted, #64748b); font-size: 12px; }
.risk-dot { width: 8px; height: 8px; border-radius: 50%; background: #ef4444; display: inline-block; }
.hit-emoji { font-size: 14px; }
.up { color: #ef4444; }
.down { color: #10b981; }
.warn { color: #f59e0b; }
.header-actions { display: flex; gap: 8px; }
.comment-card { background: var(--bg-secondary, #f8fafc); border: 1px solid var(--border, #e2e8f0);
  border-radius: var(--radius-lg, 12px); padding: 10px 14px; margin-bottom: 12px; display: flex; gap: 8px;
  align-items: flex-start; font-size: 13px; line-height: 1.6; }
.comment-icon { font-size: 14px; }
.comment-text { color: var(--text-primary, #0f172a); }
.history-card .el-timeline { padding-left: 4px; }
.history-item { cursor: pointer; color: var(--primary, #1e40af); font-size: 13px; }
.history-item:hover { text-decoration: underline; }
</style>
