<template>
  <div class="page">
    <div class="top-line">
      <el-button link :icon="ArrowLeft" @click="router.push('/teacher')">返回教师工作区</el-button>
    </div>

    <div class="page-header">
      <div class="title-wrap">
        <h1 class="page-title">{{ isNew ? '新建案例' : `编辑案例 ${currentId}` }}</h1>
        <el-tag v-if="!isNew && caseStatus" :type="STATUS_TYPES[caseStatus]">{{ STATUS_LABELS[caseStatus] }}</el-tag>
      </div>
      <div class="head-actions">
        <el-upload
          v-if="editable"
          :show-file-list="false"
          :http-request="handleUpload"
          :before-upload="beforeUpload"
          accept=".txt,.doc,.docx,.pdf"
        >
          <el-button :icon="Upload" :loading="parsing">上传原文解析预填</el-button>
        </el-upload>
        <el-button v-if="editable" :loading="saving" @click="saveDraft()">保存草稿</el-button>
        <el-button v-if="editable" type="primary" :loading="submitting" :icon="Check" @click="submit">提交审核</el-button>
      </div>
    </div>

    <el-alert
      v-if="readonly"
      class="mb-16"
      type="warning"
      :closable="false"
      show-icon
      :title="readonlyTitle"
    >
      <template #default>
        <div class="readonly-actions">
          <el-button v-if="['published', 'offline'].includes(caseStatus)" size="small" type="primary" :loading="revising" @click="handleRevise">发起修订</el-button>
          <el-button size="small" @click="router.push(`/cases/${currentId}`)">查看案例详情</el-button>
        </div>
      </template>
    </el-alert>

    <div class="edit-layout" :class="{ 'with-ai': showAi }">
      <div class="card form-card" v-loading="loading">
        <el-form :model="form" label-position="top" :disabled="readonly">
          <h3 class="group-title">基本信息</h3>
          <div class="grid-2">
            <el-form-item label="案例标题" required>
              <el-input v-model="form.title" maxlength="200" placeholder="填写案例标题" />
            </el-form-item>
            <el-form-item label="内容分类" required>
              <el-select v-model="form.category" placeholder="请选择内容分类" class="full">
                <el-option v-for="cat in CATEGORIES" :key="cat" :label="cat" :value="cat" />
              </el-select>
            </el-form-item>
            <el-form-item label="来源" required>
              <el-input v-model="form.source" placeholder="发布单位、网站或作者" />
            </el-form-item>
            <el-form-item label="原文链接" required>
              <el-input v-model="form.source_url" placeholder="https://..." />
            </el-form-item>
            <el-form-item label="原文发布日期">
              <el-date-picker v-model="form.publish_date" type="date" value-format="YYYYMMDD" format="YYYY-MM-DD" placeholder="待核实" class="full" />
            </el-form-item>
            <el-form-item label="采集/录入日期">
              <el-date-picker v-model="form.collect_date" type="date" value-format="YYYYMMDD" format="YYYY-MM-DD" placeholder="默认当天" class="full" />
            </el-form-item>
          </div>

          <h3 class="group-title">正文摘要</h3>
          <el-form-item label="案例背景" required>
            <el-input v-model="form.background" type="textarea" :rows="3" placeholder="背景精简概括，以原文事实为依据" />
          </el-form-item>
          <el-form-item label="案例过程" required>
            <el-input v-model="form.process" type="textarea" :rows="5" placeholder="实施过程精简概括，专业性强可适当展开" />
          </el-form-item>
          <el-form-item label="案例结果" required>
            <el-input v-model="form.result" type="textarea" :rows="2" placeholder="成果/效果精简概括" />
          </el-form-item>

          <h3 class="group-title">教学信息</h3>
          <el-form-item label="教学应用价值" required>
            <el-input v-model="form.teaching_value" type="textarea" :rows="4" placeholder="案例的教学应用价值" />
          </el-form-item>

          <h3 class="group-title">专业与标签</h3>
          <div class="grid-2">
            <el-form-item label="适用专业" required>
              <el-select v-model="form.profession" multiple filterable placeholder="至少选择一个专业" class="full">
                <el-option v-for="p in professions" :key="p.id" :label="p.name" :value="p.name" />
              </el-select>
            </el-form-item>
            <el-form-item label="思政标签" required>
              <el-select v-model="form.ideological_elements" multiple filterable placeholder="至少选择一个思政标签" class="full">
                <el-option-group label="一级标签">
                  <el-option v-for="t in level1Tags" :key="t.id" :label="t.name" :value="t.name" />
                </el-option-group>
                <el-option-group v-if="level2Tags.length" label="二级标签">
                  <el-option v-for="t in level2Tags" :key="t.id" :label="t.name" :value="t.name" />
                </el-option-group>
              </el-select>
            </el-form-item>
            <el-form-item label="关键词" required>
              <el-select v-model="form.keywords" multiple filterable allow-create default-first-option placeholder="输入后回车添加，建议 3~8 个" class="full" />
            </el-form-item>
            <el-form-item label="专业知识点" required>
              <el-select v-model="form.professional_knowledge" multiple filterable allow-create default-first-option placeholder="具体专业知识点，输入后回车添加" class="full" />
            </el-form-item>
          </div>

          <h3 class="group-title">原文附件</h3>
          <el-form-item label="原文文件地址（content）">
            <el-input v-model="form.content" placeholder="原文 PDF/Word 访问链接，审核通过前须补齐" />
          </el-form-item>
        </el-form>
      </div>

      <div v-if="showAi" class="card ai-panel">
        <div class="ai-head">
          <h3 class="group-title ai-title"><el-icon><MagicStick /></el-icon> AI 辅助生成</h3>
          <el-tag size="small" type="danger" effect="plain">生成结果仅供参考，须人工核对</el-tag>
        </div>

        <el-form label-position="top">
          <el-form-item label="思政方向（必选，一级标签）">
            <el-select v-model="aiForm.ideological_elements" multiple filterable placeholder="选择思政方向" class="full" :disabled="aiRunning">
              <el-option v-for="name in level1Names" :key="name" :label="name" :value="name" />
            </el-select>
          </el-form-item>
          <el-form-item label="适用专业（必选）">
            <el-select v-model="aiForm.profession" multiple filterable placeholder="选择适用专业" class="full" :disabled="aiRunning">
              <el-option v-for="p in professions" :key="p.id" :label="p.name" :value="p.name" />
            </el-select>
          </el-form-item>
          <el-form-item label="补充关键词（可选）">
            <el-select v-model="aiForm.keywords" multiple filterable allow-create default-first-option placeholder="输入后回车添加" class="full" :disabled="aiRunning" />
          </el-form-item>
          <div class="ai-actions">
            <el-button v-if="aiRunning" type="danger" plain :icon="CircleClose" @click="stopAi">停止生成</el-button>
            <el-button type="primary" :loading="aiRunning" :icon="MagicStick" @click="generate">开始生成</el-button>
          </div>
        </el-form>

        <div v-if="aiProgress" class="ai-progress">{{ aiProgress }}</div>
        <div v-if="aiError" class="ai-error">{{ aiError }}</div>

        <div v-if="aiReferences.length" class="ai-block">
          <div class="ai-block-title">参考案例</div>
          <div v-for="ref in aiReferences" :key="ref.id" class="ai-ref">
            <a class="link" @click.prevent="router.push(`/cases/${ref.id}`)">{{ ref.id }} {{ ref.title }}</a>
          </div>
        </div>

        <div v-if="aiContent" class="ai-block">
          <div class="ai-block-title">生成结果（最优稿）</div>
          <pre class="ai-content">{{ aiContent }}</pre>
        </div>

        <div v-if="aiEvaluation" class="ai-block">
          <div class="ai-block-title">
            辅助评价
            <span class="ai-score">综合 {{ aiEvaluation.total }} 分</span>
          </div>
          <div v-for="dim in aiEvaluation.dimensions || []" :key="dim.name" class="dim-item">
            <div class="dim-head">
              <span>{{ dim.name }}</span>
              <b>{{ dim.score }}/10</b>
            </div>
            <el-progress :percentage="dim.score * 10" :show-text="false" :stroke-width="6" />
            <div v-if="dim.comment" class="dim-comment">{{ dim.comment }}</div>
          </div>
          <ul v-if="aiEvaluation.suggestions?.length" class="suggestions">
            <li v-for="(s, idx) in aiEvaluation.suggestions" :key="idx">{{ s }}</li>
          </ul>
        </div>

        <div v-if="aiContent && !aiRunning" class="ai-footer">
          <el-button size="small" :icon="Refresh" @click="generate">重新生成</el-button>
          <el-button size="small" :icon="CopyDocument" @click="copyContent">复制正文</el-button>
          <el-button size="small" :icon="Download" @click="exportAiText">导出文本</el-button>
          <el-button size="small" type="primary" :icon="DocumentAdd" :disabled="!aiRecordId" :loading="filling" @click="insertToForm">填入表单</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowLeft, Upload, Check, MagicStick, CircleClose, Refresh, CopyDocument, DocumentAdd, Download,
} from '@element-plus/icons-vue'
import {
  getCaseApi, createCaseApi, patchCaseApi, submitCaseApi, reviseCaseApi,
  listTagsApi, listProfessionsApi, parseCaseFileApi, getAiRecordApi,
} from '@/api'
import { streamGenerateApi } from '@/api'
import { CATEGORIES, STATUS_LABELS, STATUS_TYPES } from '@/api/constants'
import { useUserStore } from '@/stores/user'
import { useWorkbenchStore } from '@/stores/workbench'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const workbench = useWorkbenchStore()

