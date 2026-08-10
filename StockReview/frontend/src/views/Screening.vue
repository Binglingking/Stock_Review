<template>
  <div class="screener-page page">
    <div class="page-header">
      <div>
        <h2 class="page-title">策略筛选</h2>
        <p class="page-sub">按策略条件自动扫描全市场（S1 涨停隔夜 14:00 自动执行）</p>
      </div>
      <el-select v-model="strategyId" size="small" style="width: 180px" placeholder="选择策略">
        <el-option v-for="s in activeStrategies" :key="s.id" :label="s.name" :value="s.id" />
      </el-select>
      <el-button type="primary" size="small" :loading="running" @click="run">立即扫描</el-button>
    </div>

    <div v-if="lastRun" class="run-info">
      <el-tag size="small" type="success">{{ lastRun.strategy_name }}</el-tag>
      <span class="run-detail">扫描 {{ lastRun.total_scanned }} 只 ｜ 候选 {{ lastRun.candidates }} 只 ｜ {{ lastRun.run_date }}</span>
    </div>

    <div class="table-card">
      <el-table :data="results" size="small" style="width: 100%" max-height="600">
        <el-table-column label="候选" min-width="110">
          <template #default="{ row }">
            <span class="stock-name">{{ row.stock_name }}</span>
            <span class="stock-code">{{ row.stock_code }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="price" label="现价" width="70" align="right" />
        <el-table-column label="涨跌" width="80" align="right">
          <template #default="{ row }">
            <span :class="parseFloat(row.change_pct) >= 0 ? 'up' : 'down'">{{ row.change_pct }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="turnover" label="换手" width="70" align="right" />
        <el-table-column prop="amount" label="成交额" width="90" align="right" />
        <el-table-column prop="mcap" label="流通市值" width="90" align="right" />
        <el-table-column prop="main_flow" label="主力净流入" width="100" align="right" />
        <el-table-column prop="matched_rules" label="命中规则" min-width="130">
          <template #default="{ row }">
            <el-tag v-for="r in row.matched_rules.split(',')" :key="r" size="small" effect="plain" style="margin-right:4px">{{ r }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="90" fixed="right">
          <template #default="{ row }">
            <el-button size="small" text type="primary" @click="addToPool(row)">入池</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!results.length" description="暂无候选（先运行扫描）" :image-size="60" />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { runScreening, getScreeningResults } from '../api/screener'
import { listStrategies } from '../api/strategy'
import { createPool } from '../api/stockPool'

const strategyId = ref(null)
const strategies = ref([])
const results = ref([])
const running = ref(false)
const lastRun = ref(null)

const activeStrategies = computed(() => strategies.value.filter((s) => s.status === 'active'))

const run = async () => {
  if (!strategyId.value) return ElMessage.warning('请先选择策略')
  running.value = true
  try {
    const r = await runScreening(strategyId.value)
    lastRun.value = r
    ElMessage.success(`扫描 ${r.total_scanned} 只，候选 ${r.candidates} 只`)
    loadResults()
  } catch (e) {
    ElMessage.error('扫描失败，请稍后再试（行情源可能限流）')
  } finally {
    running.value = false
  }
}

const loadResults = async () => {
  try {
    results.value = await getScreeningResults(strategyId.value || undefined)
  } catch (e) { /* 忽略 */ }
}

const addToPool = async (row) => {
  try {
    await createPool({
      pool_type: 'funnel',
      stock_code: row.stock_code,
      stock_name: row.stock_name,
      add_date: new Date().toISOString().slice(0, 10),
      add_price: parseFloat(row.price) || 0,
      predict_direction: 'up',
      reason: `策略筛选入池（命中：${row.matched_rules}）`,
    })
    ElMessage.success(`${row.stock_name} 已入池（漏斗池）`)
  } catch (e) {
    ElMessage.error('入池失败，请检查参数')
  }
}

onMounted(async () => {
  strategies.value = await listStrategies()
  const s1 = strategies.value.find((s) => s.template_key === 'S1')
  if (s1) strategyId.value = s1.id
  loadResults()
})
</script>

<style scoped>
.table-card { background: var(--bg-card, #fff); border: 1px solid var(--border, #e2e8f0);
  border-radius: var(--radius-lg, 12px); padding: 12px; }
.stock-name { font-weight: 500; }
.stock-code { display: block; font-size: 11px; color: var(--text-muted, #64748b); }
.up { color: #ef4444; }
.down { color: #10b981; }
.run-info { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; font-size: 13px; }
.run-detail { color: var(--text-muted, #64748b); }
</style>
