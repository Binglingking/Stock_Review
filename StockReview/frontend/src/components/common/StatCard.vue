<template>
  <div class="stat-card" :class="cardClass">
    <div class="stat-header">
      <div class="stat-icon" :class="iconClass">
        <el-icon :size="16"><component :is="icon" /></el-icon>
      </div>
      <span class="stat-label">{{ label }}</span>
    </div>
    <div class="stat-value" :class="valueClass">{{ displayValue }}</div>
    <div v-if="subtitle" class="stat-sub">
      <span :class="subtitleClass">{{ subtitle }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { TrendCharts, Wallet, Trophy, View } from '@element-plus/icons-vue'
import { formatMoney, formatPercent, pnlClass } from '../../utils/format'

const props = defineProps({
  label: String,
  value: Number,
  type: { type: String, default: 'money' },
  subtitle: String,
  icon: { type: [String, Object], default: TrendCharts },
})

const cardClass = computed(() => {
  if (props.type === 'pnl') {
    if (props.value > 0) return 'card-profit'
    if (props.value < 0) return 'card-loss'
  }
  return ''
})

const iconClass = computed(() => {
  if (props.type === 'pnl') {
    if (props.value > 0) return 'icon-profit'
    if (props.value < 0) return 'icon-loss'
  }
  if (props.type === 'percent') return 'icon-primary'
  if (props.type === 'count') return 'icon-warning'
  return 'icon-primary'
})

const displayValue = computed(() => {
  if (props.value == null) return '--'
  if (props.type === 'percent') return formatPercent(props.value)
  if (props.type === 'count') return props.value
  return `¥${formatMoney(props.value)}`
})

const valueClass = computed(() => {
  if (props.type === 'pnl') return pnlClass(props.value)
  return ''
})

const subtitleClass = computed(() => {
  if (props.subtitle?.startsWith('+')) return 'text-profit'
  if (props.subtitle?.startsWith('-')) return 'text-loss'
  return ''
})
</script>

<style scoped>
.stat-card {
  background: var(--card-bg);
  border: 1px solid var(--card-border);
  border-radius: var(--radius-lg);
  padding: 16px;
  min-width: 0;
  transition: var(--transition);
  position: relative;
  overflow: hidden;
}

.stat-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: var(--primary-gradient);
  opacity: 0;
  transition: var(--transition);
}

.stat-card:hover {
  box-shadow: var(--shadow-md);
  transform: translateY(-2px);
}

.stat-card:hover::before {
  opacity: 1;
}

.stat-card.card-profit::before {
  background: var(--profit-gradient);
  opacity: 1;
}

.stat-card.card-loss::before {
  background: var(--loss-gradient);
  opacity: 1;
}

.stat-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.stat-icon {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.icon-primary {
  background: var(--primary-lighter);
  color: var(--primary);
}

.icon-profit {
  background: var(--profit-bg);
  color: var(--profit);
}

.icon-loss {
  background: var(--loss-bg);
  color: var(--loss);
}

.icon-warning {
  background: var(--warning-bg);
  color: var(--warning);
}

.stat-label {
  font-size: 13px;
  color: var(--text-secondary);
  font-weight: 500;
}

.stat-value {
  font-size: 24px;
  font-weight: 700;
  font-family: var(--font-num);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  line-height: 1.2;
}

.stat-sub {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 8px;
  display: flex;
  align-items: center;
  gap: 4px;
}

@media (max-width: 768px) {
  .stat-card {
    padding: 12px;
  }

  .stat-icon {
    width: 28px;
    height: 28px;
  }

  .stat-value {
    font-size: 20px;
  }

  .stat-label {
    font-size: 12px;
  }
}
</style>
