<template>
  <div class="home">
    <section class="hero">
      <div class="hero-content">
        <div class="hero-badge">
          <el-icon><Reading /></el-icon>
          <span>课程思政案例库信息化平台</span>
        </div>
        <h1>汇聚优质课程思政案例<br />让专业教学与价值引领同向同行</h1>
        <p>支持案例检索、AI 辅助生成、智能问答与审核发布，为教师备课与学生学习提供一站式支持。</p>
        <div class="hero-search">
          <el-input
            v-model="keyword"
            size="large"
            placeholder="搜索案例标题、关键词或专业知识点"
            clearable
            @keyup.enter="goSearch"
          >
            <template #append>
              <el-button :icon="Search" @click="goSearch">检索</el-button>
            </template>
          </el-input>
        </div>
        <div class="hero-actions">
          <el-button type="primary" size="large" :icon="Document" @click="router.push('/cases')">浏览案例库</el-button>
          <el-button v-if="userStore.canAI" size="large" class="hero-btn" :icon="MagicStick" @click="router.push('/ai-generate')">
            AI 辅助生成案例
          </el-button>
        </div>
      </div>
    </section>

    <div class="page">
      <div v-if="loading" class="stat-grid">
        <el-skeleton v-for="n in 4" :key="n" animated :rows="1" class="stat-card" />
      </div>
      <div v-else-if="error" class="card empty-block">
        <p>首页数据加载失败，请稍后重试</p>
        <el-button type="primary" @click="load">重试</el-button>
      </div>
      <div v-else class="stat-grid">
        <div class="card stat-card">
          <div class="stat-num">{{ stats.total_cases }}</div>
          <div class="stat-label">已发布案例</div>
        </div>
        <div class="card stat-card">
          <div class="stat-num">{{ stats.total_professions }}</div>
          <div class="stat-label">覆盖专业</div>
        </div>
        <div class="card stat-card">
          <div class="stat-num">{{ stats.total_tags }}</div>
          <div class="stat-label">思政标签（一级）</div>
        </div>
        <div class="card stat-card">
          <div class="stat-num">{{ stats.total_ai_generated }}</div>
          <div class="stat-label">AI 辅助生成案例</div>
        </div>
      </div>

      <section class="section">
        <h2 class="section-title">按内容分类浏览</h2>
        <div class="category-grid">
          <div v-for="cat in CATEGORIES" :key="cat" class="card card-hover category-item" @click="router.push({ path: '/cases', query: { category: cat } })">
            <div class="category-name">{{ cat }}</div>
            <div class="category-desc">{{ CATEGORY_DESC[cat] }}</div>
          </div>
        </div>
      </section>

      <section class="section">
        <div class="section-head">
          <h2 class="section-title">热门案例</h2>
          <span class="more" @click="router.push('/cases?sort=hot,desc')">查看更多 ›</span>
        </div>
        <div v-if="loading" class="hot-grid">
          <el-skeleton v-for="n in 3" :key="n" animated :rows="3" class="card" />
        </div>
        <div v-else-if="!stats.hot_cases || stats.hot_cases.length === 0" class="card empty-block">
          <p>暂无热门案例，敬请期待</p>
        </div>
        <div v-else class="hot-grid">
          <div v-for="item in stats.hot_cases" :key="item.id" class="card card-hover hot-item" @click="router.push(`/cases/${item.id}`)">
            <div class="hot-top">
              <el-tag size="small" effect="plain">{{ item.category }}</el-tag>
              <span class="heat"><el-icon><TrendCharts /></el-icon> 热度 {{ item.heat }}</span>
            </div>
            <div class="hot-title">{{ item.title }}</div>
            <div class="hot-date">发布日期：{{ item.publish_date || '待核实' }}</div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Search, Reading, Document, MagicStick, TrendCharts } from '@element-plus/icons-vue'
import { homeDataApi } from '@/api'
import { useUserStore } from '@/stores/user'
import { CATEGORIES, CATEGORY_DESC } from '@/api/constants'

const router = useRouter()
const userStore = useUserStore()
const keyword = ref('')
const loading = ref(true)
const error = ref(false)
const stats = reactive({
  total_cases: 0,
  total_professions: 0,
  total_tags: 0,
  total_ai_generated: 0,
  hot_cases: [],
})

