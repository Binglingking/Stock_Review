<template>
  <div class="import-page page">
    <div class="page-header">
      <div>
        <h2 class="page-title">对账单导入</h2>
        <p class="page-sub">同花顺交割单（Excel/CSV/TXT）上传预览，确认后入库；或直接拖入 inbox 文件夹自动导入</p>
      </div>
    </div>

    <el-tabs v-model="tab" style="margin-bottom: 12px">
      <el-tab-pane label="文件导入" name="file">
        <div class="import-card">
          <el-upload
            drag
            :auto-upload="false"
            :limit="1"
            accept=".xlsx,.csv,.txt"
            :on-change="onFileChange"
            :on-remove="onFileRemove"
          >
            <el-icon class="upload-icon"><UploadFilled /></el-icon>
            <div class="el-upload__text">将交割单拖到此处，或<em>点击上传</em></div>
            <template #tip>
              <div class="el-upload__tip">支持 .xlsx / .csv / .txt，需含列：成交日期、证券代码、证券名称、买卖标志、成交价格、成交数量</div>
            </template>
          </el-upload>

          <el-button v-if="file" type="primary" :loading="previewing" style="margin-top: 12px" @click="doPreview">
            解析预览
          </el-button>
        </div>
      </el-tab-pane>

      <el-tab-pane label="粘贴批量入池" name="paste">
        <div class="import-card">
          <p class="paste-tip">每行一条：<code>代码 名称 价格 [方向] [目标价] [止损价] [信心] [标签]</code></p>
          <el-input
            v-model="pasteText"
            type="textarea"
            :rows="6"
            placeholder="601138 工业富联 69.61 up 80 65 4 AI算力&#10;600206 有研新材 51.76 up 75 56.66 3 央企&#10;000063 中兴通讯 35.88"
          />
          <div class="paste-actions">
            <el-button type="primary" :loading="pasting" @click="doPaste">解析预览</el-button>
          </div>
          <div v-if="pasteResult" class="paste-result">
            <el-tag size="small" type="success">有效 {{ pasteResult.valid.length }}</el-tag>
            <el-tag v-if="pasteResult.rejected.length" size="small" type="danger">拒绝 {{ pasteResult.rejected.length }}</el-tag>
            <el-table :data="pasteResult.valid" size="small" max-height="220" style="margin-top: 8px">
              <el-table-column prop="stock_code" label="代码" width="75" />
              <el-table-column prop="stock_name" label="名称" width="90" />
              <el-table-column prop="add_price" label="价格" width="80" />
              <el-table-column prop="predict_direction" label="方向" width="60" />
              <el-table-column prop="target_price" label="目标" width="70" />
              <el-table-column prop="stop_price" label="止损" width="70" />
            </el-table>
            <el-button v-if="pasteResult.valid.length" type="primary" style="margin-top: 10px" :loading="pasting" @click="doPasteCommit">
              确认入池（{{ pasteResult.valid.length }} 条）
            </el-button>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <template v-if="preview">
      <div class="stat-grid">
        <div class="mini-stat"><span class="ms-label">共解析</span><span class="ms-num">{{ preview.total }}</span></div>
        <div class="mini-stat good"><span class="ms-label">有效</span><span class="ms-num">{{ preview.valid }}</span></div>
        <div class="mini-stat warn"><span class="ms-label">重复</span><span class="ms-num">{{ preview.duplicates }}</span></div>
        <div class="mini-stat bad"><span class="ms-label">被拒</span><span class="ms-num">{{ preview.rejected }}</span></div>
      </div>

      <div v-if="preview.records.length" class="preview-card">
        <h3 class="preview-title">有效记录（{{ preview.records.length }} 条）</h3>
        <el-table :data="preview.records" size="small" max-height="300">
          <el-table-column prop="trade_date" label="日期" width="95" />
          <el-table-column prop="stock_code" label="代码" width="70" />
          <el-table-column prop="stock_name" label="名称" min-width="80" />
          <el-table-column label="方向" width="55">
            <template #default="{ row }">
              <el-tag size="small" :type="row.action === 'buy' ? 'danger' : 'success'" effect="dark">
                {{ row.action === 'buy' ? '买' : '卖' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="price" label="价格" width="75" />
          <el-table-column prop="quantity" label="数量" width="75" />
          <el-table-column prop="fee" label="费用" width="70" />
        </el-table>
        <el-button type="primary" style="margin-top: 12px" :loading="committing" @click="doCommit">
          确认入库（{{ preview.records.length }} 条）
        </el-button>
      </div>

      <div v-if="preview.rejected_list.length" class="preview-card">
        <h3 class="preview-title warn">被拒记录（非沪深主板）</h3>
        <el-table :data="preview.rejected_list" size="small" max-height="150">
          <el-table-column prop="stock_code" label="代码" width="80" />
          <el-table-column prop="stock_name" label="名称" width="100" />
          <el-table-column prop="reason" label="原因" />
        </el-table>
      </div>
    </template>

    <div class="inbox-card">
      <p class="inbox-title">inbox 自动监听</p>
      <p class="inbox-desc">
        {{ status.watching ? '监听中' : '未监听' }} ｜ 目录：{{ status.inbox_dir }}
        <br />把交割单文件直接拖入该文件夹，系统自动解析入库并归档。
      </p>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { previewStatement, commitStatement, inboxStatus } from '../api/importApi'
import { previewPoolText, commitPoolRecords } from '../api/poolImport'

const tab = ref('file')
const file = ref(null)
const previewing = ref(false)
const committing = ref(false)
const preview = ref(null)
const status = ref({ watching: false, inbox_dir: '' })
const pasteText = ref('')
const pasting = ref(false)
const pasteResult = ref(null)

const onFileChange = (f) => { file.value = f.raw }
const onFileRemove = () => { file.value = null; preview.value = null }

const doPreview = async () => {
  if (!file.value) return
  previewing.value = true
  try {
    preview.value = await previewStatement(file.value)
    if (!preview.value.records.length) ElMessage.warning(preview.value.message || '无有效记录')
  } catch (e) { /* 拦截器提示 */ } finally { previewing.value = false }
}

const doCommit = async () => {
  committing.value = true
  try {
    const r = await commitStatement(preview.value.records)
    ElMessage.success(`入库 ${r.imported} 条，跳过重复 ${r.skipped} 条`)
    preview.value = null
    file.value = null
  } finally { committing.value = false }
}

const doPaste = async () => {
  if (!pasteText.value.trim()) return ElMessage.warning('请粘贴数据')
  pasting.value = true
  try {
    pasteResult.value = await previewPoolText(pasteText.value)
    if (!pasteResult.value.valid.length) ElMessage.warning('无有效记录')
  } finally { pasting.value = false }
}

const doPasteCommit = async () => {
  pasting.value = true
  try {
    const r = await commitPoolRecords(pasteResult.value.valid)
    ElMessage.success(`入池 ${r.imported} 条`)
    pasteResult.value = null
    pasteText.value = ''
  } finally { pasting.value = false }
}

onMounted(async () => { status.value = await inboxStatus() })
</script>

<style scoped>
.import-card, .preview-card, .inbox-card {
  background: var(--bg-card, #fff); border: 1px solid var(--border, #e2e8f0);
  border-radius: var(--radius-lg, 12px); padding: 16px; margin-bottom: 12px;
}
.upload-icon { font-size: 40px; color: var(--primary, #1e40af); }
.stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; margin-bottom: 12px; }
.mini-stat { background: var(--bg-card, #fff); border: 1px solid var(--border, #e2e8f0);
  border-radius: 10px; padding: 10px 14px; }
.ms-label { display: block; font-size: 12px; color: var(--text-muted, #64748b); }
.ms-num { font-size: 20px; font-weight: 600; }
.mini-stat.good .ms-num { color: #10b981; }
.mini-stat.warn .ms-num { color: #f59e0b; }
.mini-stat.bad .ms-num { color: #ef4444; }
.preview-title { font-size: 13px; font-weight: 600; margin: 0 0 8px; }
.preview-title.warn { color: #f59e0b; }
.inbox-card { background: var(--bg-secondary, #f8fafc); }
.inbox-title { font-size: 13px; font-weight: 600; margin: 0 0 6px; }
.inbox-desc { font-size: 12px; color: var(--text-muted, #64748b); margin: 0; line-height: 1.7; }
</style>
