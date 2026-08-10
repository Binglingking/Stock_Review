<template>
  <div class="strategy-page page">
    <div class="page-header">
      <div>
        <h2 class="page-title">策略管理</h2>
        <p class="page-sub">策略 = 数据，预设模板可复制改造，自定义策略可迭代版本</p>
      </div>
      <el-button type="primary" size="small" @click="openCreate">新建策略</el-button>
    </div>

    <el-tabs v-model="tab">
      <el-tab-pane label="模板库" name="presets">
        <div class="strategy-grid">
          <div v-for="s in presets" :key="s.id" class="strategy-card">
            <div class="card-top">
              <el-tag size="small" :type="systemTag(s.system)">{{ systemLabel(s.system) }}</el-tag>
              <el-tag size="small" effect="plain">{{ s.template_key }}</el-tag>
              <el-tag size="small" :type="statusTag(s.status)">{{ statusLabel(s.status) }}</el-tag>
            </div>
            <h3 class="card-title">{{ s.name }}</h3>
            <p class="card-desc">{{ s.description }}</p>
            <div class="card-meta">
              <span>触发：{{ scheduleLabel(s.schedule) }}</span>
              <span v-if="s.risk?.stop_loss_pct">止损 {{ s.risk.stop_loss_pct }}%</span>
            </div>
            <div class="card-actions">
              <el-button size="small" type="primary" plain @click="activate(s)">启用</el-button>
              <el-button size="small" @click="copyTemplate(s)">复制改造</el-button>
              <el-button size="small" text @click="showDetail(s)">详情</el-button>
            </div>
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="我的策略" name="mine">
        <el-table :data="mine" size="small" style="width: 100%">
          <el-table-column prop="name" label="策略名" min-width="110" />
          <el-table-column label="体系" width="70">
            <template #default="{ row }">
              <el-tag size="small" :type="systemTag(row.system)">{{ systemLabel(row.system) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="70">
            <template #default="{ row }">
              <el-tag size="small" :type="statusTag(row.status)">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="version" label="版本" width="60" />
          <el-table-column label="操作" width="200" fixed="right">
            <template #default="{ row }">
              <el-button v-if="row.status !== 'active'" size="small" text @click="activate(row)">启用</el-button>
              <el-button v-if="row.status === 'active'" size="small" text @click="change(row, 'paused')">暂停</el-button>
              <el-button size="small" text @click="copyTemplate(row)">复制</el-button>
              <el-button size="small" text type="warning" @click="change(row, 'archived')">归档</el-button>
              <el-button v-if="row.source === 'custom'" size="small" text type="danger" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
      <el-tab-pane label="验证看板" name="validate">
        <el-table :data="summary" size="small" style="width: 100%">
          <el-table-column prop="name" label="策略" min-width="110" />
          <el-table-column label="体系" width="70">
            <template #default="{ row }">
              <el-tag size="small" :type="systemTag(row.system)">{{ systemLabel(row.system) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="70">
            <template #default="{ row }">
              <el-tag size="small" :type="statusTag(row.status)">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="口径A·入池T+N" width="150">
            <template #default="{ row }">
              <span v-if="row.pool_tn.judged">
                胜率 <b :class="rateClass(row.pool_tn.win_rate)">{{ row.pool_tn.win_rate }}%</b>
                <span class="cell-sub">（{{ row.pool_tn.judged }} 判定 / {{ row.pool_tn.samples }} 样本）</span>
              </span>
              <span v-else class="cell-sub">暂无数据</span>
            </template>
          </el-table-column>
          <el-table-column label="口径B·实际持仓" width="170">
            <template #default="{ row }">
              <span v-if="row.holding_pnl.samples">
                胜率 <b :class="rateClass(row.holding_pnl.win_rate)">{{ row.holding_pnl.win_rate }}%</b>
                <span class="cell-sub">盈亏 {{ row.holding_pnl.total_pnl }}（{{ row.holding_pnl.samples }} 笔）</span>
              </span>
              <span v-else class="cell-sub">暂无数据</span>
            </template>
          </el-table-column>
          <el-table-column label="盈亏比/期望" width="130">
            <template #default="{ row }">
              <span v-if="row.holding_pnl.samples" class="cell-sub">
                {{ row.holding_pnl.profit_loss_ratio || '-' }} / {{ row.holding_pnl.expected_value ?? '-' }}
              </span>
              <span v-else class="cell-sub">-</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="80" fixed="right">
            <template #default="{ row }">
              <el-button size="small" text @click="showDetailById(row.id)">详情</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="detailVisible" title="策略详情" width="90%">
      <template v-if="detail">
        <p class="detail-desc">{{ detail.description }}</p>
        <h4>条件集</h4>
        <pre class="detail-pre">{{ JSON.stringify(detail.conditions, null, 2) }}</pre>
        <h4>风控</h4>
        <pre class="detail-pre">{{ JSON.stringify(detail.risk, null, 2) }}</pre>
        <h4>验证指标（双口径）</h4>
        <el-button size="small" type="primary" plain :loading="validating" @click="loadValidation">查看验证</el-button>
        <div v-if="validation" class="validation-grid">
          <div class="v-card">
            <p class="v-title">口径A · 入池 T+N</p>
            <p>样本 {{ validation.pool_tn.samples }} ｜ 判定 {{ validation.pool_tn.judged }}</p>
            <p class="v-num">{{ validation.pool_tn.win_rate }}%</p>
          </div>
          <div class="v-card">
            <p class="v-title">口径B · 实际持仓</p>
            <p>已平仓 {{ validation.holding_pnl.samples }} 笔 ｜ 盈亏 {{ validation.holding_pnl.total_pnl }}</p>
            <p class="v-num">{{ validation.holding_pnl.win_rate }}%</p>
            <p v-if="validation.holding_pnl.profit_loss_ratio" class="v-sub">
              盈亏比 {{ validation.holding_pnl.profit_loss_ratio }} ｜ 期望 {{ validation.holding_pnl.expected_value }}
            </p>
          </div>
        </div>
      </template>
    </el-dialog>

    <el-dialog v-model="createVisible" title="新建策略" width="90%">
      <el-form label-position="top">
        <el-form-item label="策略名"><el-input v-model="form.name" placeholder="如：尾盘回踩 5 日线" /></el-form-item>
        <el-form-item label="描述"><el-input v-model="form.description" type="textarea" :rows="3" /></el-form-item>
        <el-form-item label="触发时机">
          <el-select v-model="form.schedule" style="width: 100%">
            <el-option label="手动触发" value="manual" />
            <el-option label="每日早盘前" value="daily_morning" />
            <el-option label="每日盘后" value="daily_close" />
            <el-option label="14:00 盘中" value="14:00" />
            <el-option label="9:15 盘前" value="9:15" />
          </el-select>
        </el-form-item>
        <el-form-item label="条件集 JSON（可选，高级）">
          <el-input v-model="form.conditionsText" type="textarea" :rows="5" placeholder='{"filters":[{"field":"pattern","op":"in","value":["回踩5日线"]}],"logic":"and"}' />
        </el-form-item>
        <el-form-item label="风控 JSON（可选）">
          <el-input v-model="form.riskText" type="textarea" :rows="3" placeholder='{"stop_loss_pct":-8,"max_position_pct":40}' />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="submitCreate">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  listStrategies, listPresets, createStrategy, changeStatus, deleteStrategy, getValidation,
} from '../api/strategy'
import { getValidationSummary } from '../api/validation'

const tab = ref('presets')
const presets = ref([])
const mine = ref([])
const summary = ref([])
const detailVisible = ref(false)
const detail = ref(null)
const validation = ref(null)
const validating = ref(false)
const createVisible = ref(false)
const creating = ref(false)
const form = ref({ name: '', description: '', schedule: 'manual', conditionsText: '', riskText: '' })

const systemLabel = (s) => ({ mainline: '主线', tactical: '短线', custom: '自定义' }[s] || s)
const systemTag = (s) => ({ mainline: 'primary', tactical: 'warning', custom: 'info' }[s] || 'info')
const statusLabel = (s) => ({ draft: '草稿', active: '启用', paused: '暂停', archived: '归档' }[s] || s)
const statusTag = (s) => ({ draft: 'info', active: 'success', paused: 'warning', archived: 'info' }[s] || 'info')
const scheduleLabel = (s) => ({ manual: '手动', daily_morning: '每日早盘', daily_close: '每日盘后', '14:00': '14:00', '9:15': '9:15' }[s] || s)

const load = async () => {
  presets.value = await listPresets()
  mine.value = await listStrategies()
  summary.value = await getValidationSummary()
}

const rateClass = (r) => (r >= 60 ? 'rate-good' : r >= 40 ? 'rate-mid' : 'rate-bad')
const showDetailById = async (id) => {
  const s = mine.value.find((x) => x.id === id) || presets.value.find((x) => x.id === id)
  if (s) showDetail(s)
}

const activate = async (s) => {
  await changeStatus(s.id, 'active')
  ElMessage.success(`${s.name} 已启用`)
  load()
}
const change = async (s, status) => {
  await changeStatus(s.id, status)
  ElMessage.success(`${s.name} 已${statusLabel(status)}`)
  load()
}
const remove = async (s) => {
  await ElMessageBox.confirm(`确认删除策略「${s.name}」？`, '删除确认', { type: 'warning' })
  await deleteStrategy(s.id)
  ElMessage.success('已删除')
  load()
}
const copyTemplate = async (s) => {
  await ElMessageBox.confirm(`复制「${s.name}」为新版本自定义策略？`, '复制改造', { type: 'info' })
  const d = await createStrategy({ name: `${s.name} v2`, from_template_id: s.id })
  ElMessage.success(`已创建 ${d.name}（自定义 v${d.version}）`)
  load()
}
const showDetail = (s) => {
  detail.value = s
  validation.value = null
  detailVisible.value = true
}
const loadValidation = async () => {
  validating.value = true
  try {
    validation.value = await getValidation(detail.value.id)
  } finally {
    validating.value = false
  }
}
const openCreate = () => {
  form.value = { name: '', description: '', schedule: 'manual', conditionsText: '', riskText: '' }
  createVisible.value = true
}
const submitCreate = async () => {
  if (!form.value.name) return ElMessage.warning('请填写策略名')
  creating.value = true
  try {
    const payload = { name: form.value.name, description: form.value.description || undefined, schedule: form.value.schedule }
    if (form.value.conditionsText.trim()) payload.conditions = JSON.parse(form.value.conditionsText)
    if (form.value.riskText.trim()) payload.risk = JSON.parse(form.value.riskText)
    await createStrategy(payload)
    ElMessage.success('策略已创建（草稿状态）')
    createVisible.value = false
    load()
  } catch (e) {
    ElMessage.error('条件集 JSON 格式有误，请检查')
  } finally {
    creating.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.strategy-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.strategy-card {
  background: var(--bg-card, #fff); border: 1px solid var(--border, #e2e8f0);
  border-radius: var(--radius-lg, 12px); padding: 12px 14px; display: flex; flex-direction: column; gap: 8px;
}
.card-top { display: flex; gap: 6px; }
.card-title { font-size: 14px; font-weight: 600; margin: 0; }
.card-desc { font-size: 12px; color: var(--text-muted, #64748b); margin: 0; line-height: 1.5;
  display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.card-meta { font-size: 12px; color: var(--text-muted, #64748b); display: flex; gap: 10px; }
.card-actions { display: flex; gap: 6px; margin-top: auto; }
.detail-desc { font-size: 13px; color: var(--text-muted); }
.detail-pre { background: var(--bg-secondary, #f8fafc); border-radius: 8px; padding: 10px; font-size: 11px;
  overflow-x: auto; max-height: 200px; }
.validation-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px; }
.v-card { border: 1px solid var(--border, #e2e8f0); border-radius: 10px; padding: 10px 12px; font-size: 12px; }
.v-title { font-weight: 600; margin: 0 0 6px; }
.v-num { font-size: 22px; font-weight: 700; margin: 4px 0; color: var(--primary, #1e40af); }
.v-sub { color: var(--text-muted); }
.cell-sub { color: var(--text-muted, #64748b); font-size: 11px; margin-left: 2px; }
.rate-good { color: #ef4444; }
.rate-mid { color: #f59e0b; }
.rate-bad { color: #10b981; }
</style>
