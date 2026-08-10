import request from './request'

export const getSettings = () => request.get('/settings')
export const updateSettings = (data) => request.put('/settings', data)

// 备份：下载 db 文件（使用 fetch 以支持文件名）
export const downloadBackup = async () => {
  const resp = await fetch('/api/v1/settings/backup')
  if (!resp.ok) {
    const detail = await resp.json().catch(() => null)
    throw new Error(detail?.detail || '备份导出失败')
  }
  const blob = await resp.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `stockreview_backup_${new Date().toISOString().slice(0, 10)}.db`
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

// 恢复：上传 db 文件
export const restoreBackup = async (file) => {
  const form = new FormData()
  form.append('file', file)
  const resp = await fetch('/api/v1/settings/restore', { method: 'POST', body: form })
  if (!resp.ok) {
    const detail = await resp.json().catch(() => null)
    throw new Error(detail?.detail || '恢复失败')
  }
  return resp.json()
}
