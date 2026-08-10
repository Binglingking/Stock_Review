import request from './request'

export const getReviewList = (params) => request.get('/review', { params })
export const getReviewDetail = (id) => request.get(`/review/${id}`)
export const createReview = (data) => request.post('/review', data)
export const updateReview = (id, data) => request.put(`/review/${id}`, data)
export const deleteReview = (id) => request.delete(`/review/${id}`)
export const getReviewTags = () => request.get('/review/tags')