const currentId = ref(route.params.id || '')
const isNew = computed(() => !currentId.value)
const caseStatus = ref('')
const loading = ref(false)
const saving = ref(false)
const submitting = ref(false)
const revising = ref(false)
const parsing = ref(false)

const form = reactive({
  title: '', category: '', source: '', source_url: '', publish_date: '', collect_date: '',
  background: '', process: '', result: '', teaching_value: '',
  keywords: [], professional_knowledge: [], profession: [], ideological_elements: [], content: '',
})

const professions = ref([])
const tagsTree = ref([])
const level1Tags = computed(() => tagsTree.value.filter((t) => t.level === 1))
const level2Tags = computed(() => tagsTree.value.flatMap((t) => t.children || []))
const level1Names = computed(() => level1Tags.value.map((t) => t.name))
const allTagNames = computed(() => new Set([...level1Names.value, ...level2Tags.value.map((t) => t.name)]))
const professionNames = computed(() => new Set(professions.value.map((p) => p.name)))

const editable = computed(() => isNew.value || ['draft', 'needs_supplement'].includes(caseStatus.value))
const readonly = computed(() => !isNew.value && !editable.value)
const readonlyTitle = computed(() => {
  if (caseStatus.value === 'pending') return '案例正在审核中，不可编辑'
  if (caseStatus.value === 'rejected') return '已驳回的案例不可编辑，请返回工作区删除后重新发起'
  if (caseStatus.value === 'published') return '已发布案例不可直接编辑，请先发起修订'
  if (caseStatus.value === 'offline') return '已下线案例不可直接编辑，请先发起修订'
  return '当前状态不可编辑'
})

