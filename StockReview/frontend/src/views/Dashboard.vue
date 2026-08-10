<template>
  <div class="dashboard">
    <div class="page-header">
      <div>
        <h2 class="page-title">数据看板</h2>
        <p class="page-subtitle">实时跟踪你的投资表现</p>
      </div>
    </div>

    <div class="stat-grid">
      <StatCard label="总资产" :value="stats.total_assets" type="money" :icon="Wallet" />
      <StatCard label="今日盈亏" :value="stats.today_pnl" type="pnl" :icon="TrendCharts" />
      <StatCard label="累计胜率" :value="stats.cumulative_win_rate" type="percent" :icon="Trophy" />
      <StatCard label="跟踪中" :value="stats.tracking_count" type="count" :icon="View" />
    </div>

    <div class="chart-row">
      <div class="chart-card card">
        <div class="card-header">
          <h3 class="card-title">策略×T+N胜率</h3>
          <el-tag size="small" type="info">按命中率</el-tag>
        </div>
        <div ref="strategyChart" class="chart-box"></div>
        <div v-if="!hasStrategyData" class="chart-empty">暂无数据，先在股票池添加记录</div>
      </div>
      <div class="chart-card card">
        <div class="card-header">
          <h3 class="card-title">月度收益趋势</h3>
          <el-tag size="small" type="info">近12月</el-tag>
        </div>
        <div ref="trendChart" class="chart-box"></div>
        <div v-if="!hasTrendData" class="chart-empty">暂无数据，添加交易后展示</div>
      </div>
    </div>

    <div class="chart-row">
      <div class="chart-card card">
        <div class="card-header">
          <h3 class="card-title">板块收益热力图</h3>
        </div>
        <div ref="heatmapChart" class="chart-box"></div>
        <div v-if="!hasHeatmapData" class="chart-empty">暂无数据，添加带标签的股票池记录</div>
      </div>
      <div class="chart-card card">
        <div class="card-header">
          <h3 class="card-title">四维信号分析</h3>
          <el-tag size="small" type="info">T+7命中率</el-tag>
        </div>
        <RadarChart :data="signalData" />
        <div v-if="!hasSignalData" class="chart-empty">暂无数据，给股票池记录打上信号标签</div>
      </div>
    </div>

    <div class="chart-row">
      <div class="chart-card card">
        <div class="card-header">
          <h3 class="card-title">收益排行</h3>
          <el-tag size="small" type="info">Top / Bottom</el-tag>
        </div>
        <div class="rank-container">
          <div class="rank-section">
            <div class="rank-header">
              <span class="rank-badge badge-profit">Top 5</span>
            </div>
            <div v-for="(item, i) in top5" :key="item.stock_code" class="rank-item">
              <span class="rank-index" :class="{ top: i < 3 }">{{ i + 1 }}</span>
              <div class="rank-info">
                <span class="rank-name">{{ item.stock_name }}</span>
                <span class="rank-code">{{ item.stock_code }}</span>
              </div>
              <span class="rank-value text-profit">+{{ item.return_rate?.toFixed(2) }}%</span>
            </div>
            <div v-if="!top5.length" class="rank-empty">暂无数据</div>
          </div>
          <div class="rank-divider"></div>
          <div class="rank-section">
            <div class="rank-header">
              <span class="rank-badge badge-loss">Bottom 5</span>
            </div>
            <div v-for="(item, i) in bottom5" :key="item.stock_code" class="rank-item">
              <span class="rank-index bottom">{{ i + 1 }}</span>
              <div class="rank-info">
                <span class="rank-name">{{ item.stock_name }}</span>
                <span class="rank-code">{{ item.stock_code }}</span>
              </div>
              <span class="rank-value text-loss">{{ item.return_rate?.toFixed(2) }}%</span>
            </div>
            <div v-if="!bottom5.length" class="rank-empty">暂无数据</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { TrendCharts, Wallet, Trophy, View } from '@element-plus/icons-vue'
import StatCard from '../components/common/StatCard.vue'
import RadarChart from '../components/dashboard/RadarChart.vue'
import { getDashboardStats, getStrategyWinRate, getSectorHeatmap, getMonthlyTrend, getTopBottom, getSignalAnalysis } from '../api/dashboard'

