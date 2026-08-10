<template>
  <div class="winrate-ring">
    <h3 class="chart-title">策略胜率</h3>
    <div ref="chartRef" class="chart-container"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Array,
    default: () => [],
  },
})

const chartRef = ref(null)
let chart = null
let resizeHandler = null

function renderChart() {
  if (!chartRef.value || !props.data.length) return
  if (chart) chart.dispose()
  if (resizeHandler) {
    window.removeEventListener('resize', resizeHandler)
    resizeHandler = null
  }

  chart = echarts.init(chartRef.value)

  const colors = ['#F59E0B', '#8B5CF6', '#06B6D4']
  const poolNames = { leader: '龙头池', funnel: '漏斗池', watch: '自选池' }

  const series = props.data.map((item, i) => ({
    name: poolNames[item.pool_type] || item.pool_type,
    type: 'gauge',
    center: [`${(i + 1) * 33 - 16}%`, '55%'],
    radius: '70%',
    startAngle: 90,
    endAngle: -270,
    pointer: { show: false },
    progress: {
      show: true,
      overlap: false,
      roundCap: true,
      clip: false,
      itemStyle: { color: colors[i % 3] },
    },
    axisLine: {
      lineStyle: { width: 12, color: [[1, '#E2E8F0']] },
    },
    splitLine: { show: false },
    axisTick: { show: false },
    axisLabel: { show: false },
    title: {
      fontSize: 12,
      color: '#64748B',
      offsetCenter: [0, '70%'],
    },
    detail: {
      fontSize: 20,
      fontWeight: 700,
      color: colors[i % 3],
      formatter: '{value}%',
      offsetCenter: [0, '0%'],
    },
    data: [{
      value: item.t7_rate || 0,
      name: poolNames[item.pool_type] || item.pool_type,
    }],
  }))

  chart.setOption({ series })
  resizeHandler = () => chart?.resize()
  window.addEventListener('resize', resizeHandler)
}

onMounted(() => {
  nextTick(renderChart)
})

watch(() => props.data, () => {
  nextTick(renderChart)
}, { deep: true })

onBeforeUnmount(() => {
  if (resizeHandler) window.removeEventListener('resize', resizeHandler)
  if (chart) chart.dispose()
  chart = null
})
</script>

<style scoped>
.winrate-ring {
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

.chart-container {
  height: 200px;
}
</style>
