<template>
  <div class="page">
    <div class="back-line">
      <el-button link :icon="ArrowLeft" @click="goBack">返回</el-button>
    </div>

    <div v-if="loading" class="card">
      <el-skeleton animated :rows="8" />
    </div>

    <div v-else-if="notFound" class="card empty-block">
      <el-empty description="案例不存在或您无权查看" />
      <el-button type="primary" @click="router.push('/cases')">返回案例库</el-button>
    </div>

    <div v-else-if="error" class="card empty-block">
      <p>加载失败，请稍后重试</p>
      <el-button type="primary" @click="load">重试</el-button>
    </div>

    <template v-else-if="item">
      <div class="card detail-card">
        <div class="detail-head">
          <div class="head-main">
            <div class="head-tags">
              <el-tag effect="plain">{{ item.category || '未分类' }}</el-tag>
              <el-tag type="info" effect="plain">{{ SOURCE_TYPE_LABELS[item.source_type] || item.source_type }}</el-tag>
              <el-tag v-if="item.review_status !== 'published'" :type="STATUS_TYPES[item.review_status]">{{ STATUS_LABELS[item.review_status] }}</el-tag>
            </div>
            <h1 class="detail-title">{{ item.title || '（未命名案例）' }}</h1>
            <div class="detail-meta">
              <span>来源：{{ item.source || '待补充' }}</span>
              <span>发布日期：{{ item.publish_date || '待核实' }}</span>
              <span>采集日期：{{ item.collect_date || '—' }}</span>
              <span v-if="item.revision_no > 1">第 {{ item.revision_no }} 版</span>
            </div>
          </div>
          <div class="head-actions">
            <el-button
              v-if="item.review_status === 'published'"
              :type="item.favorited ? 'warning' : 'default'"
              :icon="Star"
              :loading="favoriteLoading"
              @click="toggleFavorite"
            >
              {{ item.favorited ? '已收藏' : '收藏' }}
            </el-button>
            <el-button v-if="canAsk" type="primary" plain :icon="ChatDotRound" @click="showChat = !showChat">
              {{ showChat ? '关闭问答' : 'AI 问答' }}
            </el-button>
            <el-button v-if="canExport" :icon="Download" :loading="exporting" @click="exportDocx">导出 Word</el-button>
            <el-button v-if="canEdit" type="primary" :icon="Edit" @click="router.push(`/teacher/cases/${item.id}/edit`)">去编辑</el-button>
            <el-button v-else-if="canRevise" type="primary" :icon="EditPen" :loading="revising" @click="handleRevise">发起修订</el-button>
          </div>
        </div>

        <el-alert
          v-if="isOfflineStub"
          class="mt-16"
          type="info"
          :closable="false"
          show-icon
          title="内容已下线"
          description="该案例已停止对外展示，暂无法查看正文内容。"
        />

        <template v-else>
          <el-alert
            v-if="item.review_status !== 'published'"
            class="mt-16"
            type="warning"
            :closable="false"
            show-icon
            :title="`当前状态：${STATUS_LABELS[item.review_status]}（仅本人与管理员可见）`"
          />

          <div class="info-grid mt-16">
            <div class="info-item">
              <span class="info-label">适用专业</span>
              <div class="info-value">
                <el-tag v-for="p in item.profession" :key="p" size="small" type="success" effect="light">{{ p }}</el-tag>
                <span v-if="!item.profession?.length">—</span>
              </div>
            </div>
            <div class="info-item">
              <span class="info-label">思政标签</span>
              <div class="info-value">
                <el-tag v-for="t in item.ideological_elements" :key="t" size="small" type="danger" effect="light">{{ t }}</el-tag>
                <span v-if="!item.ideological_elements?.length">—</span>
              </div>
            </div>
            <div class="info-item">
              <span class="info-label">关键词</span>
              <div class="info-value">
                <el-tag v-for="k in item.keywords" :key="k" size="small" type="info" effect="plain">{{ k }}</el-tag>
                <span v-if="!item.keywords?.length">—</span>
              </div>
            </div>
            <div class="info-item">
              <span class="info-label">原文链接</span>
              <div class="info-value">
                <a v-if="item.source_url" :href="item.source_url" target="_blank" rel="noopener" class="link">{{ item.source_url }}</a>
                <span v-else>—</span>
              </div>
            </div>
          </div>

          <section v-if="item.background" class="content-section">
            <h3>案例背景</h3>
            <p class="prose">{{ item.background }}</p>
          </section>
          <section v-if="item.process" class="content-section">
            <h3>案例过程</h3>
            <p class="prose">{{ item.process }}</p>
          </section>
          <section v-if="item.result" class="content-section">
            <h3>案例结果</h3>
            <p class="prose">{{ item.result }}</p>
          </section>
          <section v-if="item.professional_knowledge?.length" class="content-section">
            <h3>专业知识点</h3>
            <div class="chip-list">
              <el-tag v-for="k in item.professional_knowledge" :key="k" effect="plain">{{ k }}</el-tag>
            </div>
          </section>
          <section v-if="item.teaching_value" class="content-section">
            <h3>教学应用价值</h3>
            <p class="prose">{{ item.teaching_value }}</p>
          </section>
          <section class="content-section">
            <h3>原文附件</h3>
            <a v-if="item.content" :href="item.content" target="_blank" rel="noopener" class="link">{{ item.content }}</a>
            <span v-else class="muted">原文暂不可查看</span>
          </section>
        </template>
      </div>

      <div v-if="reviewInfo && reviewInfo.history?.length" class="card mt-16">
        <h3 class="block-title">审核意见</h3>
        <div class="review-list">
          <div v-for="(rev, idx) in reviewInfo.history" :key="idx" class="review-item">
            <div class="review-head">
              <el-tag size="small" :type="reviewTagType(rev.result)">{{ REVIEW_RESULT_LABELS[rev.result] || rev.result }}</el-tag>
              <span class="review-meta">
                第 {{ rev.revision_no }} 版 · {{ rev.reviewer_name || '系统' }} · {{ formatTime(rev.reviewed_at) }}
              </span>
            </div>
            <div v-if="rev.opinion" class="review-opinion">{{ rev.opinion }}</div>
          </div>
        </div>
      </div>

      <AIChatPanel v-if="canAsk && showChat" class="mt-16" :case-id="item.id" :title="item.title || ''" />
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, Star, Download, Edit, EditPen, ChatDotRound } from '@element-plus/icons-vue'
import {
  getCaseApi,
  favoriteCaseApi,
  unfavoriteCaseApi,
  exportCaseApi,
  caseReviewInfoApi,
  reviseCaseApi,
} from '@/api'
import { SOURCE_TYPE_LABELS, STATUS_LABELS, STATUS_TYPES, REVIEW_RESULT_LABELS } from '@/api/constants'
import { useUserStore } from '@/stores/user'
import AIChatPanel from '@/components/AIChatPanel.vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const item = ref(null)
const loading = ref(true)
const notFound = ref(false)
const error = ref(false)
const favoriteLoading = ref(false)
const exporting = ref(false)
const revising = ref(false)
const reviewInfo = ref(null)

