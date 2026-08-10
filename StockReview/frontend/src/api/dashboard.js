import request from './request'

export const getDashboardStats = () => request.get('/dashboard/stats')
export const getStrategyWinRate = () => request.get('/dashboard/strategy-winrate')
export const getSectorHeatmap = () => request.get('/dashboard/sector-heatmap')
export const getMonthlyTrend = () => request.get('/dashboard/monthly-trend')
export const getTopBottom = () => request.get('/dashboard/top-bottom')
export const getSignalAnalysis = () => request.get('/dashboard/signal-analysis')
