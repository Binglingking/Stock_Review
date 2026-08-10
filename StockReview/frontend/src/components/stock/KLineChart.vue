<template>
  <div class="kline-chart">
    <div class="chart-header">
      <h3>{{ stockName }} ({{ stockCode }})</h3>
      <div class="chart-legend">
        <span class="legend-item"><span class="dot kline"></span>{{ hasOhlc ? 'K线' : '收盘价' }}</span>
        <span class="legend-item"><span class="dot benchmark"></span>沪深300</span>
        <span class="legend-item"><span class="dot entry"></span>入选点</span>
      </div>
    </div>
    <div ref="chartRef" class="chart-container"></div>
    <div v-if="!klineData.length" class="chart-empty">暂无行情数据，请先在设置页同步行情</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  stockCode: String,
  stockName: String,
  entryDate: String,
  entryPrice: Number,
  klineData: { type: Array, default: () => [] },
  benchmarkData: { type: Array, default: () => [] },
})

const chartRef = ref(null)
let chart = null
let resizeHandler = null

const hasOhlc = computed(() => props.klineData.some(d => d.open != null && d.high != null && d.low != null))

function renderChart() {
  if (!chartRef.value) return

  if (chart) {
    chart.dispose()
    chart = null
  }
  if (resizeHandler) {
    window.removeEventListener('resize', resizeHandler)
    resizeHandler = null
  }
  if (!props.klineData.length) return

  chart = echarts.init(chartRef.value)

  const dates = props.klineData.map(d => d.date)
  const entryIndex = dates.findIndex(d => d >= (props.entryDate || ''))
  const benchmarkMap = new Map(props.benchmarkData.map(b => [b.date, b.close]))

  // 沪深300 归一化到入选点（或首个交易日），与个股价格同轴对比
  const baseDate = props.entryDate && entryIndex >= 0 ? props.entryDate : (dates[0] || '')
  const basePrice = props.entryPrice || props.klineData[0]?.close || 1
  const benchBase = benchmarkMap.get(baseDate) || props.benchmarkData.find(b => b.date >= baseDate)?.close
  const benchmarkSeries = props.benchmarkData.length
    ? props.benchmarkData
        .filter(b => b.date >= baseDate)
        .map(b => ({
          date: b.date,
          // 若存在基准起点则等比缩放，否则用原值
          value: benchBase ? +(basePrice * b.close / benchBase).toFixed(2) : b.close,
        }))
    : []

  const option = {
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: 'rgba(255,255,255,0.96)',
      borderColor: '#E2E8F0',
      textStyle: { color: '#1E293B', fontSize: 12 },
    },
    grid: { left: 64, right: 24, top: 30, bottom: 30 },
    xAxis: {
      type: 'category',
      data: dates,
      axisLine: { lineStyle: { color: '#E2E8F0' } },
      axisLabel: { color: '#94A3B8', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      scale: true,
      axisLabel: { color: '#94A3B8', fontSize: 11 },
      splitLine: { lineStyle: { type: 'dashed', color: '#F1F5F9' } },
    },
    dataZoom: [
      { type: 'inside', start: 0, end: 100 },
      { type: 'slider', height: 18, bottom: 2, borderColor: '#E2E8F0' },
    ],
    series: [
      // 个股主曲线：有 OHLC 用蜡烛图，否则用收盘价折线
      ...(hasOhlc.value ? [{
        name: 'K线',
        type: 'candlestick',
        data: props.klineData.map(d => [d.open, d.close, d.low, d.high]),
        itemStyle: {
          color: '#EF4444',
          color0: '#10B981',
          borderColor: '#EF4444',
          borderColor0: '#10B981',
        },
      }] : [{
        name: stockName.value,
        type: 'line',
        data: props.klineData.map(d => d.close),
        smooth: true,
        symbol: 'circle',
        symbolSize: 4,
        lineStyle: { color: '#1E40AF', width: 1.8 },
        itemStyle: { color: '#1E40AF' },
        areaStyle: {
          color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [
            { offset: 0, color: 'rgba(30,64,175,0.12)' },
            { offset: 1, color: 'rgba(30,64,175,0.01)' },
          ] },
        },
      }]),
      // 沪深300 对比（归一化到个股起点）
      ...(benchmarkSeries.length ? [{
        name: '沪深300',
        type: 'line',
        data: benchmarkSeries.map(b => b.value),
        lineStyle: { color: '#6366F1', width: 1.5, type: 'dashed' },
        symbol: 'none',
        z: 10,
      }] : []),
      // 入选点标注
      ...(entryIndex >= 0 && props.entryPrice ? [{
        name: '入选点',
        type: 'scatter',
        data: [{ coord: [entryIndex, props.entryPrice] }],
        symbol: 'pin',
        symbolSize: 36,
        itemStyle: { color: '#F59E0B' },
        label: {
          show: true,
          formatter: '入选',
          position: 'top',
          color: '#fff',
          fontSize: 10,
        },
        z: 20,
      }] : []),
    ],
  }

  chart.setOption(option)
  resizeHandler = () => chart?.resize()
  window.addEventListener('resize', resizeHandler)
}

onMounted(() => {
  nextTick(renderChart)
})

watch(() => [props.klineData, props.benchmarkData], () => {
  nextTick(renderChart)
}, { deep: true })

onBeforeUnmount(() => {
  if (resizeHandler) window.removeEventListener('resize', resizeHandler)
  if (chart) chart.dispose()
  chart = null
})
</script>

<style scoped>
.kline-chart {
  background: var(--card-bg);
  border: 1px solid var(--card-border);
  border-radius: var(--radius);
  padding: 16px;
}

.chart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  flex-wrap: wrap;
  gap: 8px;
}

.chart-header h3 {
  font-size: 15px;
  font-weight: 600;
  color: var(--text);
}

.chart-legend {
  display: flex;
  gap: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 4px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.dot.kline { background: #EF4444; }
.dot.benchmark { background: #6366F1; }
.dot.entry { background: #F59E0B; }

.chart-container {
  height: 400px;
}

.chart-empty {
  text-align: center;
  color: var(--text-muted);
  padding: 24px;
  font-size: 13px;
}
</style>
