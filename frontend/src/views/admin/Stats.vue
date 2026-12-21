<template>
  <div>
    <div class="page-header">
      <h1 class="page-title">数据统计</h1>
      <el-button :icon="Refresh" @click="load">刷新</el-button>
    </div>

    <div v-loading="loading">
      <div class="stat-grid">
        <div class="card stat-card">
          <div class="stat-num">{{ stats.total_cases }}</div>
          <div class="stat-label">案例总数（全部状态）</div>
        </div>
        <div class="card stat-card">
          <div class="stat-num green">{{ stats.published_cases }}</div>
          <div class="stat-label">已发布</div>
        </div>
        <div class="card stat-card">
          <div class="stat-num gray">{{ stats.offline_cases }}</div>
          <div class="stat-label">已下线</div>
        </div>
        <div class="card stat-card">
          <div class="stat-num gold">{{ stats.pending_reviews }}</div>
          <div class="stat-label">待审核</div>
        </div>
        <div class="card stat-card">
          <div class="stat-num">{{ stats.total_users }}</div>
          <div class="stat-label">用户数</div>
        </div>
      </div>

      <div class="chart-grid">
        <div class="card chart-card">
          <h3 class="chart-title">案例来源分布</h3>
          <div ref="sourceChartRef" class="chart"></div>
        </div>
        <div class="card chart-card">
          <h3 class="chart-title">案例分类分布</h3>
          <div ref="categoryChartRef" class="chart"></div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import * as echarts from 'echarts'
import { Refresh } from '@element-plus/icons-vue'
import { adminStatisticsApi } from '@/api'
import { SOURCE_TYPE_LABELS } from '@/api/constants'

const loading = ref(false)
const stats = reactive({
  total_cases: 0,
  published_cases: 0,
  offline_cases: 0,
  pending_reviews: 0,
  total_users: 0,
  source_distribution: [],
  category_distribution: [],
})

const sourceChartRef = ref(null)
const categoryChartRef = ref(null)
let sourceChart = null
let categoryChart = null

const COLORS = ['#a61b29', '#c9a227', '#4f7a45', '#8a7a68', '#b8862f', '#c4453a']

function renderCharts() {
  if (sourceChartRef.value) {
    sourceChart = sourceChart || echarts.init(sourceChartRef.value)
    const data = (stats.source_distribution || []).map((item) => ({
      name: SOURCE_TYPE_LABELS[item.type] || item.type,
      value: item.count,
    }))
    sourceChart.setOption({
      color: COLORS,
      tooltip: { trigger: 'item', formatter: '{b}：{c} 条（{d}%）' },
      legend: { bottom: 0 },
      series: [
        {
          type: 'pie',
          radius: ['42%', '68%'],
          center: ['50%', '45%'],
          label: { formatter: '{b}\n{c} 条' },
          data,
        },
      ],
    })
  }
  if (categoryChartRef.value) {
    categoryChart = categoryChart || echarts.init(categoryChartRef.value)
    const data = stats.category_distribution || []
    categoryChart.setOption({
      color: ['#a61b29'],
      tooltip: { trigger: 'axis' },
      grid: { left: 40, right: 20, top: 20, bottom: 50 },
      xAxis: {
        type: 'category',
        data: data.map((item) => item.category),
        axisLabel: { interval: 0, rotate: 20 },
      },
      yAxis: { type: 'value', minInterval: 1 },
      series: [
        {
          type: 'bar',
          barWidth: '46%',
          itemStyle: { borderRadius: [6, 6, 0, 0] },
          label: { show: true, position: 'top' },
          data: data.map((item) => item.count),
        },
      ],
    })
  }
}

function resizeCharts() {
  sourceChart?.resize()
  categoryChart?.resize()
}

async function load() {
  loading.value = true
  try {
    const data = await adminStatisticsApi()
    Object.assign(stats, data)
    await nextTick()
    renderCharts()
  } catch {
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  load()
  window.addEventListener('resize', resizeCharts)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  sourceChart?.dispose()
  categoryChart?.dispose()
})
</script>

<style scoped>
.stat-grid {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 14px;
}
.stat-card {
  text-align: center;
  padding: 20px 10px;
}
.stat-num {
  font-size: 30px;
  font-weight: 700;
  color: var(--primary);
  line-height: 1;
}
.stat-num.green {
  color: var(--success);
}
.stat-num.gray {
  color: var(--info);
}
.stat-num.gold {
  color: var(--warning);
}
.stat-label {
  margin-top: 10px;
  font-size: 13px;
  color: var(--text-secondary);
}
.chart-grid {
  display: grid;
  grid-template-columns: 420px minmax(0, 1fr);
  gap: 16px;
  margin-top: 16px;
}
.chart-card {
  padding: 18px;
}
.chart-title {
  margin: 0 0 10px;
  font-size: 16px;
  font-family: var(--font-serif);
}
.chart {
  height: 320px;
  width: 100%;
}
@media (max-width: 1000px) {
  .stat-grid {
    grid-template-columns: repeat(3, 1fr);
  }
  .chart-grid {
    grid-template-columns: 1fr;
  }
}
</style>
