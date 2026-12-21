<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">案例库</h1>
      <div class="result-count">共 {{ total }} 条已发布案例</div>
    </div>

    <div class="card filter-card">
      <div class="filter-row">
        <el-input v-model="filters.keyword" placeholder="搜索标题、关键词、专业知识点" clearable class="kw-input" @keyup.enter="applyFilters" @clear="applyFilters">
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <el-select v-model="filters.category" placeholder="内容分类" clearable class="filter-item" @change="applyFilters">
          <el-option v-for="cat in CATEGORIES" :key="cat" :label="cat" :value="cat" />
        </el-select>
        <el-select v-model="filters.profession" placeholder="适用专业" clearable filterable class="filter-item" @change="applyFilters">
          <el-option v-for="p in professions" :key="p.id" :label="p.name" :value="p.name" />
        </el-select>
        <el-cascader
          v-model="filters.tag"
          :options="tagOptions"
          :props="{ value: 'id', label: 'name', children: 'children', checkStrictly: true, emitPath: false }"
          placeholder="思政标签"
          clearable
          filterable
          class="filter-item tag-cascader"
          @change="applyFilters"
        />
        <el-select v-model="filters.sort" placeholder="排序" class="filter-item sort-item" @change="applyFilters">
          <el-option v-for="opt in SORT_OPTIONS" :key="opt.value" :label="opt.label" :value="opt.value" />
        </el-select>
        <el-button type="primary" :icon="Search" @click="applyFilters">检索</el-button>
        <el-button :icon="RefreshLeft" @click="resetFilters">重置</el-button>
      </div>
    </div>

    <div v-if="loading && records.length === 0" class="grid">
      <div v-for="n in 6" :key="n" class="card skeleton-card">
        <el-skeleton animated :rows="4" />
      </div>
    </div>

    <div v-else-if="loadError" class="card empty-block">
      <p class="error-text">案例加载失败，请检查网络后重试</p>
      <el-button type="primary" @click="fetchList">重试</el-button>
    </div>

    <template v-else-if="records.length > 0">
      <div class="grid" v-loading="loading">
        <CaseCard v-for="item in records" :key="item.id" :item="item" @click="router.push(`/cases/${item.id}`)" />
      </div>
      <div class="pagination">
        <el-pagination
          background
          layout="prev, pager, next, total"
          :total="total"
          :page-size="size"
          :current-page="page"
          @current-change="onPageChange"
        />
      </div>
    </template>

    <div v-else class="card empty-block">
      <el-empty description="暂无符合条件的案例">
        <div class="empty-actions">
          <el-button @click="resetFilters">清除筛选</el-button>
          <el-button v-if="userStore.canAI" type="primary" @click="goGenerate">去 AI 辅助生成</el-button>
        </div>
      </el-empty>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search, RefreshLeft } from '@element-plus/icons-vue'
import { searchCasesApi, listTagsApi, listProfessionsApi } from '@/api'
import { CATEGORIES, SORT_OPTIONS } from '@/api/constants'
import { useUserStore } from '@/stores/user'
import CaseCard from '@/components/CaseCard.vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const filters = reactive({ keyword: '', category: '', profession: '', tag: null, sort: 'publish_date,desc' })
const page = ref(1)
const size = 10
const records = ref([])
const total = ref(0)
const loading = ref(false)
const loadError = ref(false)
const tags = ref([])
const tagOptions = ref([])
const professions = ref([])

function loadFromQuery() {
  const q = route.query
  filters.keyword = typeof q.keyword === 'string' ? q.keyword : ''
  filters.category = typeof q.category === 'string' ? q.category : ''
  filters.profession = typeof q.profession === 'string' ? q.profession : ''
  filters.tag = typeof q.tag_ids === 'string' && q.tag_ids ? q.tag_ids : null
  filters.sort = typeof q.sort === 'string' && q.sort ? q.sort : 'publish_date,desc'
  page.value = q.page ? Math.max(1, parseInt(q.page, 10) || 1) : 1
}

function buildQuery() {
  const query = {}
  if (filters.keyword?.trim()) query.keyword = filters.keyword.trim()
  if (filters.category) query.category = filters.category
  if (filters.profession) query.profession = filters.profession
  if (filters.tag) query.tag_ids = filters.tag
  if (filters.sort && filters.sort !== 'publish_date,desc') query.sort = filters.sort
  if (page.value > 1) query.page = String(page.value)
  return query
}

function applyFilters() {
  page.value = 1
  router.push({ path: '/cases', query: buildQuery() })
}

function onPageChange(next) {
  page.value = next
  router.push({ path: '/cases', query: buildQuery() })
}

function resetFilters() {
  filters.keyword = ''
  filters.category = ''
  filters.profession = ''
  filters.tag = null
  filters.sort = 'publish_date,desc'
  page.value = 1
  router.push({ path: '/cases', query: {} })
}

function goGenerate() {
  router.push({ path: '/ai-generate', query: filters.keyword ? { keyword: filters.keyword } : {} })
}

async function fetchList() {
  loading.value = true
  loadError.value = false
  try {
    const data = await searchCasesApi({
      keyword: filters.keyword || undefined,
      category: filters.category || undefined,
      profession: filters.profession || undefined,
      tag_ids: filters.tag || undefined,
      sort: filters.sort,
      page: page.value,
      size,
    })
    records.value = data.records
    total.value = data.total
  } catch {
    loadError.value = true
  } finally {
    loading.value = false
  }
}

async function loadDicts() {
  try {
    const [tagData, profData] = await Promise.all([listTagsApi(), listProfessionsApi()])
    tags.value = tagData.items
    tagOptions.value = tagData.items
    professions.value = profData.items
  } catch {
  }
}

watch(
  () => route.query,
  () => {
    loadFromQuery()
    fetchList()
  },
)

onMounted(() => {
  loadFromQuery()
  loadDicts()
  fetchList()
})
</script>

<style scoped>
.result-count {
  font-size: 14px;
  color: var(--text-secondary);
}
.filter-card {
  padding: 16px 20px;
  margin-bottom: 20px;
}
.filter-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}
.kw-input {
  width: 260px;
}
.filter-item {
  width: 150px;
}
.tag-cascader {
  width: 190px;
}
.sort-item {
  width: 140px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  min-height: 120px;
}
.skeleton-card {
  padding: 18px;
}
.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 22px;
}
.empty-block {
  padding: 36px;
  text-align: center;
}
@media (max-width: 760px) {
  .filter-card {
    padding: 14px;
  }
  .filter-row {
    gap: 8px;
  }
  .kw-input {
    width: 100%;
  }
  .filter-item,
  .tag-cascader,
  .sort-item {
    flex: 1 1 calc(50% - 8px);
    width: auto;
    min-width: 0;
  }
  .grid {
    gap: 12px;
  }
  .pagination {
    justify-content: center;
  }
}
.error-text {
  margin: 0 0 12px;
  color: var(--danger);
  font-size: 14px;
}
.empty-actions {
  display: flex;
  gap: 10px;
  justify-content: center;
}
@media (max-width: 1024px) {
  .grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
@media (max-width: 700px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