const stats = ref({ total_assets: 0, today_pnl: 0, cumulative_win_rate: 0, tracking_count: 0 })
const topBottom = ref({ top: [], bottom: [] })
const signalData = ref({ trend: 0, capital: 0, sector: 0, theme: 0 })
const strategyChart = ref(null)
const trendChart = ref(null)
const heatmapChart = ref(null)

const chartInstances = []
const resizeHandlers = []

const top5 = computed(() => (topBottom.value.top || []).slice(0, 5))
const bottom5 = computed(() => (topBottom.value.bottom || []).slice(0, 5))
const hasStrategyData = ref(false)
const hasTrendData = ref(false)
const hasHeatmapData = ref(false)
const hasSignalData = ref(false)

function disposeAllCharts() {
  resizeHandlers.forEach(fn => window.removeEventListener('resize', fn))
  resizeHandlers.length = 0
  chartInstances.forEach(c => c && c.dispose())
  chartInstances.length = 0
}

function initChart(el) {
  const chart = echarts.init(el)
  chartInstances.push(chart)
  const handler = () => chart.resize()
  resizeHandlers.push(handler)
  window.addEventListener('resize', handler)
  return chart
}

onMounted(async () => {
  try {
    const [s, sw, sh, mt, tb, sa] = await Promise.all([
      getDashboardStats(),
      getStrategyWinRate(),
      getSectorHeatmap(),
      getMonthlyTrend(),
      getTopBottom(),
      getSignalAnalysis(),
    ])
    stats.value = s
    topBottom.value = tb
    signalData.value = sa

    await nextTick()
    hasStrategyData.value = sw.length > 0
    hasTrendData.value = mt.length > 0
    hasHeatmapData.value = sh.length > 0
    hasSignalData.value = Object.values(sa).some(v => v > 0)

    renderStrategyChart(sw)
    renderTrendChart(mt)
    renderHeatmapChart(sh)
  } catch {
    // 拦截器已提示
  }
})

onBeforeUnmount(disposeAllCharts)

function renderStrategyChart(data) {
  if (!strategyChart.value || !data.length) return
  const chart = initChart(strategyChart.value)
  const poolNames = { leader: '龙头池', funnel: '漏斗池', watch: '自选池' }
  const colors = ['#F59E0B', '#8B5CF6', '#06B6D4', '#6366F1']

  chart.setOption({
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: '#E2E8F0',
      borderWidth: 1,
      textStyle: { color: '#1E293B' },
    },
    legend: {
      data: ['T+1', 'T+3', 'T+7', 'T+30'],
      bottom: 0,
      itemGap: 16,
      textStyle: { fontSize: 12 },
    },
    grid: { left: 40, right: 20, bottom: 40, top: 20 },
    xAxis: {
      type: 'category',
      data: data.map(d => poolNames[d.pool_type] || d.pool_type),
      axisLine: { lineStyle: { color: '#E2E8F0' } },
      axisLabel: { color: '#64748B' },
    },
    yAxis: {
      type: 'value',
      max: 100,
      axisLabel: { formatter: '{value}%', color: '#94A3B8' },
      splitLine: { lineStyle: { type: 'dashed', color: '#F1F5F9' } },
    },
    series: [
      { name: 'T+1', type: 'bar', data: data.map(d => d.t1_rate), itemStyle: { color: colors[0], borderRadius: [4, 4, 0, 0] }, barWidth: '15%' },
      { name: 'T+3', type: 'bar', data: data.map(d => d.t3_rate), itemStyle: { color: colors[1], borderRadius: [4, 4, 0, 0] }, barWidth: '15%' },
      { name: 'T+7', type: 'bar', data: data.map(d => d.t7_rate), itemStyle: { color: colors[2], borderRadius: [4, 4, 0, 0] }, barWidth: '15%' },
      { name: 'T+30', type: 'bar', data: data.map(d => d.t30_rate), itemStyle: { color: colors[3], borderRadius: [4, 4, 0, 0] }, barWidth: '15%' },
    ],
  })
}