async function load() {
  loading.value = true
  error.value = false
  try {
    const data = await homeDataApi()
    Object.assign(stats, data)
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
}

function goSearch() {
  router.push({ path: '/cases', query: keyword.value.trim() ? { keyword: keyword.value.trim() } : {} })
}

onMounted(load)
</script>

<style scoped>
.hero {
  background:
    radial-gradient(circle at 80% 14%, rgba(201, 162, 39, 0.18), transparent 40%),
    linear-gradient(120deg, #6b0f1a 0%, #8a1c24 55%, #a32631 100%);
  color: #fff;
  padding: 56px 24px 64px;
}
.hero-content h1 {
  letter-spacing: 0.5px;
}
.hero-content {
  max-width: 1160px;
  margin: 0 auto;
}
.hero-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  padding: 6px 14px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(201, 162, 39, 0.55);
  margin-bottom: 20px;
}
.hero-content h1 {
  font-size: 34px;
  line-height: 1.4;
  margin: 0 0 16px;
  font-family: var(--font-serif);
}
.hero-content p {
  font-size: 15px;
  color: rgba(255, 255, 255, 0.92);
  max-width: 620px;
  margin: 0;
  line-height: 1.7;
}
.hero-search {
  margin-top: 26px;
  max-width: 620px;
}
.hero-search :deep(.el-input__wrapper) {
  background: rgba(255, 253, 248, 0.96);
}
.hero-search :deep(.el-input-group__append) {
  background: #fffdf8;
}
.hero-actions {
  margin-top: 22px;
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}
.hero-actions :deep(.el-button--primary) {
  background: #fffdf8;
  border-color: #fffdf8;
  color: #a61b29;
  font-weight: 600;
}
.hero-actions :deep(.el-button--primary:hover) {
  background: #f3eadb;
  border-color: #f3eadb;
  color: #8a1622;
}
.hero-btn {
  background: transparent;
  color: #fff;
  border-color: rgba(255, 255, 255, 0.7);
}
.hero-btn:hover {
  background: rgba(255, 255, 255, 0.15);
  color: #fff;
  border-color: #fff;
}
.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-top: -32px;
  position: relative;
}
.stat-card {
  text-align: center;
  padding: 22px 12px;
}
.stat-num {
  font-size: 30px;
  font-weight: 700;
  color: var(--primary);
  line-height: 1;
}
.stat-label {
  margin-top: 10px;
  font-size: 13px;
  color: var(--text-secondary);
}
.section {
  margin-top: 32px;
}
.section-title {
  font-size: 20px;
  font-weight: 700;
  margin: 0 0 18px;
  position: relative;
  padding-left: 12px;
}
.section-title::before {
  content: '';
  position: absolute;
  left: 0;
  top: 2px;
  bottom: 2px;
  width: 4px;
  background: linear-gradient(180deg, #a61b29, #c9a227);
  border-radius: 2px;
}
.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.more {
  font-size: 13px;
  color: var(--text-secondary);
  cursor: pointer;
}
.more:hover {
  color: var(--primary);
}
.category-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}
.category-item {
  cursor: pointer;
  padding: 18px 20px;
  transition: background-color var(--transition), border-color var(--transition), transform var(--transition), box-shadow var(--transition);
}
.category-item:active {
  transform: translateY(0);
}
.category-item:hover .category-name {
  color: var(--primary);
}
.category-name {
  font-size: 16px;
  font-weight: 600;
  font-family: var(--font-serif);
  color: var(--text-main);
  transition: color var(--transition);
}
.category-desc {
  margin-top: 8px;
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.6;
}
.hot-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}
.hot-item {
  cursor: pointer;
  padding: 18px;
}
.hot-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.heat {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--warning);
}
.hot-title {
  margin-top: 12px;
  font-size: 16px;
  font-weight: 600;
  line-height: 1.55;
  color: var(--text-main);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 50px;
  transition: color var(--transition);
}
.hot-item:hover .hot-title {
  color: var(--primary);
}
.hot-date {
  margin-top: 10px;
  font-size: 12px;
  color: var(--text-secondary);
}
.empty-block {
  text-align: center;
  padding: 32px;
  color: var(--text-secondary);
}
@media (max-width: 900px) {
  .stat-grid,
  .category-grid,
  .hot-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
@media (max-width: 640px) {
  .hero {
    padding: 36px 16px 48px;
  }
  .hero-content h1 {
    font-size: 26px;
  }
  .hero-content p {
    font-size: 14px;
  }
  .hero-actions {
    margin-bottom: 28px;
  }
  .hero-search {
    margin-top: 20px;
  }
  .stat-grid {
    gap: 10px;
    margin-top: -24px;
  }
  .stat-card {
    padding: 16px 8px;
  }
  .stat-num {
    font-size: 24px;
  }
  .category-grid,
  .hot-grid {
    gap: 12px;
  }
  .category-item,
  .hot-item {
    padding: 14px;
  }
  .section {
    margin-top: 26px;
  }
}
</style>