const aiOpen = ref(route.query.ai === '1')
const showAi = computed(() => userStore.canAI)
const aiForm = reactive({
  ideological_elements: [],
  profession: [],
  keywords: route.query.keyword ? [String(route.query.keyword)] : [],
})
const aiRunning = ref(false)
const aiProgress = ref('')
const aiContent = ref('')
const aiEvaluation = ref(null)
const aiReferences = ref([])
const aiError = ref('')
const aiRecordId = ref('')
const filling = ref(false)
let aiController = null

function fillForm(data) {
  for (const key of ['title', 'category', 'source', 'source_url', 'background', 'process', 'result', 'teaching_value', 'content']) {
    if (data[key] !== undefined && data[key] !== null) form[key] = data[key]
  }
  form.publish_date = data.publish_date || ''
  form.collect_date = data.collect_date || ''
  form.keywords = [...(data.keywords || [])]
  form.professional_knowledge = [...(data.professional_knowledge || [])]
  form.profession = [...(data.profession || [])]
  form.ideological_elements = [...(data.ideological_elements || [])]
}

function buildPayload() {
  return {
    title: form.title,
    category: form.category,
    source: form.source,
    source_url: form.source_url,
    publish_date: form.publish_date || '',
    collect_date: form.collect_date || '',
    background: form.background,
    process: form.process,
    result: form.result,
    teaching_value: form.teaching_value,
    keywords: form.keywords,
    professional_knowledge: form.professional_knowledge,
    profession: form.profession,
    ideological_elements: form.ideological_elements,
    content: form.content,
  }
}

