import request from './request'

export const previewPoolText = (text) => request.post('/import/pool-preview', { text })
export const commitPoolRecords = (records) => request.post('/import/pool-commit', { records })
