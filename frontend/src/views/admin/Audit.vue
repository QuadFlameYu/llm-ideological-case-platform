<template>
  <div>
    <div class="page-header">
      <h1 class="page-title">操作日志</h1>
    </div>

    <div class="card">
      <div class="filter-row">
        <el-input v-model="filters.operator" placeholder="操作人（用户名或ID）" clearable class="kw" @keyup.enter="reload" @clear="reload" />
        <el-select v-model="filters.action" placeholder="全部操作类型" clearable filterable class="sel-wide" @change="reload">
          <el-option v-for="(label, value) in AUDIT_ACTIONS" :key="value" :label="label" :value="value" />
        </el-select>
        <el-date-picker
          v-model="filters.dateRange"
          type="daterange"
          value-format="YYYYMMDD"
          format="YYYY-MM-DD"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          class="date"
          @change="reload"
        />
        <el-button type="primary" :icon="Search" @click="reload">查询</el-button>
        <el-button @click="reset">重置</el-button>
      </div>

      <el-table :data="records" v-loading="loading" style="width: 100%" class="mt-16">
        <el-table-column label="时间" width="160">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column prop="operator_name" label="操作人" width="130" />
        <el-table-column label="操作类型" width="150">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ AUDIT_ACTIONS[row.action] || row.action }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="对象" width="160">
          <template #default="{ row }">
            <span v-if="row.target_type || row.target_id">{{ row.target_type || '—' }} / {{ row.target_id || '—' }}</span>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column label="详情" min-width="260">
          <template #default="{ row }">{{ formatDetail(row.detail) }}</template>
        </el-table-column>
      </el-table>

      <div v-if="total > size" class="pagination">
        <el-pagination background layout="prev, pager, next, total" :total="total" :page-size="size" :current-page="page" @current-change="onPage" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { Search } from '@element-plus/icons-vue'
import { listAuditLogsApi } from '@/api'
import { AUDIT_ACTIONS } from '@/api/constants'

const filters = reactive({ operator: '', action: '', dateRange: [] })
const page = ref(1)
const size = 15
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

function formatDetail(detail) {
  if (detail === null || detail === undefined || detail === '') return '—'
  if (typeof detail === 'string') return detail
  try {
    return JSON.stringify(detail)
  } catch {
    return String(detail)
  }
}

async function load() {
  loading.value = true
  try {
    const params = {
      operator: filters.operator || undefined,
      action: filters.action || undefined,
      date_from: filters.dateRange?.[0] || undefined,
      date_to: filters.dateRange?.[1] || undefined,
      page: page.value,
      size,
      sort: 'created_at,desc',
    }
    const data = await listAuditLogsApi(params)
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

function reset() {
  filters.operator = ''
  filters.action = ''
  filters.dateRange = []
  reload()
}

function onPage(p) {
  page.value = p
  load()
}

onMounted(load)
</script>

<style scoped>
.filter-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}
.kw {
  width: 200px;
}
.sel-wide {
  width: 190px;
}
.date {
  width: 260px;
}
.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
