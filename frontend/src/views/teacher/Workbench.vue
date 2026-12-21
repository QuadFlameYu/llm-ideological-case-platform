<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">教师工作区</h1>
      <div class="head-actions">
        <el-button type="primary" plain :icon="MagicStick" @click="router.push('/ai-generate')">AI 辅助生成</el-button>
        <el-button type="primary" :icon="Plus" @click="router.push('/teacher/cases/new')">新建案例</el-button>
      </div>
    </div>

    <div class="card">
      <div class="toolbar">
        <el-radio-group v-model="status" @change="onStatusChange">
          <el-radio-button value="">全部</el-radio-button>
          <el-radio-button v-for="opt in STATUS_OPTIONS" :key="opt.value" :value="opt.value">{{ opt.label }}</el-radio-button>
        </el-radio-group>
      </div>

      <div v-loading="loading" class="table-wrap">
        <el-empty v-if="!loading && records.length === 0" description="您还没有符合条件的案例">
          <el-button type="primary" @click="router.push('/teacher/cases/new')">新建案例</el-button>
        </el-empty>
        <el-table v-else :data="records" style="width: 100%">
          <el-table-column label="标题" min-width="240">
            <template #default="{ row }">
              <a class="title-link" @click.prevent="router.push(`/cases/${row.id}`)">{{ row.title || '（未命名案例）' }}</a>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="110" align="center">
            <template #default="{ row }">
              <el-tag size="small" :type="STATUS_TYPES[row.review_status]">{{ STATUS_LABELS[row.review_status] }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="修订序号" width="90" align="center">
            <template #default="{ row }">第 {{ row.revision_no }} 版</template>
          </el-table-column>
          <el-table-column label="更新时间" width="160" align="center">
            <template #default="{ row }">{{ formatTime(row.updated_at) }}</template>
          </el-table-column>
          <el-table-column label="审核意见" min-width="200">
            <template #default="{ row }">
              <span v-if="row.latest_opinion" class="opinion clamp-2">{{ row.latest_opinion }}</span>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="230" fixed="right">
            <template #default="{ row }">
              <el-button size="small" link type="primary" @click="router.push(`/cases/${row.id}`)">查看</el-button>
              <el-button v-if="['draft', 'needs_supplement'].includes(row.review_status)" size="small" link type="primary" @click="router.push(`/teacher/cases/${row.id}/edit`)">编辑</el-button>
              <el-button v-if="['draft', 'needs_supplement'].includes(row.review_status)" size="small" link type="success" @click="handleSubmit(row)">提交审核</el-button>
              <el-button v-if="['published', 'offline'].includes(row.review_status)" size="small" link type="warning" @click="handleRevise(row)">发起修订</el-button>
              <el-button v-if="['draft', 'rejected'].includes(row.review_status)" size="small" link type="danger" @click="handleDelete(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <div v-if="total > size" class="pagination">
        <el-pagination background layout="prev, pager, next, total" :total="total" :page-size="size" :current-page="page" @current-change="onPageChange" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, MagicStick } from '@element-plus/icons-vue'
import { myCasesApi, submitCaseApi, deleteCaseApi, reviseCaseApi } from '@/api'
import { STATUS_LABELS, STATUS_TYPES, STATUS_OPTIONS } from '@/api/constants'
import { useWorkbenchStore } from '@/stores/workbench'

const router = useRouter()
const workbench = useWorkbenchStore()

const status = ref('')
const page = ref(1)
const size = 10
const records = ref([])
const total = ref(0)
const loading = ref(false)

function formatTime(value) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

async function load() {
  loading.value = true
  try {
    const data = await myCasesApi({ review_status: status.value || undefined, page: page.value, size })
    records.value = data.records
    total.value = data.total
  } catch {
    records.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function onStatusChange() {
  page.value = 1
  load()
}

function onPageChange(p) {
  page.value = p
  load()
}

async function handleSubmit(row) {
  try {
    await ElMessageBox.confirm(`确认提交「${row.title || '未命名案例'}」进入审核吗？提交后审核期间不可编辑。`, '提交审核', {
      confirmButtonText: '提交审核',
      cancelButtonText: '取消',
      type: 'info',
    })
  } catch {
    return
  }
  try {
    const data = await submitCaseApi(row.id)
    if (data.review_status === 'published') ElMessage.success('提交成功，已直接发布')
    else ElMessage.success('已提交审核')
    load()
    workbench.refresh()
  } catch {
    load()
    workbench.refresh()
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

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm('删除后不可恢复，需要重新创建或重新发起修订。', '删除案例', {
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

watch(
  () => status.value,
  () => {
    page.value = 1
  },
)

onMounted(load)
</script>

<style scoped>
.head-actions {
  display: flex;
  gap: 8px;
}
.toolbar {
  margin-bottom: 16px;
}
.table-wrap {
  min-height: 240px;
}
.title-link {
  color: var(--text-main);
  font-weight: 600;
  cursor: pointer;
}
.title-link:hover {
  color: var(--primary);
}
.muted {
  color: var(--text-secondary);
}
.opinion {
  font-size: 13px;
  color: var(--text-regular);
  line-height: 1.6;
}
.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
