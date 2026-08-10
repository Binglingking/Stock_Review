<template>
  <div class="intraday-page page">
    <div class="page-header">
      <div>
        <h2 class="page-title">盘中监控</h2>
        <p class="page-sub">
          {{ snapshot.captured_at }} 更新 ｜ 沪深300 {{ signed(snapshot.benchmark_change_pct) }}%
          <el-tag size="small" :type="snapshot.benchmark_change_pct >= 0 ? 'danger' : 'success'" effect="plain" style="margin-left:6px">
            {{ snapshot.benchmark_change_pct >= 0 ? '红盘' : '绿盘' }}
          </el-tag>
        </p>
      </div>
      <el-button size="small" :loading="refreshing" @click="loadSnapshot">刷新</el-button>
    </div>

    <div class="node-bar">
      <span class="node-label">节点</span>
      <el-button
        v-for="n in nodeTimes" :key="n"
        size="small"
        :type="nodeRecorded(n) ? 'success' : 'default'"
        :plain="!nodeRecorded(n)"
        @click="recordNode(n)"
      >{{ n }}</el-button>
      <span class="node-tip">盘中自动记录，也可手动点击</span>
    </div>

    <div v-if="snapshot.alerts?.length" class="alert-box">
      <div v-for="(a, i) in snapshot.alerts" :key="i" class="alert-row" :class="a.level">
        <span class="alert-type" :class="a.level">{{ a.type }}</span>
        <span class="alert-name">{{ a.stock_name }}({{ a.stock_code }})</span>
        <span class="alert-detail">{{ a.detail }}</span>
      </div>
    </div>

    <div class="table-card">
      <el-table :data="snapshot.items || []" size="small" style="width: 100%">
        <el-table-column label="标的" min-width="110">
          <template #default="{ row }">
            <span class="stock-cell">
              {{ row.stock_name }}
              <el-tag v-if="row.is_position" size="small" type="primary" effect="plain">持仓</el-tag>
            </span>
            <span class="stock-code">{{ row.stock_code }}</span>
          </template>
        </el-table-column>
        <el-table-column label="现价" width="80" align="right">
          <template #default="{ row }">{{ row.quote.price }}</template>
        </el-table-column>
        <el-table-column label="涨跌%" width="80" align="right">
          <template #default="{ row }">
            <span :class="row.quote.change_pct >= 0 ? 'up' : 'down'">{{ signed(row.quote.change_pct) }}%</span>
          </template>
        </el-table-column>
        <el-table-column label="最高/最低" width="100" align="right">
          <template #default="{ row }">{{ row.quote.high }} / {{ row.quote.low }}</template>
        </el-table-column>
        <el-table-column label="强度" width="150">
          <template #default="{ row }">
            <div class="strength-wrap">
              <el-progress
                :percentage="row.strength.score"
                :stroke-width="8"
                :color="strengthColor(row.strength.score)"
                :format="() => `${row.strength.score} ${row.strength.level}`"
              />
            </div>
          </template>
        </el-table-column>
        <el-table-column label="止损/目标" width="100" align="right">
          <template #default="{ row }">{{ row.stop_price ?? '-' }} / {{ row.target_price ?? '-' }}</template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!(snapshot.items || []).length" description="暂无持仓/观察标的，先去股票池添加" :image-size="60" />
    </div>

    <div v-if="nodes.length" class="nodes-card">
      <h3 class="nodes-title">今日节点快照</h3>
      <div v-for="n in nodes" :key="n.id" class="node-item">
        <el-tag size="small" type="success">{{ n.node_label }}</el-tag>
        <span class="node-time">{{ n.capture_time }}</span>
        <span class="node-alerts" :class="{ warn: n.alerts.length }">
          {{ n.alerts.length ? `${n.alerts.length} 条预警` : '无预警' }}
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getSnapshot, recordNode as recordNodeApi, getNodes } from '../api/intraday'

const nodeTimes = ['09:45', '10:30', '13:30', '14:30', '14:55']
const snapshot = ref({ items: [], alerts: [], benchmark_change_pct: 0 })
const nodes = ref([])
const refreshing = ref(false)
let timer = null

const signed = (v) => (v >= 0 ? `+${v}` : `${v}`)
const strengthColor = (score) => (score >= 70 ? '#ef4444' : score >= 45 ? '#f59e0b' : '#10b981')
const nodeRecorded = (n) => nodes.value.some((x) => x.node_label === n)

const loadSnapshot = async () => {
  refreshing.value = true
  try {
    snapshot.value = await getSnapshot()
  } catch (e) { /* 拦截器提示 */ } finally { refreshing.value = false }
}

const loadNodes = async () => {
  try {
    nodes.value = await getNodes()
  } catch (e) { /* 忽略 */ }
}

const recordNode = async (n) => {
  try {
    const r = await recordNodeApi(n)
    ElMessage.success(`节点 ${n} 已记录`)
    loadNodes()
  } catch (e) { /* 拦截器提示 */ }
}

onMounted(() => {
  loadSnapshot()
  loadNodes()
  timer = setInterval(loadSnapshot, 60000)  // 盘中页 60s 轮询
})
onUnmounted(() => clearInterval(timer))
</script>

<style scoped>
.node-bar { display: flex; align-items: center; gap: 6px; margin-bottom: 12px; flex-wrap: wrap; }
.node-label { font-size: 12px; color: var(--text-muted, #64748b); margin-right: 4px; }
.node-tip { font-size: 11px; color: var(--text-muted, #64748b); margin-left: 8px; }
.alert-box { background: var(--bg-card, #fff); border: 1px solid var(--border, #e2e8f0);
  border-radius: var(--radius-lg, 12px); padding: 10px 14px; margin-bottom: 12px; }
.alert-row { display: flex; align-items: center; gap: 8px; padding: 5px 0; font-size: 13px;
  border-bottom: 1px dashed var(--border, #e2e8f0); }
.alert-row:last-child { border-bottom: none; }
.alert-type { font-size: 11px; padding: 1px 6px; border-radius: 6px; font-weight: 500; }
.alert-type.danger { background: #fef2f2; color: #ef4444; }
.alert-type.warning { background: #fffbeb; color: #f59e0b; }
.alert-row.danger { color: #ef4444; }
.alert-row.warning { color: #b45309; }
.alert-detail { color: var(--text-muted, #64748b); font-size: 12px; }
.table-card, .nodes-card { background: var(--bg-card, #fff); border: 1px solid var(--border, #e2e8f0);
  border-radius: var(--radius-lg, 12px); padding: 12px; margin-bottom: 12px; }
.stock-cell { display: flex; align-items: center; gap: 6px; }
.stock-code { display: block; font-size: 11px; color: var(--text-muted, #64748b); }
.strength-wrap { display: flex; align-items: center; }
.up { color: #ef4444; }
.down { color: #10b981; }
.nodes-title { font-size: 13px; font-weight: 600; margin: 0 0 8px; }
.node-item { display: flex; align-items: center; gap: 10px; padding: 6px 0; font-size: 13px; }
.node-time { color: var(--text-muted, #64748b); font-size: 12px; }
.node-alerts.warn { color: #f59e0b; }
</style>
