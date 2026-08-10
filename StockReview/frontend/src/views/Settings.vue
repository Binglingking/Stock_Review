<template>
  <div class="settings-page">
    <div class="page-header">
      <div>
        <h2 class="page-title">设置</h2>
        <p class="page-subtitle">系统配置与数据管理</p>
      </div>
    </div>

    <div class="settings-grid">
      <div class="settings-section card">
        <div class="section-header">
          <div class="section-icon icon-ai">
            <el-icon><MagicStick /></el-icon>
          </div>
          <div>
            <h3 class="section-title">AI 助手</h3>
            <p class="section-desc">
              小米 MiMo 接入
              <el-tag size="small" :type="llmStatus.enabled ? 'success' : 'info'" style="margin-left:6px">
                {{ llmStatus.enabled ? 'LLM 模式' : '关键词模式' }}
              </el-tag>
            </p>
          </div>
        </div>
        <div class="section-content">
          <div class="llm-row">
            <span class="info-label">Base URL</span>
            <el-input v-model="llmForm.llm_base_url" size="small" placeholder="https://api.xiaomimimo.com/v1" />
          </div>
          <div class="llm-row">
            <span class="info-label">模型</span>
            <el-input v-model="llmForm.llm_model" size="small" placeholder="mimo-v2.5-pro" />
          </div>
          <div class="llm-row">
            <span class="info-label">API Key</span>
            <el-input v-model="llmForm.llm_api_key" size="small" type="password" show-password
                      :placeholder="llmStatus.has_key ? '已配置（留空保持不变）' : 'sk-xxxxx（仅存本地）'" />
          </div>
          <el-button type="primary" plain :loading="savingLlm" @click="handleSaveLlm" style="width: 100%; margin-top: 12px">
            保存并启用
          </el-button>
          <p class="llm-tip">Key 只保存在本地 settings.json，不会外传。不填则 AI 助手使用关键词模式，功能不缺失。</p>
        </div>
      </div>

      <div class="settings-section card">
        <div class="section-header">
          <div class="section-icon icon-primary">
            <el-icon><Refresh /></el-icon>
          </div>
          <div>
            <h3 class="section-title">数据同步</h3>
            <p class="section-desc">自动同步股票行情数据</p>
          </div>
        </div>
        <div class="section-content">
          <div class="info-row">
            <span class="info-label">上次同步</span>
            <span class="info-value">{{ syncStatus.last_sync_date || '从未同步' }}</span>
          </div>
          <div class="info-row">
            <span class="info-label">跟踪中股票</span>
            <span class="info-value">{{ syncStatus.active_stocks }} 只</span>
          </div>
          <el-button type="primary" :loading="syncing" @click="handleSync" style="width: 100%; margin-top: 12px">
            <el-icon><Refresh /></el-icon>
            {{ syncing ? '同步中...' : '立即同步' }}
          </el-button>
        </div>
      </div>

      <div class="settings-section card">
        <div class="section-header">
          <div class="section-icon icon-warning">
            <el-icon><Coin /></el-icon>
          </div>
          <div>
            <h3 class="section-title">手续费率</h3>
            <p class="section-desc">设置默认交易手续费</p>
          </div>
        </div>
        <div class="section-content">
          <div class="rate-input">
            <span class="rate-label">费率</span>
            <el-input-number
              v-model="feeRate"
              :min="0"
              :max="0.01"
              :step="0.0001"
              :precision="4"
              size="large"
            />
            <span class="rate-hint">{{ (feeRate * 100).toFixed(2) }}%</span>
          </div>
          <el-button type="primary" plain :loading="savingRate" @click="handleSaveRate" style="width: 100%; margin-top: 12px">
            保存费率
          </el-button>
        </div>
      </div>

      <div class="settings-section card">
        <div class="section-header">
          <div class="section-icon icon-profit">
            <el-icon><Download /></el-icon>
          </div>
          <div>
            <h3 class="section-title">数据备份</h3>
            <p class="section-desc">导出数据库文件用于备份</p>
          </div>
        </div>
        <div class="section-content">
          <p class="backup-info">
            备份将导出SQLite数据库文件，包含所有股票池、持仓、交易记录和复盘笔记数据。
          </p>
          <el-button @click="handleBackup" :loading="backingUp" style="width: 100%; margin-top: 12px">
            <el-icon><Download /></el-icon>
            导出备份文件
          </el-button>
          <div class="restore-row">
            <el-upload
              :auto-upload="false"
              :show-file-list="false"
              accept=".db"
              :on-change="handleRestoreChange"
              :disabled="restoring"
            >
              <el-button :loading="restoring" style="width: 100%">
                <el-icon><Upload /></el-icon>
                {{ restoring ? '恢复中...' : '从备份恢复' }}
              </el-button>
            </el-upload>
            <p class="restore-warn">恢复将覆盖当前全部数据，操作前请先导出备份</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Coin, Download, Upload, MagicStick } from '@element-plus/icons-vue'
import { syncPrices, getSyncStatus } from '../api/sync'
import { getSettings, updateSettings, downloadBackup, restoreBackup } from '../api/settings'
import { getConfig } from '../api/assistant'

