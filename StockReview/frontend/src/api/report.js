import request from './request'

export const getDailyReport = (date) => request.get('/reports/daily', { params: { report_date: date } })
export const generateReport = (date) => request.post('/reports/generate', null, { params: { report_date: date } })
export const listReports = (limit = 30) => request.get('/reports/list', { params: { limit } })
