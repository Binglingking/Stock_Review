import request from './request'

export const chat = (text) => request.post('/assistant/chat', { text })
export const confirmAction = (intent, params) => request.post('/assistant/confirm', { intent, params })
export const getConfig = () => request.get('/assistant/config')