const syncStatus = ref({ last_sync_date: null, active_stocks: 0 })
const syncing = ref(false)
const feeRate = ref(0.0003)
const savingRate = ref(false)
const backingUp = ref(false)
const restoring = ref(false)
const llmStatus = ref({ enabled: false, provider: '', model: '', base_url: '', has_key: false })
const llmForm = ref({ llm_base_url: '', llm_model: '', llm_api_key: '' })
const savingLlm = ref(false)

async function fetchStatus() {
  try {
    syncStatus.value = await getSyncStatus()
  } catch {
    // 拦截器已提示
  }
}

async function fetchSettings() {
  try {
    const s = await getSettings()
    if (s.fee_rate != null) feeRate.value = s.fee_rate
    llmStatus.value = await getConfig()
    llmForm.value = {
      llm_base_url: s.llm_base_url || 'https://api.xiaomimimo.com/v1',
      llm_model: s.llm_model || 'mimo-v2.5-pro',
      llm_api_key: '',  // 不回显明文 key
    }
  } catch {
    // 忽略
  }
}

async function handleSaveLlm() {
  savingLlm.value = true
  try {
    const payload = { llm_base_url: llmForm.value.llm_base_url, llm_model: llmForm.value.llm_model }
    // key 留空 = 保持已配置的 key 不变
    if (llmForm.value.llm_api_key && llmForm.value.llm_api_key !== '***') {
      payload.llm_api_key = llmForm.value.llm_api_key
    }
    await updateSettings(payload)
    llmStatus.value = await getConfig()
    llmForm.value.llm_api_key = ''
    ElMessage.success(llmStatus.value.enabled ? 'LLM 模式已启用' : '已保存（填 API Key 后启用 LLM 模式）')
  } catch {
    // 拦截器已提示
  } finally {
    savingLlm.value = false
  }
}

async function handleSync() {
  syncing.value = true
  try {
    const result = await syncPrices()
    const errCount = result.errors?.length || 0
    ElMessage.success(`同步完成: ${result.synced} 只股票${errCount ? `，${errCount} 只失败` : ''}`)
    fetchStatus()
  } catch {
    ElMessage.error('同步失败')
  } finally {
    syncing.value = false
  }
}

async function handleSaveRate() {
  savingRate.value = true
  try {
    await updateSettings({ fee_rate: feeRate.value })
    ElMessage.success('费率已保存')
  } catch {
    // 拦截器已提示
  } finally {
    savingRate.value = false
  }
}

async function handleBackup() {
  backingUp.value = true
  try {
    await downloadBackup()
    ElMessage.success('备份已导出')
  } catch (e) {
    ElMessage.error(e.message || '备份导出失败')
  } finally {
    backingUp.value = false
  }
}

async function handleRestoreChange(file) {
  const raw = file.raw
  if (!raw) return
  try {
    await ElMessageBox.confirm(
      '恢复将覆盖当前全部数据（股票池/持仓/笔记），且不可撤销。\n建议先导出备份。确定继续吗？',
      '危险操作确认',
      { confirmButtonText: '确认恢复', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }
  restoring.value = true
  try {
    const result = await restoreBackup(raw)
    ElMessage.success('恢复成功')
    fetchStatus()
  } catch (e) {
    ElMessage.error(e.message || '恢复失败')
  } finally {
    restoring.value = false
  }
}

onMounted(() => {
  fetchStatus()
  fetchSettings()
})
</script>

<style scoped>
.settings-page {
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.page-header {
  margin-bottom: 20px;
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

.settings-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
  gap: 16px;
}

.settings-section {
  padding: 20px;
}

.section-header {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--card-border);
}

.section-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.icon-primary {
  background: var(--primary-lighter);
  color: var(--primary);
}

.icon-warning {
  background: var(--warning-bg);
  color: var(--warning);
}

.icon-profit {
  background: var(--profit-bg);
  color: var(--profit);
}

.icon-ai {
  background: var(--primary-lighter);
  color: var(--primary);
}

.llm-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}

.llm-row .info-label {
  min-width: 70px;
  flex-shrink: 0;
}

.llm-tip {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 8px;
  line-height: 1.6;
}

.section-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--text);
  margin-bottom: 2px;
}

.section-desc {
  font-size: 13px;
  color: var(--text-secondary);
}

.section-content {
  display: flex;
  flex-direction: column;
}

.info-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
}

.info-label {
  font-size: 14px;
  color: var(--text-secondary);
}

.info-value {
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
  font-family: var(--font-num);
}

.rate-input {
  display: flex;
  align-items: center;
  gap: 12px;
}

.rate-label {
  font-size: 14px;
  color: var(--text-secondary);
  min-width: 30px;
}

.rate-hint {
  font-size: 14px;
  font-weight: 600;
  color: var(--primary);
  font-family: var(--font-num);
  min-width: 60px;
}

.backup-info {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.restore-row {
  margin-top: 10px;
}

.restore-warn {
  font-size: 12px;
  color: var(--loss);
  margin-top: 6px;
  line-height: 1.5;
}

@media (max-width: 768px) {
  .settings-grid {
    grid-template-columns: 1fr;
  }
}
</style>