function renderTrendChart(data) {
  if (!trendChart.value || !data.length) return
  const chart = initChart(trendChart.value)

  chart.setOption({
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: '#E2E8F0',
      borderWidth: 1,
      formatter: (params) => {
        const p = params[0]
        const sign = p.value > 0 ? '+' : ''
        return `${p.name}<br/><strong>${sign}¥${p.value.toLocaleString()}</strong>`
      },
    },
    grid: { left: 60, right: 20, bottom: 30, top: 20 },
    xAxis: {
      type: 'category',
      data: data.map(d => d.month),
      axisLine: { lineStyle: { color: '#E2E8F0' } },
      axisLabel: { color: '#94A3B8', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      axisLabel: { formatter: '¥{value}', color: '#94A3B8' },
      splitLine: { lineStyle: { type: 'dashed', color: '#F1F5F9' } },
    },
    series: [{
      type: 'line',
      data: data.map(d => d.pnl),
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { color: '#1E40AF', width: 2 },
      itemStyle: { color: '#1E40AF', borderColor: '#fff', borderWidth: 2 },
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: 'rgba(30, 64, 175, 0.15)' },
            { offset: 1, color: 'rgba(30, 64, 175, 0.02)' },
          ],
        },
      },
    }],
  })
}

function renderHeatmapChart(data) {
  if (!heatmapChart.value || !data.length) return
  const chart = initChart(heatmapChart.value)

  chart.setOption({
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: '#E2E8F0',
      borderWidth: 1,
      textStyle: { color: '#1E293B' },
      formatter: (params) => {
        const p = params[0]
        return `${p.name}<br/><strong>${p.value > 0 ? '+' : ''}${p.value}%</strong>（${p.data?.count ?? ''}只）`
      },
    },
    grid: { left: 80, right: 30, bottom: 30, top: 20 },
    xAxis: {
      type: 'value',
      axisLabel: { formatter: '{value}%', color: '#94A3B8' },
      splitLine: { lineStyle: { type: 'dashed', color: '#F1F5F9' } },
    },
    yAxis: {
      type: 'category',
      data: data.map(d => d.sector),
      axisLine: { lineStyle: { color: '#E2E8F0' } },
      axisLabel: { color: '#64748B' },
    },
    series: [{
      type: 'bar',
      data: data.map(d => ({
        value: d.avg_return,
        count: d.count,
        itemStyle: {
          color: d.avg_return >= 0
            ? { type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: '#10B981' }, { offset: 1, color: '#34D399' }] }
            : { type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: '#EF4444' }, { offset: 1, color: '#F87171' }] },
          borderRadius: d.avg_return >= 0 ? [0, 4, 4, 0] : [4, 0, 0, 4],
        },
      })),
      barWidth: '60%',
    }],
  })
}
</script>

<style scoped>
.dashboard {
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.page-header {
  margin-bottom: 20px;
}

.page-title {
  font-size: 22px;
  font-weight: 700;
  color: var(--text);
  margin-bottom: 4px;
}

.page-subtitle {
  font-size: 14px;
  color: var(--text-secondary);
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 20px;
}

.chart-row {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}

.chart-card {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.card-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text);
}

.chart-box {
  height: 280px;
}

.chart-empty {
  text-align: center;
  color: var(--text-muted);
  padding: 12px;
  font-size: 12px;
}

.rank-container {
  display: flex;
  flex-direction: column;
}

.rank-section {
  flex: 1;
}

.rank-header {
  margin-bottom: 10px;
}

.rank-badge {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
}

.rank-divider {
  height: 1px;
  background: var(--card-border);
  margin: 12px 0;
}

.rank-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius);
  margin-bottom: 4px;
  transition: var(--transition);
}

.rank-item:hover {
  background: var(--bg-light);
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
  background: var(--bg);
  border-radius: 4px;
}

.rank-index.top {
  background: var(--primary-lighter);
  color: var(--primary);
}

.rank-index.bottom {
  background: var(--loss-bg);
  color: var(--loss);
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

.rank-empty {
  text-align: center;
  color: var(--text-muted);
  padding: 16px;
  font-size: 13px;
}

@media (max-width: 768px) {
  .stat-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
  }

  .chart-row {
    grid-template-columns: 1fr;
  }

  .page-title {
    font-size: 18px;
  }
}
</style>
