import request from './request'

export const getSnapshot = () => request.get('/intraday/snapshot')
export const recordNode = (nodeLabel) => request.post('/intraday/node', null, { params: { node_label: nodeLabel } })
export const getNodes = (date) => request.get('/intraday/nodes', { params: { date } })