const snapshot = ref('')

function markSaved() {
  snapshot.value = JSON.stringify(buildPayload())
}

const isDirty = computed(() => editable.value && snapshot.value !== '' && JSON.stringify(buildPayload()) !== snapshot.value)

onBeforeRouteLeave(() => {
  if (!isDirty.value) return true
  return window.confirm('当前有未保存的修改，确定离开吗？')
})

function beforeUnload(event) {
  if (!isDirty.value) return
  event.preventDefault()
  event.returnValue = ''
}

async function loadDicts() {
  try {
    const [tagData, profData] = await Promise.all([listTagsApi(), listProfessionsApi()])
    tagsTree.value = tagData.items
    professions.value = profData.items
  } catch {
  }
}

async function loadCase() {
  if (isNew.value) return
  loading.value = true
  try {
    const data = await getCaseApi(currentId.value)
    caseStatus.value = data.review_status
    fillForm(data)
    markSaved()
    if (data.review_status === 'published' || data.review_status === 'offline') aiOpen.value = true
  } catch (e) {
    if (e.code === 3000) {
      ElMessage.error('案例不存在或无权访问')
      router.replace('/teacher')
    }
  } finally {
    loading.value = false
  }
}

async function saveDraft(options = {}) {
  if (!editable.value) {
    ElMessage.warning('当前状态不可编辑')
    return null
  }
  saving.value = true
  try {
    const payload = buildPayload()
    if (options.recordId) payload.record_id = options.recordId
    if (isNew.value) {
      const data = await createCaseApi(payload)
      currentId.value = data.id
      caseStatus.value = data.review_status
      markSaved()
      router.replace(`/teacher/cases/${data.id}/edit`)
      if (!options.silent) ElMessage.success('草稿已保存')
      workbench.refresh()
      return data.id
    }
    await patchCaseApi(currentId.value, payload)
    markSaved()
    if (!options.silent) ElMessage.success('草稿已保存')
    return currentId.value
  } catch {
    return null
  } finally {
    saving.value = false
  }
}

async function submit() {
  submitting.value = true
  try {
    const id = await saveDraft({ silent: true })
    if (!id) return
    const data = await submitCaseApi(id)
    if (data.review_status === 'published') ElMessage.success('提交成功，已直接发布')
    else ElMessage.success('已提交审核，请等待管理员审核')
    caseStatus.value = data.review_status
    workbench.refresh()
  } catch (e) {
    if (e.code === 4001) {
      caseStatus.value = e.data?.review_status || 'needs_supplement'
    } else if (e.code === 5000) {
    }
    workbench.refresh()
  } finally {
    submitting.value = false
  }
}

async function handleRevise() {
  revising.value = true
  try {
    await reviseCaseApi(currentId.value)
    ElMessage.success('已生成修订草稿')
    caseStatus.value = 'draft'
    await loadCase()
  } catch {
  } finally {
    revising.value = false
  }
}

