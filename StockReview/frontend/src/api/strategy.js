import request from './request'

export const listStrategies = (params) => request.get('/strategy', { params })
export const listPresets = () => request.get('/strategy/presets')
export const createStrategy = (data) => request.post('/strategy', data)
export const updateStrategy = (id, data) => request.put(`/strategy/${id}`, data)
export const changeStatus = (id, status) => request.post(`/strategy/${id}/status`, { status })
export const deleteStrategy = (id) => request.delete(`/strategy/${id}`)
export const runStrategy = (id) => request.post(`/strategy/${id}/run`)
export const getValidation = (id) => request.get(`/strategy/${id}/validation`)
