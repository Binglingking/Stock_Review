<template>
  <div class="rank-list">
    <h3 class="chart-title">{{ title }}</h3>
    <div class="rank-items">
      <div
        v-for="(item, index) in items"
        :key="item.stock_code"
        class="rank-item"
        :class="type"
      >
        <span class="rank-index" :class="{ top: index < 3 }">{{ index + 1 }}</span>
        <div class="rank-info">
          <span class="rank-name">{{ item.stock_name }}</span>
          <span class="rank-code">{{ item.stock_code }}</span>
        </div>
        <span class="rank-value" :class="type">
          {{ type === 'top' ? '+' : '' }}{{ item.return_rate?.toFixed(2) }}%
        </span>
        <div class="rank-bar">
          <div
            class="rank-bar-fill"
            :style="{ width: getBarWidth(item.return_rate) + '%' }"
          ></div>
        </div>
      </div>
      <div v-if="!items.length" class="empty">暂无数据</div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  title: { type: String, default: '排行' },
  items: { type: Array, default: () => [] },
  type: { type: String, default: 'top' },
})

const maxReturn = computed(() => {
  if (!props.items.length) return 1
  return Math.max(...props.items.map(i => Math.abs(i.return_rate || 0)))
})

function getBarWidth(value) {
  if (!value || !maxReturn.value) return 0
  return Math.min(100, (Math.abs(value) / maxReturn.value) * 100)
}
</script>

<style scoped>
.rank-list {
  background: var(--card-bg);
  border: 1px solid var(--card-border);
  border-radius: var(--radius);
  padding: 16px;
}

.chart-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 12px;
  color: var(--text);
}

.rank-items {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rank-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius);
  background: var(--bg);
  position: relative;
}

.rank-index {
  width: 20px;
  height: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
  color: var(--text-muted);
  border-radius: 4px;
  background: var(--card-bg);
  border: 1px solid var(--card-border);
}

.rank-index.top {
  background: var(--primary);
  color: #fff;
  border-color: var(--primary);
}

.rank-info {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.rank-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rank-code {
  font-size: 11px;
  color: var(--text-muted);
}

.rank-value {
  font-size: 13px;
  font-weight: 700;
  font-family: var(--font-num);
  white-space: nowrap;
}

.rank-value.top {
  color: var(--profit);
}

.rank-value.bottom {
  color: var(--loss);
}

.rank-bar {
  width: 60px;
  height: 4px;
  background: var(--card-border);
  border-radius: 2px;
  overflow: hidden;
}

.rank-bar-fill {
  height: 100%;
  border-radius: 2px;
  transition: width 0.3s;
}

.top .rank-bar-fill {
  background: var(--profit);
}

.bottom .rank-bar-fill {
  background: var(--loss);
}

.empty {
  text-align: center;
  color: var(--text-muted);
  padding: 20px;
  font-size: 13px;
}
</style>
