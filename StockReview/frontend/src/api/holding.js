import request from './request'

export const getAllHoldings = () => request.get('/holding')
export const getCurrentHoldings = () => request.get('/holding/current')
export const getClosedPositions = () => request.get('/holding/closed')
export const getHoldingSummary = () => request.get('/holding/summary')
export const createHolding = (data) => request.post('/holding', data)
export const updateHolding = (id, data) => request.put(`/holding/${id}`, data)
export const deleteHolding = (id) => request.delete(`/holding/${id}`)
