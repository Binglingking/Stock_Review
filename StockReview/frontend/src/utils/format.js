import dayjs from 'dayjs'

export function formatMoney(value, decimals = 2) {
  if (value == null) return '--'
  return value.toLocaleString('zh-CN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })
}

export function formatPercent(value, decimals = 2) {
  if (value == null) return '--'
  const sign = value > 0 ? '+' : ''
  return `${sign}${value.toFixed(decimals)}%`
}

export function formatDate(date) {
  if (!date) return '--'
  return dayjs(date).format('YYYY-MM-DD')
}

export function pnlClass(value) {
  if (value > 0) return 'text-profit'
  if (value < 0) return 'text-loss'
  return ''
}

export function pnlBgClass(value) {
  if (value > 0) return 'bg-profit'
  if (value < 0) return 'bg-loss'
  return ''
}
