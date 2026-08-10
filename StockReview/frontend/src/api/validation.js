import request from './request'

export const getValidationSummary = (params) => request.get('/strategy/validation-summary', { params })
