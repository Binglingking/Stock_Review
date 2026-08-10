import request from './request'

export const getKline = (stockCode, days = 250) => request.get(`/kline/${stockCode}`, { params: { days } })