const showChat = ref(false)

const isAdmin = computed(() => userStore.isAdmin)
const isOwner = computed(() => item.value && item.value.created_by === userStore.userInfo?.id)
const isOfflineStub = computed(() => {
  const d = item.value
  return d && d.review_status === 'offline' && !d.background && !d.process && !d.result
})
const canEdit = computed(() => {
  const d = item.value
  if (!d) return false
  return ['draft', 'needs_supplement'].includes(d.review_status) && (isOwner.value || isAdmin.value)
})
const canRevise = computed(() => {
  const d = item.value
  if (!d) return false
  return ['published', 'offline'].includes(d.review_status) && (isOwner.value || isAdmin.value)
})
const canExport = computed(() => item.value && item.value.review_status === 'published' && userStore.canAI)
const canAsk = computed(() => item.value && item.value.review_status === 'published' && !isOfflineStub.value)

function goBack() {
  if (window.history.length > 1) router.back()
  else router.push('/cases')
}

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

async function load() {
  loading.value = true
  notFound.value = false
  error.value = false
  reviewInfo.value = null
  try {
    item.value = await getCaseApi(route.params.id)
    if (isOwner.value || isAdmin.value) {
      try {
        reviewInfo.value = await caseReviewInfoApi(route.params.id)
      } catch {
        reviewInfo.value = null
      }
    }
  } catch (e) {
    if (e.code === 3000) notFound.value = true
    else error.value = true
  } finally {
    loading.value = false
  }
}

async function toggleFavorite() {
  if (!item.value) return
  favoriteLoading.value = true
  const before = item.value.favorited
  try {
    if (before) {
      await unfavoriteCaseApi(item.value.id)
      item.value.favorited = false
      ElMessage.success('已取消收藏')
    } else {
      await favoriteCaseApi(item.value.id)
      item.value.favorited = true
      ElMessage.success('已收藏')
    }
  } catch {
    item.value.favorited = before
  } finally {
    favoriteLoading.value = false
  }
}

