<template>
  <div class="review-page">
    <div class="page-header">
      <div>
        <h2 class="page-title">复盘笔记</h2>
        <p class="page-subtitle">记录交易心得与反思</p>
      </div>
      <el-button type="primary" @click="openCreate" :icon="Plus">新建笔记</el-button>
    </div>

    <div class="content-card card">
      <div class="card-toolbar">
        <el-input
          v-model="search"
          placeholder="搜索标题 / 内容 / 标签 / 股票..."
          clearable
          style="width: 280px"
          @input="onSearchInput"
          @clear="fetchNotes"
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <TagFilter :tags="allTags" v-model="selectedTag" @update:modelValue="fetchNotes" />
      </div>

      <div class="timeline-container" v-loading="loading">
        <div v-for="note in notes" :key="note.id" class="timeline-item">
          <div class="timeline-left">
            <div class="timeline-dot" :class="note.ref_type"></div>
            <div class="timeline-line"></div>
          </div>
          <div class="timeline-content">
            <div class="note-card card">
              <div class="note-header">
                <div class="note-meta">
                  <span class="note-date">{{ note.note_date }}</span>
                  <span class="note-type badge" :class="refTypeBadgeClass(note.ref_type)">{{ refTypeLabel(note.ref_type) }}</span>
                  <span v-if="note.ref_name" class="ref-name">
                    <el-icon><Link /></el-icon>{{ note.ref_name }}
                  </span>
                </div>
                <div class="note-actions">
                  <el-button link type="primary" size="small" title="编辑" @click="editNote(note)">
                    <el-icon><Edit /></el-icon>
                  </el-button>
                  <el-button link type="danger" size="small" title="删除" @click="handleDelete(note.id)">
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </div>
              </div>
              <h3 class="note-title">{{ note.title }}</h3>
              <div v-if="note.error_tags" class="note-tags">
                <span v-for="tag in note.error_tags.split(',')" :key="tag" class="tag-item">
                  {{ tag.trim() }}
                </span>
              </div>
              <div v-if="note.content" class="note-content">
                <MdPreview :model-value="note.content" />
              </div>
            </div>
          </div>
        </div>

        <div v-if="!notes.length && !loading" class="empty-state">
          <el-icon :size="48" color="#CBD5E1"><Notebook /></el-icon>
          <p>暂无复盘笔记</p>
          <el-button type="primary" plain @click="openCreate">写下第一篇笔记</el-button>
        </div>
      </div>
    </div>

    <el-dialog v-model="showEditor" :title="editingId ? '编辑笔记' : '新建笔记'" width="640px" destroy-on-close class="note-dialog">
      <el-form :model="noteForm" label-width="80px" :rules="noteRules" ref="noteFormRef" class="note-form">
        <el-form-item label="笔记日期" prop="note_date">
          <el-date-picker v-model="noteForm.note_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="关联类型" prop="ref_type">
          <el-select v-model="noteForm.ref_type" style="width: 100%">
            <el-option label="股票池" value="pool" />
            <el-option label="持仓" value="holding" />
            <el-option label="每日复盘" value="daily" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="noteForm.ref_type !== 'daily'" label="关联记录" prop="ref_id">
          <el-select v-model="noteForm.ref_id" filterable clearable style="width: 100%" placeholder="选择关联的股票/持仓记录">
            <el-option
              v-for="opt in refOptions"
              :key="opt.id"
              :label="opt.label"
              :value="opt.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="笔记标题" prop="title">
          <el-input v-model="noteForm.title" placeholder="输入笔记标题" maxlength="100" />
        </el-form-item>
        <el-form-item label="错误标签">
          <el-input v-model="noteForm.error_tags" placeholder="多个标签用逗号分隔，如 追高,仓位" />
        </el-form-item>
        <el-form-item label="笔记内容">
          <MdEditor
            v-model="noteForm.content"
            :toolbars="editorToolbars"
            style="height: 280px"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showEditor = false">取消</el-button>
        <el-button type="primary" @click="handleSave" :loading="saving">保存笔记</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount } from 'vue'
import { Plus, Search, Edit, Delete, Notebook, Link } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { MdEditor, MdPreview } from 'md-editor-v3'
import 'md-editor-v3/lib/style.css'
import TagFilter from '../components/common/TagFilter.vue'
import { getReviewList, createReview, updateReview, deleteReview, getReviewTags } from '../api/reviewNote'
import { getPoolList } from '../api/stockPool'
import { getCurrentHoldings } from '../api/holding'
import { REF_TYPES } from '../utils/constants'
import { debounce } from '../utils/debounce'

const search = ref('')
const selectedTag = ref('')
const notes = ref([])
const allTags = ref([])
const showEditor = ref(false)
const editingId = ref(null)
const loading = ref(false)
const saving = ref(false)
const noteFormRef = ref(null)
const poolOptions = ref([])
const holdingOptions = ref([])

const noteForm = reactive({
  note_date: '',
  ref_type: 'daily',
  ref_id: null,
  title: '',
  content: '',
  error_tags: '',
})

const editorToolbars = [
  'bold', 'italic', 'strikeThrough', '|',
  'title', 'quote', 'unorderedList', 'orderedList', '|',
  'link', 'code', 'codeRow', '|',
  'preview', 'undo', 'redo',
]

