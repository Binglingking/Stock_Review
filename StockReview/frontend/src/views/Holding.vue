<template>
  <div class="holding-page">
    <div class="page-header">
      <div>
        <h2 class="page-title">持仓管理</h2>
        <p class="page-subtitle">跟踪你的投资组合</p>
      </div>
      <el-button type="primary" @click="openCreateTrade" :icon="Plus">新增交易</el-button>
    </div>

    <div class="stat-grid">
      <StatCard label="总市值" :value="summary.total_market_value" :icon="Wallet" />
      <StatCard label="浮盈/浮亏" :value="summary.total_unrealized_pnl" type="pnl" :icon="TrendCharts" />
      <StatCard label="已实现盈亏" :value="summary.total_realized_pnl" type="pnl" :icon="Coin" />
      <StatCard label="年化收益率" :value="summary.annualized_return" type="percent" :icon="DataAnalysis" />
    </div>

    <div class="content-card card">
      <el-tabs v-model="activeTab" class="holding-tabs">
        <el-tab-pane name="current">
          <template #label>
            <span class="tab-label">
              <el-icon><List /></el-icon>
              当前持仓
            </span>
          </template>
        </el-tab-pane>
        <el-tab-pane name="history">
          <template #label>
            <span class="tab-label">
              <el-icon><Clock /></el-icon>
              交易流水
            </span>
          </template>
        </el-tab-pane>
        <el-tab-pane name="closed">
          <template #label>
            <span class="tab-label">
              <el-icon><CircleCheck /></el-icon>
              清仓复盘
            </span>
          </template>
        </el-tab-pane>
      </el-tabs>

      <div v-if="activeTab === 'current'" class="tab-content">
        <el-table :data="currentList" style="width: 100%" v-loading="loading" class="holding-table">
          <el-table-column prop="stock_name" label="股票" width="120" fixed="left">
            <template #default="{ row }">
              <div class="stock-cell">
                <span class="stock-name">{{ row.stock_name }}</span>
                <span class="stock-code">{{ row.stock_code }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="net_qty" label="持仓量" width="80" align="right">
            <template #default="{ row }">
              <span class="qty-text">{{ row.net_qty }}股</span>
            </template>
          </el-table-column>
          <el-table-column label="成本价" width="100" align="right">
            <template #default="{ row }">
              <span class="price-text">¥{{ row.avg_cost?.toFixed(3) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="现价" width="100" align="right">
            <template #default="{ row }">
              <span class="price-text" :class="pnlClass((row.current_price || 0) - row.avg_cost)">
                {{ row.current_price ? `¥${row.current_price.toFixed(2)}` : '--' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="市值" width="120" align="right">
            <template #default="{ row }">
              <span class="value-text">¥{{ formatMoney(row.market_value) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="浮盈" width="120" align="right">
            <template #default="{ row }">
              <div class="pnl-cell">
                <span :class="pnlClass(row.unrealized_pnl)" class="pnl-value">{{ formatMoney(row.unrealized_pnl) }}</span>
                <span :class="pnlClass(row.unrealized_pnl_pct)" class="pnl-pct">{{ formatPercent(row.unrealized_pnl_pct) }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="90" fixed="right" align="center">
            <template #default="{ row }">
              <el-button link type="primary" size="small" title="卖出" @click="openSell(row)">
                <el-icon><Sell /></el-icon>
              </el-button>
              <el-button link type="danger" size="small" title="清仓" @click="handleSellAll(row)">
                <el-icon><CircleClose /></el-icon>
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        <div v-if="!currentList.length && !loading" class="empty-state">
          <el-icon :size="48" color="#CBD5E1"><Wallet /></el-icon>
          <p>暂无持仓记录</p>
          <el-button type="primary" plain @click="openCreateTrade">添加第一笔交易</el-button>
        </div>
      </div>

      <div v-if="activeTab === 'history'" class="tab-content">
        <el-table :data="historyList" style="width: 100%" v-loading="loading" class="holding-table">
          <el-table-column prop="stock_name" label="股票" width="120">
            <template #default="{ row }">
              <span class="stock-name">{{ row.stock_name }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="trade_date" label="日期" width="110">
            <template #default="{ row }">
              <span class="date-text">{{ row.trade_date }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="action" label="方向" width="80" align="center">
            <template #default="{ row }">
              <span class="badge" :class="row.action === 'buy' ? 'badge-loss' : 'badge-profit'">
                {{ row.action === 'buy' ? '买入' : '卖出' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="价格" width="100" align="right">
            <template #default="{ row }">
              <span class="price-text">¥{{ row.price?.toFixed(2) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="quantity" label="数量" width="80" align="right">
            <template #default="{ row }">
              <span class="qty-text">{{ row.quantity }}股</span>
            </template>
          </el-table-column>
          <el-table-column label="手续费" width="80" align="right">
            <template #default="{ row }">
              <span class="fee-text">¥{{ row.fee?.toFixed(2) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="note" label="备注" min-width="120">
            <template #default="{ row }">
              <span class="note-text">{{ row.note || '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="100" align="center">
            <template #default="{ row }">
              <el-button link type="primary" size="small" title="编辑" @click="openEditTrade(row)">
                <el-icon><Edit /></el-icon>
              </el-button>
              <el-button link type="danger" size="small" title="删除" @click="handleDeleteHolding(row.id)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        <div v-if="!historyList.length && !loading" class="empty-state">
          <el-icon :size="48" color="#CBD5E1"><Clock /></el-icon>
          <p>暂无交易记录</p>
        </div>
      </div>

      <div v-if="activeTab === 'closed'" class="tab-content">
        <el-table :data="closedList" style="width: 100%" v-loading="loading" class="holding-table">
          <el-table-column prop="stock_name" label="股票" width="120">
            <template #default="{ row }">
              <span class="stock-name">{{ row.stock_name }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="sell_date" label="清仓日" width="110">
            <template #default="{ row }">
              <span class="date-text">{{ row.sell_date }}</span>
            </template>
          </el-table-column>
          <el-table-column label="清仓价" width="100" align="right">
            <template #default="{ row }">
              <span class="price-text">¥{{ row.sell_price?.toFixed(2) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="已实现盈亏" width="120" align="right">
            <template #default="{ row }">
              <span :class="pnlClass(row.realized_pnl)" class="pnl-value">{{ formatMoney(row.realized_pnl) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="T+7价格" width="100" align="right">
            <template #default="{ row }">
              <span class="price-text">{{ row.t7_price ? `¥${row.t7_price.toFixed(2)}` : '--' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="T+7判断" width="90" align="center">
            <template #default="{ row }">
              <span v-if="row.t7_verdict" class="badge" :class="row.t7_verdict === '卖飞' ? 'badge-warning' : 'badge-profit'">
                {{ row.t7_verdict }}
              </span>
              <span v-else class="text-muted">--</span>
            </template>
          </el-table-column>
          <el-table-column label="T+30价格" width="100" align="right">
            <template #default="{ row }">
              <span class="price-text">{{ row.t30_price ? `¥${row.t30_price.toFixed(2)}` : '--' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="T+30判断" width="90" align="center">
            <template #default="{ row }">
              <span v-if="row.t30_verdict" class="badge" :class="row.t30_verdict === '卖飞' ? 'badge-warning' : 'badge-profit'">
                {{ row.t30_verdict }}
              </span>
              <span v-else class="text-muted">--</span>
            </template>
          </el-table-column>
        </el-table>
        <div v-if="!closedList.length && !loading" class="empty-state">
          <el-icon :size="48" color="#CBD5E1"><CircleCheck /></el-icon>
          <p>暂无清仓记录</p>
        </div>
      </div>
    </div>

    <el-dialog v-model="showTradeForm" :title="editingTradeId ? '编辑交易' : '新增交易'" width="480px" destroy-on-close @closed="resetTradeForm">
      <el-form :model="tradeForm" label-width="80px" :rules="tradeRules" ref="tradeFormRef" class="trade-form">
        <el-form-item label="股票代码" prop="stock_code">
          <el-input v-model="tradeForm.stock_code" placeholder="如 600519" maxlength="6" @input="onCodeInput" />
        </el-form-item>
        <el-form-item label="股票名称" prop="stock_name">
          <el-input v-model="tradeForm.stock_name" placeholder="如 贵州茅台" maxlength="20" />
        </el-form-item>
        <el-form-item label="交易方向" prop="action">
          <el-radio-group v-model="tradeForm.action" class="action-radio">
            <el-radio-button value="buy">买入</el-radio-button>
            <el-radio-button value="sell">卖出</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="tradeForm.action === 'sell' && sellableQty > 0" class="sell-hint">
          <div class="hint-box">
            当前可卖数量：<strong>{{ sellableQty }} 股</strong>（卖出数量不得超过该值）
          </div>
        </el-form-item>
        <el-form-item label="交易日期" prop="trade_date">
          <el-date-picker v-model="tradeForm.trade_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="成交价格" prop="price">
          <el-input-number v-model="tradeForm.price" :min="0.01" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="成交数量" prop="quantity">
          <el-input-number v-model="tradeForm.quantity" :min="100" :step="100" style="width: 100%" />
        </el-form-item>
        <el-form-item label="手续费">
          <el-input-number v-model="tradeForm.fee" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="tradeForm.note" type="textarea" :rows="2" placeholder="可选备注" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showTradeForm = false">取消</el-button>
        <el-button type="primary" @click="handleSaveTrade" :loading="submittingTrade">确认提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, List, Clock, CircleCheck, Wallet, TrendCharts, Coin, DataAnalysis, Delete, Edit, Sell, CircleClose } from '@element-plus/icons-vue'
import StatCard from '../components/common/StatCard.vue'
import { getCurrentHoldings, getAllHoldings, getClosedPositions, getHoldingSummary, createHolding, updateHolding, deleteHolding } from '../api/holding'
import { formatMoney, formatPercent, pnlClass } from '../utils/format'

const activeTab = ref('current')
const loading = ref(false)
const currentList = ref([])
const historyList = ref([])
const closedList = ref([])
const summary = ref({ total_market_value: 0, total_unrealized_pnl: 0, total_realized_pnl: 0, annualized_return: 0 })
const showTradeForm = ref(false)
const editingTradeId = ref(null)
const submittingTrade = ref(false)
const tradeFormRef = ref(null)

const tradeForm = reactive({
  stock_code: '',
  stock_name: '',
  action: 'buy',
  trade_date: '',
  price: 0,
  quantity: 100,
  fee: 0,
  note: '',
})

const tradeRules = {
  stock_code: [
    { required: true, message: '请输入股票代码', trigger: 'blur' },
    { pattern: /^\d{6}$/, message: '必须是6位数字代码', trigger: 'blur' },
    {
      validator: (rule, value, callback) => {
        if (value && /^\d{6}$/.test(value) && !(value.startsWith('60') || value.startsWith('00'))) {
          callback(new Error('仅支持沪深主板（60/00 开头）'))
        } else {
          callback()
        }
      },
      trigger: 'blur',
    },
  ],
  stock_name: [{ required: true, message: '请输入股票名称', trigger: 'blur' }],
  trade_date: [{ required: true, message: '请选择交易日期', trigger: 'change' }],
  price: [{ required: true, message: '请输入成交价格', trigger: 'blur' }],
  quantity: [{ required: true, message: '请输入成交数量', trigger: 'blur' }],
}

const sellableQty = computed(() => {
  if (tradeForm.action !== 'sell' || !tradeForm.stock_code) return 0
  const h = currentList.value.find(c => c.stock_code === tradeForm.stock_code)
  return h?.net_qty || 0
})

function onCodeInput() {
  tradeForm.stock_code = tradeForm.stock_code.replace(/\D/g, '').slice(0, 6)
  if (tradeForm.stock_code && !tradeForm.stock_name) {
    const h = currentList.value.find(c => c.stock_code === tradeForm.stock_code)
    if (h) tradeForm.stock_name = h.stock_name
  }
}

async function fetchAll() {
  loading.value = true
  try {
    const [c, h, cl, s] = await Promise.all([
      getCurrentHoldings(),
      getAllHoldings(),
      getClosedPositions(),
      getHoldingSummary(),
    ])
    currentList.value = c
    historyList.value = h
    closedList.value = cl
    summary.value = s
  } catch {
    // 拦截器已提示
  } finally {
    loading.value = false
  }
}

function resetTradeForm() {
  editingTradeId.value = null
  Object.assign(tradeForm, { stock_code: '', stock_name: '', action: 'buy', trade_date: '', price: 0, quantity: 100, fee: 0, note: '' })
}

function openCreateTrade() {
  resetTradeForm()
  showTradeForm.value = true
}

function openEditTrade(row) {
  editingTradeId.value = row.id
  Object.assign(tradeForm, {
    stock_code: row.stock_code,
    stock_name: row.stock_name,
    action: row.action,
    trade_date: row.trade_date,
    price: row.price,
    quantity: row.quantity,
    fee: row.fee || 0,
    note: row.note || '',
  })
  showTradeForm.value = true
}

function openSell(row) {
  editingTradeId.value = null
  Object.assign(tradeForm, {
    stock_code: row.stock_code,
    stock_name: row.stock_name,
    action: 'sell',
    trade_date: '',
    price: row.current_price || 0,
    quantity: Math.min(row.net_qty, 100 * Math.ceil(row.net_qty / 100) || 100),
    fee: 0,
    note: '',
  })
  showTradeForm.value = true
}

async function handleSellAll(row) {
  try {
    await ElMessageBox.confirm(
      `确认以当前价清仓 ${row.stock_name}(${row.stock_code}) 全部 ${row.net_qty} 股？`,
      '清仓确认',
      { confirmButtonText: '确认清仓', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }
  const now = new Date().toISOString().slice(0, 10)
  try {
    await createHolding({
      stock_code: row.stock_code,
      stock_name: row.stock_name,
      action: 'sell',
      trade_date: now,
      price: row.current_price || 0,
      quantity: row.net_qty,
      fee: 0,
      note: '一键清仓',
    })
    ElMessage.success('清仓成功')
    fetchAll()
  } catch {
    // 超卖等错误已由拦截器提示
  }
}

async function handleSaveTrade() {
  try {
    await tradeFormRef.value.validate()
  } catch {
    ElMessage.warning('请检查表单填写是否完整')
    return
  }
  if (tradeForm.action === 'sell' && tradeForm.stock_code) {
    // 卖出前提示可卖数量（仅新增场景；编辑时后端会二次校验）
    if (!editingTradeId.value && tradeForm.quantity > sellableQty.value && sellableQty.value > 0) {
      ElMessage.error(`卖出数量 ${tradeForm.quantity} 股超过可卖数量 ${sellableQty.value} 股`)
      return
    }
  }
  submittingTrade.value = true
  try {
    if (editingTradeId.value) {
      await updateHolding(editingTradeId.value, tradeForm)
      ElMessage.success('交易已更新')
    } else {
      await createHolding(tradeForm)
      ElMessage.success('交易已记录')
    }
    showTradeForm.value = false
    fetchAll()
  } catch {
    // 拦截器已提示
  } finally {
    submittingTrade.value = false
  }
}

async function handleDeleteHolding(id) {
  try {
    await ElMessageBox.confirm('确定删除这条交易记录？', '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await deleteHolding(id)
    ElMessage.success('已删除')
    fetchAll()
  } catch {
    // 拦截器已提示
  }
}

onMounted(fetchAll)
</script>

<style scoped>
.holding-page {
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 20px;
  flex-wrap: wrap;
  gap: 12px;
}

.page-title {
  font-size: 22px;
  font-weight: 700;
  color: var(--text);
  margin-bottom: 4px;
}

.page-subtitle {
  font-size: 14px;
  color: var(--text-secondary);
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 20px;
}

.content-card {
  padding: 0;
  overflow: hidden;
}

.holding-tabs {
  padding: 0 20px;
  border-bottom: 1px solid var(--card-border);
}

.tab-label {
  display: flex;
  align-items: center;
  gap: 6px;
}

.tab-content {
  padding: 16px 20px;
}

.holding-table {
  --el-table-border-color: var(--card-border);
  --el-table-header-bg-color: var(--bg-light);
}

.stock-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.stock-name {
  font-weight: 600;
  font-size: 13px;
  color: var(--text);
}

.stock-code {
  font-size: 11px;
  color: var(--text-muted);
  font-family: var(--font-num);
}

.qty-text {
  font-family: var(--font-num);
  font-size: 13px;
  color: var(--text);
}

.price-text {
  font-family: var(--font-num);
  font-weight: 500;
  font-size: 13px;
}

.value-text {
  font-family: var(--font-num);
  font-weight: 600;
  font-size: 13px;
  color: var(--text);
}

.date-text {
  font-size: 13px;
  color: var(--text-secondary);
}

.fee-text {
  font-family: var(--font-num);
  font-size: 12px;
  color: var(--text-muted);
}

.note-text {
  font-size: 13px;
  color: var(--text-secondary);
}

.pnl-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.pnl-value {
  font-family: var(--font-num);
  font-weight: 600;
  font-size: 13px;
}

.pnl-pct {
  font-family: var(--font-num);
  font-size: 11px;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
  gap: 12px;
}

.empty-state p {
  color: var(--text-muted);
  font-size: 14px;
}

.trade-form {
  padding: 0 10px;
}

.action-radio {
  width: 100%;
}

.action-radio .el-radio-button {
  flex: 1;
}

.sell-hint {
  margin-bottom: 4px;
}

.hint-box {
  width: 100%;
  padding: 8px 12px;
  background: var(--warning-bg);
  color: var(--warning);
  border-radius: 4px;
  font-size: 12px;
}

@media (max-width: 768px) {
  .stat-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
  }

  .page-header {
    flex-direction: column;
    align-items: stretch;
  }

  .tab-content {
    padding: 12px;
    overflow-x: auto;
  }
}
</style>