function beforeUpload(file) {
  const ext = (file.name.split('.').pop() || '').toLowerCase()
  if (!['txt', 'doc', 'docx', 'pdf'].includes(ext)) {
    ElMessage.warning('仅支持 txt / doc / docx / pdf 文件')
    return false
  }
  if (file.size > 20 * 1024 * 1024) {
    ElMessage.warning('文件大小不能超过 20MB')
    return false
  }
  return true
}

async function handleUpload({ file }) {
  parsing.value = true
  try {
    const data = await parseCaseFileApi(file)
    let filled = 0
    for (const key of ['title', 'source', 'background', 'process', 'result', 'teaching_value']) {
      if (data[key]) {
        form[key] = data[key]
        filled += 1
      }
    }
    if (data.publish_date) form.publish_date = String(data.publish_date)
    if (Array.isArray(data.keywords) && data.keywords.length) form.keywords = data.keywords
    if (Array.isArray(data.professional_knowledge) && data.professional_knowledge.length) form.professional_knowledge = data.professional_knowledge
    if (Array.isArray(data.profession) && data.profession.length) {
      form.profession = data.profession.filter((name) => professionNames.value.has(name))
    }
    if (Array.isArray(data.ideological_elements) && data.ideological_elements.length) {
      form.ideological_elements = data.ideological_elements.filter((name) => allTagNames.value.has(name))
    }
    ElMessage.success(filled > 0 ? '已抽取候选字段，请核对补全后保存' : '未能抽取到有效字段，请手工填写')
  } catch {
  } finally {
    parsing.value = false
  }
}

async function generate() {
  if (!aiForm.ideological_elements.length) {
    ElMessage.warning('请选择思政方向')
    return
  }
  if (!aiForm.profession.length) {
    ElMessage.warning('请选择适用专业')
    return
  }
  aiOpen.value = true
  aiRunning.value = true
  aiProgress.value = ''
  aiContent.value = ''
  aiEvaluation.value = null
  aiReferences.value = []
  aiError.value = ''
  aiRecordId.value = ''
  aiController = new AbortController()
  try {
    await streamGenerateApi(
      {
        ideological_elements: aiForm.ideological_elements,
        profession: aiForm.profession,
        keywords: aiForm.keywords,
      },
      {
        signal: aiController.signal,
        onEvent(event, data) {
          if (event === 'progress') aiProgress.value = data.message || '正在处理…'
          else if (event === 'references') aiReferences.value = data.items || []
          else if (event === 'content') {
            aiContent.value += data.delta || ''
            aiProgress.value = ''
          } else if (event === 'evaluation') aiEvaluation.value = data
          else if (event === 'done') {
            aiRecordId.value = data.record_id || ''
            aiRunning.value = false
            aiProgress.value = ''
          }
        },
      },
    )
  } catch (e) {
    if (e.name === 'AbortError') aiError.value = '已停止生成（已输出内容保留，可复制）'
    else aiError.value = e.message || 'AI 服务暂不可用，请稍后重试'
  } finally {
    aiRunning.value = false
  }
}

function stopAi() {
  if (aiController) aiController.abort()
  aiRunning.value = false
}

async function copyContent() {
  try {
    await navigator.clipboard.writeText(aiContent.value)
    ElMessage.success('已复制正文')
  } catch {
    ElMessage.warning('复制失败，请手动选择文本复制')
  }
}

