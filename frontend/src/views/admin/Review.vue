<template>
  <div class="review-page">
    <div class="review-grid">
      <div class="card queue-panel">
        <div class="panel-head">
          <h2 class="panel-title">待审核队列（{{ total }}）</h2>
          <el-button size="small" :icon="Refresh" @click="reloadQueue">刷新</el-button>
        </div>
        <div class="queue-filters">
          <el-input v-model="keyword" placeholder="按标题搜索" clearable size="small" @keyup.enter="reloadQueue" @clear="reloadQueue" />
          <el-select v-model="category" placeholder="分类" clearable size="small" @change="reloadQueue">
            <el-option v-for="cat in CATEGORIES" :key="cat" :label="cat" :value="cat" />
          </el-select>
        </div>
        <div class="batch-bar">
          <el-checkbox v-model="allChecked" :disabled="queue.length === 0" @change="toggleAll">全选本页</el-checkbox>
          <div class="batch-actions">
            <el-button size="small" type="success" plain :disabled="selectedIds.length === 0" @click="openBatch('approved')">批量通过（{{ selectedIds.length }}）</el-button>
            <el-button size="small" type="danger" plain :disabled="selectedIds.length === 0" @click="openBatch('rejected')">批量退回（{{ selectedIds.length }}）</el-button>
          </div>
        </div>
        <div v-loading="loadingQueue" class="queue-list">
          <div v-if="!loadingQueue && queue.length === 0" class="empty-queue">暂无待审核案例</div>
          <div
            v-for="item in queue"
            :key="item.id"
            class="queue-item"
            :class="{ active: selectedId === item.id }"
            @click="selectCase(item.id)"
          >
            <el-checkbox :model-value="selectedIds.includes(item.id)" @click.stop @change="(val) => toggleSelect(item.id, val)" />
            <div class="queue-main">
              <div class="queue-title">{{ item.title || '（未填写标题）' }}</div>
              <div class="queue-meta">
                <span>{{ item.category || '未分类' }}</span>
                <span>{{ item.submitter_name }}</span>
                <span>{{ formatTime(item.updated_at) }}</span>
              </div>
              <div class="queue-tags">
                <el-tag size="small" type="info" effect="plain">{{ SOURCE_TYPE_LABELS[item.source_type] || item.source_type }}</el-tag>
                <el-tag v-if="item.sync_status === 'failed'" size="small" type="danger">知识库同步失败</el-tag>
                <el-tag v-if="item.revision_no > 1" size="small" type="warning">修订 第{{ item.revision_no }}版</el-tag>
              </div>
            </div>
          </div>
        </div>
        <div v-if="total > size" class="queue-pager">
          <el-pagination small layout="prev, pager, next" :total="total" :page-size="size" :current-page="page" @current-change="onPage" />
        </div>
      </div>

      <div class="card detail-panel" v-loading="loadingDetail">
        <div v-if="!selectedId" class="empty-detail">
          <el-empty description="请从左侧选择一条待审核案例" />
        </div>
        <div v-else-if="detailError" class="empty-detail">
          <el-empty description="案例加载失败">
            <el-button @click="loadDetail(selectedId)">重试</el-button>
          </el-empty>
        </div>
        <template v-else-if="detail">
          <div class="detail-head">
            <div>
              <h2 class="detail-title">{{ detail.title || '（未填写标题）' }}</h2>
              <div class="detail-meta">
                <el-tag size="small" :type="STATUS_TYPES[detail.review_status]">{{ STATUS_LABELS[detail.review_status] }}</el-tag>
                <el-tag size="small" type="info" effect="plain">{{ SOURCE_TYPE_LABELS[detail.source_type] || detail.source_type }}</el-tag>
                <span>创建人：{{ detail.submitter_name }}</span>
                <span>第 {{ detail.revision_no }} 版</span>
                <span>更新于 {{ formatTime(detail.updated_at) }}</span>
              </div>
            </div>
            <div class="head-btns">
              <el-button size="small" @click="router.push(`/cases/${detail.id}`)">打开详情页</el-button>
            </div>
          </div>

          <el-alert
            v-if="detail.review_status === 'pending' && !detail.has_document"
            class="mt-12"
            type="error"
            :closable="false"
            show-icon
            title="待补 PDF：缺少原文文件，不能通过审核"
          />

          <div class="info-grid">
            <div><span class="lbl">来源</span>{{ detail.source || '—' }}</div>
            <div><span class="lbl">发布时间</span>{{ detail.publish_date || '待核实' }}</div>
            <div class="span-2"><span class="lbl">原文链接</span><a v-if="detail.source_url" :href="detail.source_url" target="_blank" rel="noopener" class="link">{{ detail.source_url }}</a><span v-else>—</span></div>
            <div class="span-2">
              <span class="lbl">适用专业</span>
              <el-tag v-for="p in detail.profession" :key="p" size="small" type="success" effect="light" class="tag-gap">{{ p }}</el-tag>
              <span v-if="!detail.profession?.length">—</span>
            </div>
            <div class="span-2">
              <span class="lbl">思政标签</span>
              <el-tag v-for="t in detail.ideological_elements" :key="t" size="small" type="danger" effect="light" class="tag-gap">{{ t }}</el-tag>
              <span v-if="!detail.ideological_elements?.length">—</span>
            </div>
            <div class="span-2">
              <span class="lbl">关键词</span>
              <el-tag v-for="k in detail.keywords" :key="k" size="small" type="info" effect="plain" class="tag-gap">{{ k }}</el-tag>
              <span v-if="!detail.keywords?.length">—</span>
            </div>
          </div>

          <section v-if="detail.background" class="detail-section">
            <h4>案例背景</h4>
            <p class="prose">{{ detail.background }}</p>
          </section>
          <section v-if="detail.process" class="detail-section">
            <h4>案例过程</h4>
            <p class="prose">{{ detail.process }}</p>
          </section>
          <section v-if="detail.result" class="detail-section">
            <h4>案例结果</h4>
            <p class="prose">{{ detail.result }}</p>
          </section>
          <section v-if="detail.professional_knowledge?.length" class="detail-section">
            <h4>专业知识点</h4>
            <div><el-tag v-for="k in detail.professional_knowledge" :key="k" effect="plain" class="tag-gap">{{ k }}</el-tag></div>
          </section>
          <section v-if="detail.teaching_value" class="detail-section">
            <h4>教学应用价值</h4>
            <p class="prose">{{ detail.teaching_value }}</p>
          </section>
          <section class="detail-section">
            <h4>原文附件</h4>
            <a v-if="detail.content" :href="detail.content" target="_blank" rel="noopener" class="link">{{ detail.content }}</a>
            <span v-else class="muted">原文暂未提供</span>
          </section>

          <section v-if="history.length" class="detail-section">
            <h4>历次审核意见</h4>
            <div v-for="(rev, idx) in history" :key="idx" class="history-item">
              <el-tag size="small" :type="reviewTagType(rev.result)">{{ REVIEW_RESULT_LABELS[rev.result] || rev.result }}</el-tag>
              <span class="history-meta">第 {{ rev.revision_no }} 版 · {{ rev.reviewer_name || '系统' }} · {{ formatTime(rev.reviewed_at) }}</span>
              <div v-if="rev.opinion" class="history-opinion">{{ rev.opinion }}</div>
            </div>
          </section>

          <div v-if="detail.review_status === 'pending'" class="decision-box">
            <h4>审核结论</h4>
            <el-radio-group v-model="decision.result">
              <el-radio-button value="approved">通过</el-radio-button>
              <el-radio-button value="needs_supplement">需补充</el-radio-button>
              <el-radio-button value="rejected">驳回</el-radio-button>
            </el-radio-group>
            <el-input
              v-model="decision.opinion"
              type="textarea"
              :rows="3"
              maxlength="500"
              show-word-limit
              :placeholder="decision.result === 'approved' ? '审核意见（可选）' : '请填写审核意见（必填）'"
              class="mt-12"
            />
            <div class="decision-actions">
              <el-button type="primary" :loading="submitting" :disabled="submitting" @click="submitDecision">提交审核结论</el-button>
            </div>
          </div>
          <div v-else class="decision-box done-box">
            <span class="muted">该案例当前状态为「{{ STATUS_LABELS[detail.review_status] }}」，已不在待审核队列中。</span>
          </div>
        </template>
      </div>
    </div>

    <el-dialog v-model="batchDialog" :title="batchTitle" width="520px">
      <el-form label-position="top">
        <el-form-item label="审核结论">
          <el-radio-group v-model="batchForm.result">
            <el-radio-button value="approved">通过</el-radio-button>
            <el-radio-button value="needs_supplement">需补充</el-radio-button>
            <el-radio-button value="rejected">驳回</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item :label="batchForm.result === 'approved' ? '审核意见（可选）' : '审核意见（必填）'">
          <el-input v-model="batchForm.opinion" type="textarea" :rows="3" maxlength="500" show-word-limit placeholder="整批共用同一条审核意见" />
        </el-form-item>
        <el-form-item label="确认信息">
          <span class="muted">将对 {{ selectedIds.length }} 条案例执行批量审核，部分失败不影响已成功的案例。</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="batchDialog = false">取消</el-button>
        <el-button type="primary" :loading="batchSubmitting" :disabled="batchSubmitting" @click="submitBatch">{{ batchSubmitText }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchResultDialog" title="批量审核结果" width="620px">
      <div class="batch-summary">
        共 {{ batchResult.total }} 条，成功 {{ batchResult.succeeded }} 条，失败 {{ batchResult.failed }} 条
      </div>
      <el-table :data="batchResult.results" size="small" max-height="360">
        <el-table-column prop="id" label="案例编号" width="110" />
        <el-table-column label="结果" width="120">
          <template #default="{ row }">
            <el-tag size="small" :type="row.code === 0 ? 'success' : 'danger'">{{ row.code === 0 ? '成功' : '失败' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="说明" min-width="180">
          <template #default="{ row }">
            {{ row.code === 0 ? `状态：${STATUS_LABELS[row.review_status] || row.review_status}` : row.message }}
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import {
  listReviewsApi, getCaseApi, caseReviewInfoApi, reviewCaseApi, batchReviewApi,
} from '@/api'
import {
  CATEGORIES, SOURCE_TYPE_LABELS, STATUS_LABELS, STATUS_TYPES, REVIEW_RESULT_LABELS,
} from '@/api/constants'
import { useWorkbenchStore } from '@/stores/workbench'

const route = useRoute()
const router = useRouter()
const workbench = useWorkbenchStore()

const queue = ref([])
const total = ref(0)
const page = ref(1)
const size = 20
const loadingQueue = ref(false)
const keyword = ref('')
const category = ref('')
const selectedIds = ref([])
const allChecked = ref(false)

const selectedId = ref('')
const detail = ref(null)
const history = ref([])
const loadingDetail = ref(false)
const detailError = ref(false)
const submitting = ref(false)
const decision = reactive({ result: 'approved', opinion: '' })

const batchDialog = ref(false)
const batchForm = reactive({ result: 'approved', opinion: '' })
const batchSubmitting = ref(false)
const batchResultDialog = ref(false)
const batchResult = reactive({ total: 0, succeeded: 0, failed: 0, results: [] })

const batchTitle = computed(() => (batchForm.result === 'approved' ? `批量通过（${selectedIds.value.length} 条）` : batchForm.result === 'rejected' ? `批量退回（${selectedIds.value.length} 条）` : `批量审核（${selectedIds.value.length} 条）`))
const batchSubmitText = computed(() => ({ approved: '确认通过', needs_supplement: '确认退回补充', rejected: '确认驳回' }[batchForm.result] || '确认'))

function formatTime(value) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function reviewTagType(result) {
  return { approved: 'success', needs_supplement: 'warning', rejected: 'danger', offline: 'info' }[result] || 'info'
}

async function loadQueue() {
  loadingQueue.value = true
  try {
    const data = await listReviewsApi({
      keyword: keyword.value || undefined,
      category: category.value || undefined,
      page: page.value,
      size,
      sort: 'updated_at,asc',
    })
    queue.value = data.records
    total.value = data.total
    selectedIds.value = selectedIds.value.filter((id) => queue.value.some((item) => item.id === id))
    allChecked.value = queue.value.length > 0 && queue.value.every((item) => selectedIds.value.includes(item.id))
    workbench.pendingReviewCount = data.total
  } catch {
    queue.value = []
  } finally {
    loadingQueue.value = false
  }
}

function reloadQueue() {
  page.value = 1
  selectedIds.value = []
  allChecked.value = false
  loadQueue()
}

function onPage(p) {
  page.value = p
  loadQueue()
}

function toggleSelect(id, checked) {
  if (checked) {
    if (!selectedIds.value.includes(id)) selectedIds.value.push(id)
  } else {
    selectedIds.value = selectedIds.value.filter((item) => item !== id)
  }
  allChecked.value = queue.value.length > 0 && queue.value.every((item) => selectedIds.value.includes(item.id))
}

function toggleAll(checked) {
  selectedIds.value = checked ? queue.value.map((item) => item.id) : []
}

async function selectCase(id) {
  selectedId.value = id
  router.replace({ path: `/admin/review/${id}`, query: { ...route.query } })
  await loadDetail(id)
}

async function loadDetail(id) {
  loadingDetail.value = true
  detailError.value = false
  detail.value = null
  history.value = []
  decision.result = 'approved'
  decision.opinion = ''
  try {
    detail.value = await getCaseApi(id)
    try {
      const info = await caseReviewInfoApi(id)
      history.value = info.history || []
    } catch {
      history.value = []
    }
  } catch {
    detailError.value = true
  } finally {
    loadingDetail.value = false
  }
}

async function submitDecision() {
  if (decision.result !== 'approved' && !decision.opinion.trim()) {
    ElMessage.warning('需补充与驳回必须填写审核意见')
    return
  }
  const label = REVIEW_RESULT_LABELS[decision.result]
  const tip = decision.opinion.trim() ? `审核意见：${decision.opinion.trim()}` : '审核意见：无'
  try {
    await ElMessageBox.confirm(`确认对「${detail.value.title || '未命名案例'}」执行「${label}」？\n${tip}`, `确认${label}`, {
      confirmButtonText: label,
      cancelButtonText: '取消',
      type: decision.result === 'approved' ? 'info' : 'warning',
    })
  } catch {
    return
  }
  submitting.value = true
  try {
    await reviewCaseApi(selectedId.value, { result: decision.result, opinion: decision.opinion.trim() })
    ElMessage.success(`审核完成：${label}`)
    await loadQueue()
    workbench.refresh()
    const next = queue.value.find((item) => item.id !== selectedId.value)
    if (next) await selectCase(next.id)
    else {
      selectedId.value = ''
      detail.value = null
      router.replace('/admin/review')
    }
  } catch {
    await loadDetail(selectedId.value)
  } finally {
    submitting.value = false
  }
}

function openBatch(result) {
  batchForm.result = result
  batchForm.opinion = ''
  batchDialog.value = true
}

async function submitBatch() {
  if (batchForm.result !== 'approved' && !batchForm.opinion.trim()) {
    ElMessage.warning('需补充与驳回必须填写审核意见')
    return
  }
  try {
    await ElMessageBox.confirm(`确认对选中的 ${selectedIds.value.length} 条案例执行批量${REVIEW_RESULT_LABELS[batchForm.result]}？`, '批量审核', {
      confirmButtonText: batchSubmitText.value,
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  batchSubmitting.value = true
  try {
    const data = await batchReviewApi({ ids: [...selectedIds.value], result: batchForm.result, opinion: batchForm.opinion.trim() })
    Object.assign(batchResult, data)
    batchDialog.value = false
    batchResultDialog.value = true
    selectedIds.value = []
    allChecked.value = false
    await loadQueue()
    workbench.refresh()
    if (selectedId.value && !queue.value.some((item) => item.id === selectedId.value)) {
      const next = queue.value[0]
      if (next) await selectCase(next.id)
      else {
        selectedId.value = ''
        detail.value = null
        router.replace('/admin/review')
      }
    }
  } catch {
  } finally {
    batchSubmitting.value = false
  }
}

onMounted(async () => {
  await loadQueue()
  const routeId = typeof route.params.id === 'string' ? route.params.id : ''
  if (routeId) {
    selectedId.value = routeId
    await loadDetail(routeId)
  } else if (queue.value.length) {
    await selectCase(queue.value[0].id)
  }
})
</script>

<style scoped>
.review-grid {
  display: grid;
  grid-template-columns: 380px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.queue-panel {
  padding: 16px;
  position: sticky;
  top: 80px;
  max-height: calc(100vh - 100px);
  display: flex;
  flex-direction: column;
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.panel-title {
  margin: 0;
  font-size: 16px;
  font-family: var(--font-serif);
}
.queue-filters {
  display: grid;
  grid-template-columns: 1fr 120px;
  gap: 8px;
  margin-bottom: 10px;
}
.batch-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 8px 0;
  border-top: 1px solid var(--border-color);
  border-bottom: 1px solid var(--border-color);
  margin-bottom: 10px;
}
.batch-actions {
  display: flex;
  gap: 6px;
}
.queue-list {
  overflow: auto;
  flex: 1;
  min-height: 120px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.empty-queue {
  text-align: center;
  color: var(--text-secondary);
  padding: 28px 0;
  font-size: 14px;
}
.queue-item {
  display: flex;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
}
.queue-item:hover {
  border-color: var(--primary-light);
}
.queue-item.active {
  border-color: var(--primary);
  background: #f9e4e1;
}
.queue-main {
  min-width: 0;
  flex: 1;
}
.queue-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
  line-height: 1.5;
}
.queue-meta {
  margin-top: 4px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: var(--text-secondary);
}
.queue-tags {
  margin-top: 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.queue-pager {
  margin-top: 10px;
  display: flex;
  justify-content: center;
}
.detail-panel {
  padding: 22px 26px;
  min-height: 300px;
}
.empty-detail {
  padding: 40px 0;
}
.detail-title {
  margin: 0 0 8px;
  font-size: 22px;
  font-family: var(--font-serif);
  line-height: 1.4;
}
.detail-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 13px;
  color: var(--text-secondary);
}
.detail-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.info-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px 20px;
  padding: 14px 0;
  margin-top: 12px;
  border-top: 1px solid var(--border-color);
  border-bottom: 1px solid var(--border-color);
  font-size: 13px;
  line-height: 1.7;
}
.span-2 {
  grid-column: span 2;
}
.lbl {
  display: inline-block;
  width: 72px;
  color: var(--text-secondary);
}
.tag-gap {
  margin-right: 6px;
  margin-bottom: 4px;
}
.detail-section {
  margin-top: 18px;
}
.detail-section h4 {
  font-size: 15px;
  margin: 0 0 8px;
  padding-left: 8px;
  border-left: 3px solid var(--primary);
  font-family: var(--font-serif);
}
.prose {
  margin: 0;
  white-space: pre-wrap;
  line-height: 1.85;
  font-size: 14px;
  color: var(--text-regular);
}
.link {
  color: var(--primary);
  word-break: break-all;
}
.link:hover {
  text-decoration: underline;
}
.muted {
  color: var(--text-secondary);
  font-size: 13px;
}
.history-item {
  padding: 8px 0;
  border-bottom: 1px dashed var(--border-color);
}
.history-meta {
  margin-left: 8px;
  font-size: 12px;
  color: var(--text-secondary);
}
.history-opinion {
  margin-top: 4px;
  font-size: 13px;
  color: var(--text-regular);
  white-space: pre-wrap;
}
.decision-box {
  margin-top: 22px;
  padding: 16px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: #faf6ec;
}
.decision-box h4 {
  margin: 0 0 10px;
  font-size: 15px;
  font-family: var(--font-serif);
}
.decision-actions {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
}
.done-box {
  text-align: center;
}
.mt-12 {
  margin-top: 12px;
}
.batch-summary {
  margin-bottom: 12px;
  font-size: 14px;
}
@media (max-width: 1100px) {
  .review-grid {
    grid-template-columns: 1fr;
  }
  .queue-panel {
    position: static;
    max-height: none;
  }
}
</style>
