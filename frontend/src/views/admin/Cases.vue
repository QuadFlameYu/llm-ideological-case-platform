<template>
  <div>
    <div class="page-header">
      <h1 class="page-title">案例管理</h1>
      <div class="head-actions">
        <el-button :icon="Download" :loading="exporting" @click="exportCsv">导出 CSV</el-button>
      </div>
    </div>

    <div class="card">
      <div class="filter-row">
        <el-input v-model="filters.keyword" placeholder="按标题搜索" clearable class="kw" @keyup.enter="reload" @clear="reload" />
        <el-select v-model="filters.review_status" placeholder="全部状态" clearable class="sel" @change="reload">
          <el-option v-for="opt in STATUS_OPTIONS" :key="opt.value" :label="opt.label" :value="opt.value" />
        </el-select>
        <el-select v-model="filters.category" placeholder="全部分类" clearable class="sel" @change="reload">
          <el-option v-for="cat in CATEGORIES" :key="cat" :label="cat" :value="cat" />
        </el-select>
        <el-select v-model="filters.sort" placeholder="排序" class="sel" @change="reload">
          <el-option label="最近更新" value="updated_at,desc" />
          <el-option label="最新发布" value="publish_date,desc" />
          <el-option label="最早发布" value="publish_date,asc" />
        </el-select>
        <el-button type="primary" :icon="Search" @click="reload">查询</el-button>
      </div>

      <el-table :data="records" v-loading="loading" style="width: 100%" class="mt-16">
        <el-table-column prop="id" label="编号" width="100" />
        <el-table-column label="标题" min-width="220">
          <template #default="{ row }">
            <a class="title-link" @click.prevent="router.push(`/cases/${row.id}`)">{{ row.title || '（未命名案例）' }}</a>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="分类" width="100" />
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="STATUS_TYPES[row.review_status]">{{ STATUS_LABELS[row.review_status] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="来源方式" width="100" align="center">
          <template #default="{ row }">{{ SOURCE_TYPE_LABELS[row.source_type] || row.source_type }}</template>
        </el-table-column>
        <el-table-column prop="submitter_name" label="创建人" width="100" />
        <el-table-column label="版本" width="70" align="center">
          <template #default="{ row }">第{{ row.revision_no }}版</template>
        </el-table-column>
        <el-table-column label="更新时间" width="150" align="center">
          <template #default="{ row }">{{ formatTime(row.updated_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="250" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link type="primary" @click="router.push(`/cases/${row.id}`)">查看</el-button>
            <el-button v-if="['draft', 'needs_supplement'].includes(row.review_status)" size="small" link type="primary" @click="router.push(`/teacher/cases/${row.id}/edit`)">编辑</el-button>
            <el-button v-if="['published', 'offline'].includes(row.review_status)" size="small" link type="warning" @click="handleRevise(row)">发起修订</el-button>
            <el-button v-if="row.review_status === 'published'" size="small" link type="danger" @click="openOffline(row)">下线</el-button>
            <el-button v-if="['draft', 'rejected'].includes(row.review_status)" size="small" link type="danger" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="total > size" class="pagination">
        <el-pagination background layout="prev, pager, next, total" :total="total" :page-size="size" :current-page="page" @current-change="onPage" />
      </div>
    </div>

    <el-dialog v-model="offlineDialog" title="案例下线" width="480px">
      <p class="offline-tip">下线后该案例将从列表、检索与首页热门中移除，创建者与管理员仍可查看内容。</p>
      <el-form label-position="top">
        <el-form-item label="下线原因（必填）">
          <el-input v-model="offlineReason" type="textarea" :rows="3" maxlength="300" show-word-limit placeholder="例如：来源链接失效" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="offlineDialog = false">取消</el-button>
        <el-button type="danger" :loading="offlineLoading" :disabled="offlineLoading" @click="confirmOffline">确认下线</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Download } from '@element-plus/icons-vue'
import {
  adminCasesApi, exportCasesApi, offlineCaseApi, reviseCaseApi, deleteCaseApi,
} from '@/api'
import {
  CATEGORIES, STATUS_OPTIONS, STATUS_LABELS, STATUS_TYPES, SOURCE_TYPE_LABELS,
} from '@/api/constants'
import { useWorkbenchStore } from '@/stores/workbench'

const router = useRouter()
const workbench = useWorkbenchStore()

const filters = reactive({ keyword: '', review_status: '', category: '', sort: 'updated_at,desc' })
const page = ref(1)
const size = 12
const records = ref([])
const total = ref(0)
const loading = ref(false)
const exporting = ref(false)

const offlineDialog = ref(false)
const offlineReason = ref('')
const offlineLoading = ref(false)
const offlineTarget = ref(null)

function formatTime(value) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function queryParams() {
  return {
    keyword: filters.keyword || undefined,
    review_status: filters.review_status || undefined,
    category: filters.category || undefined,
    sort: filters.sort,
  }
}

async function load() {
  loading.value = true
  try {
    const data = await adminCasesApi({ ...queryParams(), page: page.value, size })
    records.value = data.records
    total.value = data.total
  } catch {
    records.value = []
  } finally {
    loading.value = false
  }
}

function reload() {
  page.value = 1
  load()
}

function onPage(p) {
  page.value = p
  load()
}

async function exportCsv() {
  exporting.value = true
  try {
    await exportCasesApi(queryParams())
    ElMessage.success('导出成功')
  } catch {
  } finally {
    exporting.value = false
  }
}

async function handleRevise(row) {
  try {
    await ElMessageBox.confirm('发起修订将基于当前内容生成一份可编辑草稿，原内容在修订审核期间继续对外展示。', '发起修订', {
      confirmButtonText: '发起修订',
      cancelButtonText: '取消',
      type: 'info',
    })
  } catch {
    return
  }
  try {
    await reviseCaseApi(row.id)
    ElMessage.success('已生成修订草稿')
    router.push(`/teacher/cases/${row.id}/edit`)
  } catch {
  }
}

function openOffline(row) {
  offlineTarget.value = row
  offlineReason.value = ''
  offlineDialog.value = true
}

async function confirmOffline() {
  if (!offlineReason.value.trim()) {
    ElMessage.warning('请填写下线原因')
    return
  }
  offlineLoading.value = true
  try {
    await offlineCaseApi(offlineTarget.value.id, { reason: offlineReason.value.trim() })
    ElMessage.success('案例已下线')
    offlineDialog.value = false
    load()
    workbench.refresh()
  } catch {
  } finally {
    offlineLoading.value = false
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm('删除后不可恢复，需重新创建或发起修订。', '删除案例', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await deleteCaseApi(row.id)
    ElMessage.success('已删除')
    load()
    workbench.refresh()
  } catch {
  }
}

onMounted(load)
</script>

<style scoped>
.head-actions {
  display: flex;
  gap: 8px;
}
.filter-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.kw {
  width: 240px;
}
.sel {
  width: 150px;
}
.title-link {
  color: var(--text-main);
  font-weight: 600;
  cursor: pointer;
}
.title-link:hover {
  color: var(--primary);
}
.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
.offline-tip {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--warning);
  line-height: 1.7;
}
</style>
