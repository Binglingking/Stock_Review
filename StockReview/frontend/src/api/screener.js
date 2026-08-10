import request from './request'

export const runScreening = (strategyId, force = false) =>
  request.post(`/screener/run/${strategyId}`, null, { params: { force } })
export const getScreeningResults = (strategyId, date) =>
  request.get('/screener/results', { params: { strategy_id: strategyId, date } })
