<template>
  <div class="radar-chart">
    <div ref="chartRef" class="chart-container"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({ trend: 0, capital: 0, sector: 0, theme: 0 }),
  },
})

const chartRef = ref(null)
let chart = null
let resizeHandler = null

function renderChart() {
  if (!chartRef.value) return
  if (chart) chart.dispose()
  if (resizeHandler) {
    window.removeEventListener('resize', resizeHandler)
    resizeHandler = null
  }

  chart = echarts.init(chartRef.value)

  const option = {
    radar: {
      indicator: [
        { name: '趋势', max: 100 },
        { name: '资金', max: 100 },
        { name: '板块', max: 100 },
        { name: '题材', max: 100 },
      ],
      shape: 'polygon',
      splitNumber: 4,
      axisName: {
        color: '#64748B',
        fontSize: 13,
        fontWeight: 500,
      },
      splitLine: { lineStyle: { color: '#E2E8F0' } },
      splitArea: { show: false },
      axisLine: { lineStyle: { color: '#CBD5E1' } },
    },
    series: [{
      type: 'radar',
      data: [{
        value: [props.data.trend, props.data.capital, props.data.sector, props.data.theme],
        areaStyle: { color: 'rgba(30, 64, 175, 0.15)' },
        lineStyle: { color: '#1E40AF', width: 2 },
        itemStyle: { color: '#1E40AF', borderColor: '#1E40AF' },
        symbol: 'circle',
        symbolSize: 6,
        label: {
          show: true,
          formatter: (p) => `${p.value}%`,
          color: '#64748B',
          fontSize: 11,
        },
      }],
    }],
  }

  chart.setOption(option)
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
.chart-container {
  height: 280px;
}
</style>
