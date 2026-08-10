<template>
  <div class="stock-pool">
    <div class="page-header">
      <div>
        <h2 class="page-title">股票池</h2>
        <p class="page-subtitle">管理你的选股预测</p>
      </div>
      <el-button type="primary" @click="openCreate" :icon="Plus">新增股票</el-button>
    </div>

    <div class="content-card card">
      <div class="card-toolbar">
        <el-tabs v-model="activeTab" @tab-change="fetchData" class="pool-tabs">
          <el-tab-pane name="leader">
            <template #label>
              <span class="tab-label">
                <span class="tab-dot leader"></span>
                龙头池
              </span>
            </template>
          </el-tab-pane>
          <el-tab-pane name="funnel">
            <template #label>
              <span class="tab-label">
                <span class="tab-dot funnel"></span>
                漏斗池
              </span>
            </template>
          </el-tab-pane>
          <el-tab-pane name="watch">
            <template #label>
              <span class="tab-label">
                <span class="tab-dot watch"></span>
                自选池
              </span>
            </template>
          </el-tab-pane>
        </el-tabs>
        <el-input
          v-model="search"
          placeholder="搜索股票代码或名称"
          clearable
          style="width: 240px"
          @input="onSearchInput"
          @clear="fetchData"
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
      </div>

      <el-table :data="poolList" style="width: 100%" v-loading="loading" class="pool-table">
        <el-table-column prop="stock_name" label="股票" width="130" fixed="left">
          <template #default="{ row }">
            <div class="stock-cell" @click="openKline(row)">
              <span class="stock-name">{{ row.stock_name }}</span>
              <span class="stock-code">{{ row.stock_code }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="add_date" label="入选日" width="100">
          <template #default="{ row }">
            <span class="date-text">{{ row.add_date }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="add_price" label="入选价" width="90" align="right">
          <template #default="{ row }">
            <span class="price-text">¥{{ row.add_price?.toFixed(2) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="现价" width="90" align="right">
          <template #default="{ row }">
            <span class="price-text" :class="pnlClass((row.current_price || 0) - row.add_price)">
              {{ row.current_price ? `¥${row.current_price.toFixed(2)}` : '--' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="T+1" width="80" align="right">
          <template #default="{ row }">
            <span :class="pnlClass(row.t1_return)" class="return-text">{{ formatReturn(row.t1_return) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="T+3" width="80" align="right">
          <template #default="{ row }">
            <span :class="pnlClass(row.t3_return)" class="return-text">{{ formatReturn(row.t3_return) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="T+7" width="80" align="right">
          <template #default="{ row }">
            <span :class="pnlClass(row.t7_return)" class="return-text">{{ formatReturn(row.t7_return) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="T+30" width="80" align="right">
          <template #default="{ row }">
            <span :class="pnlClass(row.t30_return)" class="return-text">{{ formatReturn(row.t30_return) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="命中" width="80" align="center">
          <template #default="{ row }">
            <span class="badge" :class="hitBadgeClass(row.t7_hit)">{{ hitLabel(row.t7_hit) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="信心" width="110" align="center">
          <template #default="{ row }">
            <el-rate v-model="row.confidence" disabled :max="5" size="small" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right" align="center">
          <template #default="{ row }">
            <div class="action-buttons">
              <el-button link type="primary" size="small" title="查看K线" @click="openKline(row)">
                <el-icon><TrendCharts /></el-icon>
              </el-button>
              <el-button link type="primary" size="small" title="编辑" @click="editPool(row)">
                <el-icon><Edit /></el-icon>
              </el-button>
              <el-button link type="danger" size="small" title="删除" @click="handleDelete(row.id)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="!poolList.length && !loading" class="empty-state">
        <el-icon :size="48" color="#CBD5E1"><List /></el-icon>
        <p>暂无股票记录</p>
        <el-button type="primary" plain @click="openCreate">添加第一只股票</el-button>
      </div>
    </div>

    <el-dialog v-model="showForm" :title="editingId ? '编辑股票' : '新增股票'" width="520px" destroy-on-close @closed="resetForm">
      <PoolForm :data="editData" @submit="handleFormSubmit" @cancel="showForm = false" />
    </el-dialog>

    <el-dialog v-model="showKline" :title="'K线详情'" width="760px" destroy-on-close class="kline-dialog">
      <div v-loading="klineLoading" class="kline-body">
        <KLineChart
          v-if="showKline && klineData.prices.length"
          :stock-code="klineData.stock_code"
          :stock-name="klineRow?.stock_name"
          :entry-date="klineRow?.add_date"
          :entry-price="klineRow?.add_price"
          :kline-data="klineData.prices"
          :benchmark-data="klineData.benchmark"
        />
        <div v-if="!klineLoading && !klineData.prices.length" class="kline-empty">
          <p>暂无行情数据</p>
          <el-button type="primary" plain size="small" @click="goSync">去设置页同步行情</el-button>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { Search, Plus, Edit, Delete, List, TrendCharts } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRouter } from 'vue-router'
import { getPoolList, createPool, updatePool, deletePool } from '../api/stockPool'
import { getKline } from '../api/kline'
import { formatPercent, pnlClass } from '../utils/format'
import { HIT_STATUS } from '../utils/constants'
import { debounce } from '../utils/debounce'
import PoolForm from '../components/stock/PoolForm.vue'
import KLineChart from '../components/stock/KLineChart.vue'

const router = useRouter()
const activeTab = ref('leader')
const search = ref('')
const poolList = ref([])
const loading = ref(false)
const showForm = ref(false)
const editingId = ref(null)
const editData = ref(null)

const showKline = ref(false)
const klineLoading = ref(false)
const klineData = ref({ prices: [], benchmark: [] })
const klineRow = ref(null)

function formatReturn(val) {
  if (val == null) return '--'
  return formatPercent(val)
}

function hitBadgeClass(status) {
  if (status === 'hit') return 'badge-profit'
  if (status === 'miss') return 'badge-loss'
  return 'badge-warning'
}

function hitLabel(status) {
  return HIT_STATUS[status]?.label || '待定'
}

const onSearchInput = debounce(() => {
  fetchData()
}, 400)

async function fetchData() {
  loading.value = true
  try {
    poolList.value = await getPoolList({ pool_type: activeTab.value, search: search.value || undefined })
  } catch (e) {
    // 错误已由拦截器提示
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = null
  editData.value = null
  showForm.value = true
}

function editPool(row) {
  editingId.value = row.id
  editData.value = { ...row }
  showForm.value = true
}

function resetForm() {
  editingId.value = null
  editData.value = null
}

async function handleFormSubmit(data) {
  try {
    if (editingId.value) {
      await updatePool(editingId.value, data)
      ElMessage.success('更新成功')
    } else {
      await createPool({ ...data, pool_type: activeTab.value })
      ElMessage.success('添加成功')
    }
    showForm.value = false
    fetchData()
  } catch {
    // 校验/网络错误已由拦截器提示
  }
}

async function handleDelete(id) {
  try {
    await ElMessageBox.confirm('确定删除这条记录？', '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return // 用户取消
  }
  try {
    await deletePool(id)
    ElMessage.success('已删除')
    fetchData()
  } catch {
    // 拦截器已提示
  }
}

async function openKline(row) {
  klineRow.value = row
  klineData.value = { prices: [], benchmark: [] }
  showKline.value = true
  klineLoading.value = true
  try {
    klineData.value = await getKline(row.stock_code)
  } catch {
    // 404 等错误已由拦截器提示，保留空状态
  } finally {
    klineLoading.value = false
  }
}

function goSync() {
  showKline.value = false
  router.push('/settings')
}

onMounted(fetchData)
onBeforeUnmount(() => {
  onSearchInput.cancel?.()
})
</script>

<style scoped>
.stock-pool {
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

.content-card {
  padding: 0;
  overflow: hidden;
}

.card-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid var(--card-border);
  flex-wrap: wrap;
  gap: 12px;
}

.pool-tabs {
  margin-bottom: -17px;
}

.tab-label {
  display: flex;
  align-items: center;
  gap: 6px;
}

.tab-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.tab-dot.leader { background: #F59E0B; }
.tab-dot.funnel { background: #8B5CF6; }
.tab-dot.watch { background: #06B6D4; }

.pool-table {
  --el-table-border-color: var(--card-border);
  --el-table-header-bg-color: var(--bg-light);
}

.stock-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  cursor: pointer;
}

.stock-cell:hover .stock-name {
  color: var(--primary);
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

.date-text {
  font-size: 13px;
  color: var(--text-secondary);
}

.price-text {
  font-family: var(--font-num);
  font-weight: 500;
  font-size: 13px;
}

.return-text {
  font-family: var(--font-num);
  font-weight: 600;
  font-size: 13px;
}

.action-buttons {
  display: flex;
  gap: 2px;
  justify-content: center;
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

.kline-body {
  min-height: 200px;
}

.kline-empty {
  text-align: center;
  padding: 60px 20px;
  color: var(--text-muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

@media (max-width: 768px) {
  .page-header {
    flex-direction: column;
    align-items: stretch;
  }

  .card-toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .pool-tabs {
    margin-bottom: 0;
  }

  .el-input {
    width: 100% !important;
  }
}
</style>