async function exportDocx() {
  exporting.value = true
  try {
    await exportCaseApi(item.value.id, item.value.title)
    ElMessage.success('导出成功')
  } catch {
  } finally {
    exporting.value = false
  }
}

async function handleRevise() {
  try {
    await ElMessageBox.confirm('发起修订将基于当前内容生成一份可编辑草稿，原内容在修订审核期间继续对外展示。', '发起修订', {
      confirmButtonText: '发起修订',
      cancelButtonText: '取消',
      type: 'info',
    })
  } catch {
    return
  }
  revising.value = true
  try {
    await reviseCaseApi(item.value.id)
    ElMessage.success('已生成修订草稿')
    router.push(`/teacher/cases/${item.value.id}/edit`)
  } catch {
  } finally {
    revising.value = false
  }
}

watch(
  () => route.params.id,
  () => load(),
)
onMounted(load)
</script>

<style scoped>
.back-line {
  margin-bottom: 10px;
}
.detail-card {
  padding: 28px 32px;
}
.detail-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.head-tags {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.detail-title {
  font-size: 27px;
  line-height: 1.45;
  margin: 12px 0 12px;
  font-family: var(--font-serif);
  letter-spacing: 0.3px;
}
.detail-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 13px;
  color: var(--text-secondary);
}
.head-actions {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  flex-wrap: wrap;
}
.info-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px 28px;
  padding: 18px 0;
  border-top: 1px solid var(--border-color);
  border-bottom: 1px solid var(--border-color);
}
.info-item {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}
.info-label {
  flex: none;
  width: 72px;
  font-size: 13px;
  color: var(--text-secondary);
  padding-top: 2px;
}
.info-value {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 13px;
  line-height: 1.6;
  word-break: break-all;
}
.link {
  color: var(--primary);
  word-break: break-all;
}
.link:hover {
  text-decoration: underline;
}
.content-section {
  margin-top: 26px;
}
.content-section h3 {
  font-size: 17px;
  margin: 0 0 12px;
  padding-left: 10px;
  border-left: 3px solid var(--primary);
  font-family: var(--font-serif);
  line-height: 1.4;
}
.prose {
  margin: 0;
  white-space: pre-wrap;
  line-height: 1.95;
  font-size: 15px;
  color: var(--text-regular);
  max-width: 76ch;
}
.chip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.muted {
  color: var(--text-secondary);
  font-size: 13px;
}
.block-title {
  font-size: 17px;
  margin: 0 0 12px;
  font-family: var(--font-serif);
}
.review-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.review-item {
  border-left: 3px solid var(--border-color);
  padding-left: 12px;
}
.review-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.review-meta {
  font-size: 12px;
  color: var(--text-secondary);
}
.review-opinion {
  margin-top: 6px;
  font-size: 14px;
  line-height: 1.7;
  color: var(--text-regular);
  white-space: pre-wrap;
}
.ask-input {
  margin-top: 12px;
}
.ask-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 10px;
}
.ask-progress {
  margin-top: 12px;
  font-size: 13px;
  color: var(--warning);
}
.ask-refs {
  margin-top: 12px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.refs-label {
  font-size: 13px;
  color: var(--text-secondary);
}
.ref-chip {
  font-size: 12px;
  padding: 2px 10px;
  border-radius: 999px;
  background: #f9e4e1;
  color: var(--primary-dark);
}
.ask-error {
  margin-top: 12px;
  color: var(--danger);
  font-size: 14px;
}
.answer-box {
  margin-top: 14px;
  padding: 16px;
  background: #faf6ec;
  border: 1px solid var(--border-color);
  border-radius: 8px;
}
.answer-text {
  white-space: pre-wrap;
  line-height: 1.9;
  font-size: 15px;
  color: var(--text-regular);
}
.cursor {
  color: var(--primary);
  animation: blink 1s steps(2, start) infinite;
}
@keyframes blink {
  to {
    visibility: hidden;
  }
}
.empty-block {
  text-align: center;
  padding: 40px;
}
@media (max-width: 760px) {
  .detail-card {
    padding: 18px 16px;
  }
  .detail-title {
    font-size: 22px;
  }
  .info-grid {
    grid-template-columns: 1fr;
    gap: 12px;
  }
  .head-actions {
    width: 100%;
  }
  .content-section {
    margin-top: 22px;
  }
}
</style>
