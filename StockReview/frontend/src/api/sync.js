import request from './request'

export const syncPrices = () => request.post('/sync/price')
export const backfillStock = (code, startDate) => request.post(`/sync/backfill/${code}`, null, { params: { start_date: startDate } })
export const getSyncStatus = () => request.get('/sync/status')