function exportAiText() {
  const blob = new Blob([aiContent.value], { type: 'text/plain;charset=utf-8' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = `AI生成案例_${Date.now()}.txt`
  link.click()
  URL.revokeObjectURL(link.href)
}

async function insertToForm() {
  if (!aiRecordId.value) {
    ElMessage.warning('请等待生成完成后填入')
    return
  }
  filling.value = true
  try {
    const record = await getAiRecordApi(aiRecordId.value)
    const data = record.result?.data || {}
    if (!data.title && !data.background) {
      ElMessage.warning('该记录没有可填入的结构化字段')
      return
    }
    const professionsFiltered = (data.profession || []).filter((name) => professionNames.value.has(name))
    const tagsFiltered = (data.ideological_elements || []).filter((name) => allTagNames.value.has(name))
    form.title = data.title || form.title
    form.category = CATEGORIES.includes(data.category) ? data.category : form.category || '行业案例'
    form.source = data.source || form.source
    form.source_url = data.source_url || form.source_url
    if (data.publish_date) form.publish_date = String(data.publish_date)
    form.background = data.background || form.background
    form.process = data.process || form.process
    form.result = data.result || form.result
    form.teaching_value = data.teaching_value || form.teaching_value
    form.keywords = data.keywords?.length ? [...data.keywords] : form.keywords
    form.professional_knowledge = data.professional_knowledge?.length ? [...data.professional_knowledge] : form.professional_knowledge
    if (professionsFiltered.length) form.profession = professionsFiltered
    else if (aiForm.profession.length) form.profession = [...aiForm.profession]
    if (tagsFiltered.length) form.ideological_elements = tagsFiltered
    else if (aiForm.ideological_elements.length) form.ideological_elements = [...aiForm.ideological_elements]
    if (data.content) form.content = data.content
    ElMessage.success('已填入表单，请核对修改后保存为草稿')
  } catch {
  } finally {
    filling.value = false
  }
}

onMounted(async () => {
  window.addEventListener('beforeunload', beforeUnload)
  await loadDicts()
  if (isNew.value) {
    if (route.query.ai === '1' && !aiForm.ideological_elements.length) aiOpen.value = true
    markSaved()
    if (route.query.ai === '1') {
      requestAnimationFrame(() => {
        document.querySelector('.ai-panel')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      })
    }
  } else {
    await loadCase()
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', beforeUnload)
})
</script>

<style scoped>
.top-line {
  margin-bottom: 8px;
}
.title-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
}
.head-actions {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}
.readonly-actions {
  margin-top: 6px;
  display: flex;
  gap: 8px;
}
.edit-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 16px;
  align-items: start;
}
.edit-layout.with-ai {
  grid-template-columns: minmax(0, 1fr) 400px;
}
.form-card {
  padding: 24px 28px;
}
.group-title {
  font-size: 16px;
  font-family: var(--font-serif);
  margin: 6px 0 14px;
  padding-left: 10px;
  border-left: 3px solid var(--primary);
}
.group-title:not(:first-child) {
  margin-top: 22px;
}
.grid-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 18px;
}
.full {
  width: 100%;
}
.ai-panel {
  padding: 20px;
  position: sticky;
  top: 80px;
  max-height: calc(100vh - 100px);
  overflow: auto;
}
.ai-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}
.ai-title {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 6px;
}
.ai-actions {
  display: flex;
  gap: 8px;
  margin-top: 4px;
}
.ai-progress {
  margin-top: 12px;
  font-size: 13px;
  color: var(--warning);
}
.ai-error {
  margin-top: 12px;
  font-size: 13px;
  color: var(--danger);
  line-height: 1.6;
}
.ai-block {
  margin-top: 16px;
}
.ai-block-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
  margin-bottom: 8px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.ai-score {
  color: var(--primary);
}
.ai-ref {
  font-size: 13px;
  line-height: 1.8;
}
.link {
  color: var(--primary);
  cursor: pointer;
}
.link:hover {
  text-decoration: underline;
}
.ai-content {
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.8;
  background: #faf6ec;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 12px;
  margin: 0;
  max-height: 360px;
  overflow: auto;
}
.dim-item {
  margin-bottom: 10px;
}
.dim-head {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  margin-bottom: 4px;
}
.dim-comment {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 4px;
}
.suggestions {
  margin: 8px 0 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-regular);
}
.ai-footer {
  margin-top: 16px;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
@media (max-width: 1100px) {
  .edit-layout.with-ai {
    grid-template-columns: 1fr;
  }
  .ai-panel {
    position: static;
    max-height: none;
  }
  .grid-2 {
    grid-template-columns: 1fr;
  }
}
</style>