const noteRules = {
  note_date: [{ required: true, message: '请选择笔记日期', trigger: 'change' }],
  title: [
    { required: true, message: '请输入笔记标题', trigger: 'blur' },
    { max: 100, message: '标题不能超过100字', trigger: 'blur' },
  ],
}

const refOptions = computed(() => {
  if (noteForm.ref_type === 'pool') return poolOptions.value
  if (noteForm.ref_type === 'holding') return holdingOptions.value
  return []
})

function refTypeLabel(type) {
  return REF_TYPES[type] || type
}

function refTypeBadgeClass(type) {
  if (type === 'pool') return 'badge-primary'
  if (type === 'holding') return 'badge-warning'
  return 'badge-profit'
}

const onSearchInput = debounce(() => {
  fetchNotes()
}, 400)

async function fetchNotes() {
  loading.value = true
  try {
    notes.value = await getReviewList({ search: search.value || undefined, tag: selectedTag.value || undefined })
  } catch {
    // 拦截器已提示
  } finally {
    loading.value = false
  }
}

async function fetchTags() {
  try {
    allTags.value = await getReviewTags()
  } catch {
    // 忽略
  }
}

async function fetchRefOptions() {
  try {
    const [pools, holdings] = await Promise.all([getPoolList({}), getCurrentHoldings()])
    poolOptions.value = pools.map(p => ({ id: p.id, label: `${p.stock_name}(${p.stock_code})` }))
    holdingOptions.value = holdings.map(h => ({ id: h.stock_code, label: `${h.stock_name}(${h.stock_code}) 持仓${h.net_qty}股` }))
  } catch {
    // 忽略
  }
}

function openCreate() {
  editingId.value = null
  Object.assign(noteForm, { note_date: '', ref_type: 'daily', ref_id: null, title: '', content: '', error_tags: '' })
  fetchRefOptions()
  showEditor.value = true
}

function editNote(note) {
  editingId.value = note.id
  Object.assign(noteForm, {
    note_date: note.note_date,
    ref_type: note.ref_type,
    ref_id: note.ref_id ?? null,
    title: note.title,
    content: note.content || '',
    error_tags: note.error_tags || '',
  })
  fetchRefOptions()
  showEditor.value = true
}

async function handleSave() {
  try {
    await noteFormRef.value.validate()
  } catch {
    ElMessage.warning('请填写必填项（日期、标题）')
    return
  }
  saving.value = true
  try {
    const payload = {
      ...noteForm,
      ref_id: noteForm.ref_type === 'daily' ? null : noteForm.ref_id,
    }
    if (editingId.value) {
      await updateReview(editingId.value, payload)
      ElMessage.success('笔记已更新')
    } else {
      await createReview(payload)
      ElMessage.success('笔记已创建')
    }
    showEditor.value = false
    fetchNotes()
    fetchTags()
  } catch {
    // 拦截器已提示
  } finally {
    saving.value = false
  }
}

async function handleDelete(id) {
  try {
    await ElMessageBox.confirm('确定删除这篇笔记？', '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await deleteReview(id)
    ElMessage.success('已删除')
    fetchNotes()
  } catch {
    // 拦截器已提示
  }
}

onMounted(() => {
  fetchNotes()
  fetchTags()
})
onBeforeUnmount(() => {
  onSearchInput.cancel?.()
})
</script>

<style scoped>
.review-page {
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

.timeline-container {
  padding: 20px;
  min-height: 200px;
}

.timeline-item {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
}

.timeline-left {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 20px;
  flex-shrink: 0;
}

.timeline-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: var(--primary);
  border: 2px solid var(--card-bg);
  box-shadow: 0 0 0 2px var(--primary-lighter);
  z-index: 1;
  flex-shrink: 0;
}

.timeline-dot.pool {
  background: #F59E0B;
  box-shadow: 0 0 0 2px #FEF3C7;
}

.timeline-dot.holding {
  background: #8B5CF6;
  box-shadow: 0 0 0 2px #EDE9FE;
}

.timeline-dot.daily {
  background: var(--primary);
  box-shadow: 0 0 0 2px var(--primary-lighter);
}

.timeline-line {
  width: 2px;
  flex: 1;
  background: var(--card-border);
  margin-top: 4px;
}

.timeline-content {
  flex: 1;
  min-width: 0;
}

.note-card {
  padding: 16px;
  margin-bottom: 0;
}

.note-card:hover {
  border-color: var(--primary-lighter);
}

.note-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 10px;
  gap: 8px;
  flex-wrap: wrap;
}

.note-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.note-date {
  font-size: 13px;
  font-weight: 600;
  color: var(--primary);
}

.ref-name {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 12px;
  color: var(--text-secondary);
  background: var(--bg-light);
  padding: 2px 8px;
  border-radius: 4px;
}

.note-actions {
  display: flex;
  gap: 4px;
}

.note-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text);
  margin-bottom: 8px;
  line-height: 1.4;
}

.note-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}

.tag-item {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 600;
  background: var(--warning-bg);
  color: var(--warning);
}

.note-content {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.6;
  padding: 10px 12px;
  background: var(--bg-light);
  border-radius: var(--radius);
}

.note-content :deep(.md-editor-preview) {
  background: transparent;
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

.note-form {
  padding: 0 10px;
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

  .el-input {
    width: 100% !important;
  }
}
</style>
