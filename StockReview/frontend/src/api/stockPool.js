import request from './request'

export const getPoolList = (params) => request.get('/pool', { params })
export const getPoolDetail = (id) => request.get(`/pool/${id}`)
export const createPool = (data) => request.post('/pool', data)
export const updatePool = (id, data) => request.put(`/pool/${id}`, data)
export const deletePool = (id) => request.delete(`/pool/${id}`)
export const closePool = (id) => request.post(`/pool/${id}/close`)
export const getPoolStats = () => request.get('/pool/stats')
