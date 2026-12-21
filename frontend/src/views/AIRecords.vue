<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">我的生成记录</h1>
      <el-button link type="primary" :icon="ArrowLeft" @click="router.push('/ai-generate')">返回生成和上传案例</el-button>
    </div>

    <div class="card">
      <div v-loading="loading">
        <el-empty v-if="!loading && records.length === 0" description="暂无生成记录">
          <el-button type="primary" @click="router.push('/ai-generate')">去生成案例</el-button>
        </el-empty>
        <el-table v-else :data="records" style="width: 100%">
          <el-table-column label="生成时间" width="160" align="center">
            <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="生成条件" min-width="240">
            <template #default="{ row }">
              <span>{{ (row.ideological_elements || []).join('、') || '—' }} · {{ (row.profession || []).join('、') || '—' }}</span>
              <span v-if="row.keywords?.length" class="muted">（{{ row.keywords.join('、') }}）</span>
            </template>
          </el-table-column>
          <el-table-column label="综合评分" width="100" align="center">
            <template #default="{ row }">
              <span class="score">{{ row.total_score ?? '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="130" align="center">
            <template #default="{ row }">
              <el-tag size="small" :type="row.status === 'saved' ? 'success' : 'info'">
                {{ row.status === 'saved' ? '已另存为草稿' : '仅生成' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="260" fixed="right">
            <template #default="{ row }">
              <el-button size="small" link type="primary" @click="viewRecord(row.id)">查看</el-button>
              <el-button v-if="row.status === 'saved' && row.case_id" size="small" link type="primary" @click="router.push(`/teacher/cases/${row.case_id}/edit`)">去编辑</el-button>
              <el-button size="small" link type="danger" @click="removeRecord(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div v-if="total > size" class="pagination">
          <el-pagination background layout="prev, pager, next, total" :total="total" :page-size="size" :current-page="page" @current-change="onPage" />
        </div>
      </div>
    </div>

    <el-dialog v-model="dialog" title="生成记录详情" width="780px">
      <template v-if="detail">
        <div class="detail-line">
          <span class="muted">生成条件：</span>
          <span>思政方向 {{ (detail.request?.ideological_elements || []).join('、') }}；专业 {{ (detail.request?.profession || []).join('、') }}；关键词 {{ (detail.request?.keywords || []).join('、') || '无' }}</span>
        </div>
        <div class="detail-line">
          <span class="muted">综合评分：</span>
          <b class="score">{{ detail.evaluation?.total ?? '—' }}</b>
          <el-tag v-if="detail.case_id" size="small" type="success" class="ml-8">已另存为 {{ detail.case_id }}</el-tag>
          <el-tag v-else size="small" type="info" class="ml-8">仅生成</el-tag>
        </div>
        <div v-if="detail.evaluation?.dimensions?.length" class="dim-list">
          <div v-for="dim in detail.evaluation.dimensions" :key="dim.name" class="dim-item">
            <div class="dim-head">
              <span>{{ dim.name }}</span>
              <b>{{ dim.score }}/10</b>
            </div>
            <el-progress :percentage="dim.score * 10" :show-text="false" :stroke-width="8" />
            <div v-if="dim.comment" class="dim-comment">{{ dim.comment }}</div>
          </div>
        </div>
        <div v-if="detail.evaluation?.suggestions?.length" class="suggest-box">
          <div class="muted">修改建议：</div>
          <ul>
            <li v-for="(s, idx) in detail.evaluation.suggestions" :key="idx">{{ s }}</li>
          </ul>
        </div>
        <div v-if="detail.references?.length" class="detail-line">
          <span class="muted">参考案例：</span>
          <a v-for="ref in detail.references" :key="ref.id" class="link ref-link" @click.prevent="router.push(`/cases/${ref.id}`)">{{ ref.id }} {{ ref.title }}</a>
        </div>
        <el-divider>生成结果</el-divider>
        <pre class="result-text">{{ detail.result?.content }}</pre>
        <AIChatPanel v-if="showChat" class="mt-16" :record-id="detailId" :title="detail.result?.title || '生成案例'" />
      </template>
      <template #footer>
        <el-button type="primary" plain :icon="ChatDotRound" @click="showChat = !showChat">{{ showChat ? '关闭问答' : 'AI 问答' }}</el-button>
        <el-button @click="dialog = false">关闭</el-button>
        <el-button v-if="detail?.case_id" type="primary" @click="goEditCase">去编辑案例</el-button>
        <el-button v-else-if="detail" type="primary" :loading="saving" :disabled="saving" @click="saveDraftAndEdit">保存为草稿并编辑</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, ChatDotRound } from '@element-plus/icons-vue'
import {
  listAiRecordsApi, getAiRecordApi, deleteAiRecordApi, createCaseApi, listTagsApi, listProfessionsApi,
} from '@/api'
import { CATEGORIES } from '@/api/constants'
import AIChatPanel from '@/components/AIChatPanel.vue'

const router = useRouter()

const page = ref(1)
const size = 10
const records = ref([])
const total = ref(0)
const loading = ref(false)
const dialog = ref(false)
const detail = ref(null)
const detailId = ref('')
const saving = ref(false)
const showChat = ref(false)
const professionNames = ref(new Set())
const allTagNames = ref(new Set())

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
    const data = await listAiRecordsApi({ page: page.value, size, sort: 'created_at,desc' })
    records.value = data.records
    total.value = data.total
  } catch {
    records.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function onPage(p) {
  page.value = p
  load()
}

async function loadDicts() {
  try {
    const [tagData, profData] = await Promise.all([listTagsApi(), listProfessionsApi()])
    professionNames.value = new Set(profData.items.map((p) => p.name))
    const tree = tagData.items
    const names = tree.map((t) => t.name)
    for (const t of tree) {
      for (const c of t.children || []) names.push(c.name)
    }
    allTagNames.value = new Set(names)
  } catch {
    // 字典加载失败不阻断列表
  }
}

async function viewRecord(id) {
  try {
    detailId.value = id
    detail.value = await getAiRecordApi(id)
    showChat.value = false
    dialog.value = true
  } catch {
    // 拦截器提示
  }
}

async function removeRecord(row) {
  try {
    await ElMessageBox.confirm('删除后该生成记录不再显示，已另存为草稿的案例不受影响。', '删除生成记录', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await deleteAiRecordApi(row.id)
    ElMessage.success('已删除')
    if (dialog.value && detailId.value === row.id) dialog.value = false
    load()
  } catch {
    // 拦截器提示
  }
}

function goEditCase() {
  dialog.value = false
  router.push(`/teacher/cases/${detail.value.case_id}/edit`)
}

async function saveDraftAndEdit() {
  if (!detail.value) return
  saving.value = true
  try {
    const d = detail.value.result?.data || {}
    if (!d.title && !d.background) {
      ElMessage.warning('该记录没有可保存的结构化内容，请重新生成')
      return
    }
    const req = detail.value.request || {}
    const professions = (d.profession || []).filter((name) => professionNames.value.has(name))
    const tags = (d.ideological_elements || []).filter((name) => allTagNames.value.has(name))
    const payload = {
      title: d.title || '',
      category: CATEGORIES.includes(d.category) ? d.category : '',
      source: d.source || 'AI 辅助生成',
      source_url: d.source_url || '',
      publish_date: d.publish_date || '',
      background: d.background || '',
      process: d.process || '',
      result: d.result || '',
      teaching_value: d.teaching_value || '',
      keywords: d.keywords?.length ? d.keywords : (req.keywords || []),
      professional_knowledge: d.professional_knowledge || [],
      profession: professions.length ? professions : (req.profession || []),
      ideological_elements: tags.length ? tags : (req.ideological_elements || []),
      content: d.content || '',
      record_id: detailId.value,
    }
    const res = await createCaseApi(payload)
    ElMessage.success('已保存为草稿，请核对修改后提交审核')
    dialog.value = false
    router.push(`/teacher/cases/${res.id}/edit`)
  } catch {
    // 拦截器提示
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadDicts()
  load()
})
</script>

<style scoped>
.muted {
  color: var(--text-secondary);
  font-size: 13px;
}
.score {
  font-size: 18px;
  font-weight: 700;
  color: var(--primary);
}
.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
.detail-line {
  margin-bottom: 10px;
  font-size: 14px;
  line-height: 1.7;
}
.ml-8 {
  margin-left: 8px;
}
.dim-list {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px 20px;
  margin: 12px 0;
}
.dim-head {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  margin-bottom: 4px;
}
.dim-comment {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-secondary);
}
.suggest-box {
  background: #faf6ec;
  border-radius: 8px;
  padding: 10px 14px;
  margin: 12px 0;
  font-size: 13px;
}
.suggest-box ul {
  margin: 6px 0 0;
  padding-left: 18px;
  line-height: 1.8;
}
.link {
  color: var(--primary);
  cursor: pointer;
}
.link:hover {
  text-decoration: underline;
}
.ref-link {
  margin-right: 12px;
}
.result-text {
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 14px;
  line-height: 1.8;
  margin: 0;
  max-height: 420px;
  overflow: auto;
  background: #faf6ec;
  padding: 14px;
  border-radius: 8px;
}
</style>
