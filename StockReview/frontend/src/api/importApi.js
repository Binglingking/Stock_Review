import request from './request'

export const previewStatement = (file) => {
  const form = new FormData()
  form.append('file', file)
  return request.post('/import/preview', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000,
  })
}

export const commitStatement = (records, strategyId) =>
  request.post('/import/commit', { records, strategy_id: strategyId })

export const inboxStatus = () => request.get('/import/inbox-status')
