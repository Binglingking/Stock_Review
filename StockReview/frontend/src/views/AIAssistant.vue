<template>
  <div class="ai-page page">
    <div class="page-header">
      <div>
        <h2 class="page-title">AI 助手</h2>
        <p class="page-sub">
          自然语言操作平台
          <el-tag size="small" :type="config.enabled ? 'success' : 'info'" style="margin-left:6px">
            {{ config.enabled ? `LLM 模式（${config.model}）` : '关键词模式（未配置 LLM）' }}
          </el-tag>
        </p>
      </div>
    </div>

    <div class="chat-card">
      <div ref="chatBox" class="chat-body">
        <div v-if="!messages.length" class="chat-empty">
          <p>试试这样说：</p>
          <el-tag v-for="s in suggestions" :key="s" size="small" class="sug-tag" @click="quickSend(s)">{{ s }}</el-tag>
        </div>
        <div v-for="(m, i) in messages" :key="i" class="msg-row" :class="m.role">
          <div class="msg-bubble" :class="m.role">
            <template v-if="m.role === 'user'">{{ m.text }}</template>
            <template v-else>
              <p class="msg-proposal">{{ m.proposal }}</p>
              <div v-if="m.preview?.records?.length" class="msg-preview">
                <span v-for="r in m.preview.records" :key="r.source_line" class="pv-row">
                  {{ r.stock_code }} {{ r.stock_name }} {{ r.add_price }} {{ r.predict_direction }}
                </span>
                <span v-if="m.preview.total > m.preview.records.length" class="pv-more">…共 {{ m.preview.total }} 条</span>
              </div>
              <div v-if="m.requires_confirm" class="msg-actions">
                <el-button size="small" type="primary" :loading="m.executing" @click="confirm(m)">确认执行</el-button>
                <el-button size="small" @click="cancel(m)">取消</el-button>
              </div>
              <p v-if="m.result" class="msg-result" :class="{ err: !m.result.ok }">{{ m.result.message }}</p>
            </template>
          </div>
        </div>
      </div>
      <div class="chat-input">
        <el-input
          v-model="input"
          type="textarea"
          :rows="2"
          placeholder="如：新建策略、批量导入、查日报、停用策略X…"
          @keydown.enter.exact.prevent="send"
        />
        <el-button type="primary" :loading="sending" @click="send">发送</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { chat, confirmAction, getConfig } from '../api/assistant'

const messages = ref([])
const input = ref('')
const sending = ref(false)
const config = ref({ enabled: false, model: '' })
const chatBox = ref(null)

const suggestions = [
  '新建策略：尾盘买回踩5日线，止损-8%',
  '批量导入：\n601138 工业富联 69.61\n600206 有研新材 51.76',
  '查一下今天的日报',
  '止损止盈规则怎么算？',
]

const scrollBottom = async () => {
  await nextTick()
  if (chatBox.value) chatBox.value.scrollTop = chatBox.value.scrollHeight
}

const send = async () => {
  const text = input.value.trim()
  if (!text || sending.value) return
  messages.value.push({ role: 'user', text })
  input.value = ''
  sending.value = true
  scrollBottom()
  try {
    const r = await chat(text)
    const msg = {
      role: 'ai', intent: r.intent, proposal: r.proposal,
      requires_confirm: r.requires_confirm, preview: r.preview || null,
      params: r.params || {}, executing: false, result: null,
    }
    messages.value.push(msg)
    // 无需确认的指令（查日报/问规则）自动执行并展示结果
    if (!r.requires_confirm && r.intent !== 'unknown') {
      confirm(msg)
    }
  } catch (e) {
    messages.value.push({ role: 'ai', proposal: '请求失败，请稍后再试', requires_confirm: false })
  } finally {
    sending.value = false
    scrollBottom()
  }
}

const quickSend = (s) => { input.value = s; send() }

const confirm = async (m) => {
  m.executing = true
  try {
    m.result = await confirmAction(m.intent, m.params)
    if (m.result.ok) m.requires_confirm = false
  } catch (e) {
    m.result = { ok: false, message: '执行失败' }
  } finally {
    m.executing = false
  }
}

const cancel = (m) => { m.requires_confirm = false; m.result = { ok: true, message: '已取消' } }

onMounted(async () => { config.value = await getConfig() })
</script>

<style scoped>
.chat-card { background: var(--bg-card, #fff); border: 1px solid var(--border, #e2e8f0);
  border-radius: var(--radius-lg, 12px); display: flex; flex-direction: column; height: calc(100vh - 180px); }
.chat-body { flex: 1; overflow-y: auto; padding: 14px; }
.chat-empty { color: var(--text-muted, #64748b); font-size: 13px; }
.chat-empty p { margin: 0 0 10px; }
.sug-tag { margin: 0 6px 8px 0; cursor: pointer; white-space: normal; height: auto; padding: 4px 8px; }
.msg-row { display: flex; margin-bottom: 12px; }
.msg-row.user { justify-content: flex-end; }
.msg-bubble { max-width: 85%; padding: 8px 12px; border-radius: 12px; font-size: 13px; line-height: 1.6; }
.msg-bubble.user { background: var(--primary, #1e40af); color: #fff; border-bottom-right-radius: 4px; }
.msg-bubble.ai { background: var(--bg-secondary, #f8fafc); border: 0.5px solid var(--border, #e2e8f0);
  border-bottom-left-radius: 4px; }
.msg-proposal { margin: 0 0 6px; }
.msg-preview { display: flex; flex-direction: column; gap: 2px; margin-bottom: 8px; font-size: 12px;
  color: var(--text-muted, #64748b); }
.pv-more { color: var(--primary, #1e40af); }
.msg-actions { display: flex; gap: 8px; margin-top: 8px; }
.msg-result { margin: 8px 0 0; font-size: 12px; color: #10b981; }
.msg-result.err { color: #ef4444; }
.chat-input { display: flex; gap: 10px; padding: 10px 14px; border-top: 1px solid var(--border, #e2e8f0); align-items: flex-end; }
</style>
