<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">生成和上传案例</h1>
      <el-button link type="primary" :icon="Tickets" @click="router.push('/ai-records')">我的生成记录</el-button>
    </div>

    <div class="card">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="AI 智能生成" name="ai">
          <div class="ai-layout">
            <div class="config inner-card">
              <el-form label-position="top">
                <el-form-item label="思政方向" required>
                  <el-select v-model="aiForm.ideological_elements" multiple filterable placeholder="请选择思政方向（一级标签）" class="full" :disabled="generating">
                    <el-option v-for="name in level1Names" :key="name" :label="name" :value="name" />
                  </el-select>
                </el-form-item>
                <el-form-item label="适用专业" required>
                  <el-select v-model="aiForm.profession" multiple filterable placeholder="请选择适用专业" class="full" :disabled="generating">
                    <el-option v-for="p in professions" :key="p.id" :label="p.name" :value="p.name" />
                  </el-select>
                </el-form-item>
                <el-form-item label="补充关键词（选填）">
                  <el-select v-model="aiForm.keywords" multiple filterable allow-create default-first-option placeholder="输入关键词后回车添加" class="full" :disabled="generating" />
                </el-form-item>
                <div class="config-actions">
                  <el-button v-if="generating" type="danger" plain :icon="CircleClose" @click="stop">停止生成</el-button>
                  <el-button type="primary" size="large" :icon="MagicStick" :loading="generating" :disabled="generating" @click="generate">
                    {{ generating ? '正在生成…' : '生成案例' }}
                  </el-button>
                </div>
                <p class="muted">AI 将先从已发布案例库中检索参考案例，再生成多篇候选稿并按维度评分择优；生成结果须人工核对修改后保存草稿、提交审核。</p>
              </el-form>
            </div>

            <div class="result-col">
              <div class="inner-card result-card">
                <div class="result-head">
                  <span class="result-title">生成结果</span>
                  <el-tag v-if="done" size="small" type="success" effect="light">生成完成</el-tag>
                </div>

                <div v-if="!content && !generating" class="placeholder">
                  <el-icon :size="46"><DocumentAdd /></el-icon>
                  <p>配置左侧条件后点击「生成案例」，AI 将流式生成思政案例</p>
                </div>
                <div v-else-if="!content && generating" class="placeholder">
                  <el-icon :size="36" class="is-loading"><Loading /></el-icon>
                  <p>{{ progress || '正在生成…' }}</p>
                </div>
                <div v-else class="stream-text">{{ content }}<span v-if="generating" class="cursor">▍</span></div>
                <div v-if="progress && generating && content" class="progress-line">{{ progress }}</div>
                <div v-if="error" class="error-line">{{ error }}</div>

                <div v-if="evaluation" class="eval-section">
                  <div class="eval-head">
                    <span class="ref-title">AI 辅助评价</span>
                    <el-tag size="small" type="warning" effect="light">仅供参考，非审核结论</el-tag>
                  </div>
                  <div class="eval-total">综合得分 <b>{{ evaluation.total }}</b> 分</div>
                  <div class="eval-dims">
                    <div v-for="d in evaluation.dimensions || []" :key="d.name" class="eval-dim">
                      <div class="eval-dim-head">
                        <span>{{ d.name }}</span>
                        <b>{{ d.score }}/10</b>
                      </div>
                      <el-progress :percentage="d.score * 10" :show-text="false" :stroke-width="8" />
                      <div v-if="d.comment" class="eval-comment">{{ d.comment }}</div>
                    </div>
                  </div>
                  <ul v-if="evaluation.suggestions?.length" class="eval-suggest">
                    <li v-for="(s, i) in evaluation.suggestions" :key="i">{{ s }}</li>
                  </ul>
                </div>

                <div v-if="done && !generating" class="result-actions">
                  <el-button :icon="Refresh" @click="generate">重新生成</el-button>
                  <el-button :icon="CopyDocument" @click="copyText">复制文本</el-button>
                  <el-button :icon="Download" @click="exportText">导出文本</el-button>
                  <el-button type="primary" :icon="Document" :loading="saving" @click="saveDraftAndEdit">保存为草稿并编辑</el-button>
                  <el-button type="primary" plain :icon="ChatDotRound" @click="showChat = !showChat">{{ showChat ? '关闭问答' : 'AI 问答' }}</el-button>
                </div>
              </div>

              <AIChatPanel v-if="showChat && recordId" :record-id="recordId" :title="generatedTitle" />

              <div v-if="references.length" class="inner-card ref-section">
                <div class="ref-title">本次生成参考了案例库中的案例</div>
                <div class="ref-list">
                  <div v-for="r in references" :key="r.id" class="ref-card" @click="router.push(`/cases/${r.id}`)">
                    <span class="ref-name clamp-2">{{ r.title }}</span>
                    <span class="ref-id">{{ r.id }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="上传文档解析" name="upload">
          <div class="upload-layout">
            <el-upload
              drag
              :auto-upload="false"
              :show-file-list="false"
              accept=".txt,.doc,.docx,.pdf"
              :on-change="onUploadFile"
              class="uploader"
            >
              <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
              <div class="el-upload__text">将原文文件拖到此处，或 <em>点击选择文件</em></div>
              <template #tip>
                <div class="el-upload__tip">支持 txt / doc / docx / pdf，大小不超过 20MB；解析结果仅用于预填，请核对补全后保存</div>
              </template>
            </el-upload>
            <div v-if="parsing" class="placeholder">
              <el-icon :size="32" class="is-loading"><Loading /></el-icon>
              <p>正在解析文件…</p>
            </div>
            <div v-else-if="parsed" class="parsed-box">
              <div class="parsed-head">
                <span class="result-title">抽取结果（{{ parsedFile }}）</span>
                <div class="parsed-actions">
                  <el-button size="small" @click="resetUpload">重新上传</el-button>
                  <el-button type="primary" size="small" :icon="Document" :loading="savingParsed" @click="saveParsedAndEdit">保存为草稿并编辑</el-button>
                </div>
              </div>
              <el-alert type="info" :closable="false" show-icon title="解析结果仅用于表单预填，保存草稿后请在编辑页核对补全再提交审核。" class="mb-12" />
              <div class="parsed-grid">
                <div class="parsed-row"><span class="lbl">标题</span>{{ parsed.title || '（未识别）' }}</div>
                <div class="parsed-row"><span class="lbl">来源</span>{{ parsed.source || '（未识别）' }}</div>
                <div class="parsed-row"><span class="lbl">发布日期</span>{{ parsed.publish_date || '待核实' }}</div>
                <div class="parsed-row span-2"><span class="lbl">背景摘要</span>{{ parsed.background || '（未识别）' }}</div>
                <div v-if="parsed.process" class="parsed-row span-2"><span class="lbl">过程</span>{{ parsed.process }}</div>
                <div v-if="parsed.result" class="parsed-row span-2"><span class="lbl">结果</span>{{ parsed.result }}</div>
                <div v-if="parsed.teaching_value" class="parsed-row span-2"><span class="lbl">教学价值</span>{{ parsed.teaching_value }}</div>
              </div>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  MagicStick, CircleClose, Refresh, CopyDocument, Download, Document, DocumentAdd, Loading, UploadFilled, Tickets, ChatDotRound,
} from '@element-plus/icons-vue'
import {
  listTagsApi, listProfessionsApi, streamGenerateApi, getAiRecordApi, createCaseApi, parseCaseFileApi,
} from '@/api'
import { CATEGORIES } from '@/api/constants'
import AIChatPanel from '@/components/AIChatPanel.vue'

const route = useRoute()
const router = useRouter()

const activeTab = ref('ai')
const professions = ref([])
const level1Names = ref([])
const allTagNames = ref(new Set())
const professionNames = computed(() => new Set(professions.value.map((p) => p.name)))

const aiForm = reactive({
  ideological_elements: [],
  profession: [],
  keywords: route.query.keyword ? [String(route.query.keyword)] : [],
})
const generating = ref(false)
const done = ref(false)
const progress = ref('')
const content = ref('')
const evaluation = ref(null)
const references = ref([])
const error = ref('')
const recordId = ref('')
const saving = ref(false)
const showChat = ref(false)
const generatedTitle = computed(() => {
  const match = /【案例标题】(.+)/.exec(content.value)
  return match ? match[1].trim() : 'AI 生成案例'
})
let controller = null

const parsing = ref(false)
const parsed = ref(null)
const parsedFile = ref('')
const savingParsed = ref(false)

async function loadDicts() {
  try {
    const [tagData, profData] = await Promise.all([listTagsApi(), listProfessionsApi()])
    professions.value = profData.items
    const tree = tagData.items
    level1Names.value = tree.map((t) => t.name)
    const second = tree.flatMap((t) => (t.children || []).map((c) => c.name))
    allTagNames.value = new Set([...level1Names.value, ...second])
  } catch {
    // 字典加载失败不阻断页面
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
  generating.value = true
  done.value = false
  progress.value = ''
  content.value = ''
  evaluation.value = null
  references.value = []
  error.value = ''
  recordId.value = ''
  showChat.value = false
  controller = new AbortController()
  try {
    await streamGenerateApi(
      {
        ideological_elements: aiForm.ideological_elements,
        profession: aiForm.profession,
        keywords: aiForm.keywords,
      },
      {
        signal: controller.signal,
        onEvent(event, data) {
          if (event === 'progress') progress.value = data.message || '正在处理…'
          else if (event === 'references') references.value = data.items || []
          else if (event === 'content') {
            content.value += data.delta || ''
            progress.value = ''
          } else if (event === 'evaluation') evaluation.value = data
          else if (event === 'done') {
            recordId.value = data.record_id || ''
            done.value = true
            generating.value = false
            progress.value = ''
          }
        },
      },
    )
  } catch (e) {
    if (e.name === 'AbortError') error.value = '已停止生成（已输出内容保留，可复制）'
    else error.value = e.message || 'AI 服务暂不可用，请稍后重试'
  } finally {
    generating.value = false
  }
}

function stop() {
  if (controller) controller.abort()
  generating.value = false
}

async function copyText() {
  try {
    await navigator.clipboard.writeText(content.value)
    ElMessage.success('已复制文本')
  } catch {
    ElMessage.warning('复制失败，请手动选择文本复制')
  }
}

function exportText() {
  const blob = new Blob([content.value], { type: 'text/plain;charset=utf-8' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = `AI生成案例_${Date.now()}.txt`
  link.click()
  URL.revokeObjectURL(link.href)
}

function buildPayloadFromData(data) {
  const professionsList = (data.profession || []).filter((name) => professionNames.value.has(name))
  const tags = (data.ideological_elements || []).filter((name) => allTagNames.value.has(name))
  return {
    title: data.title || '',
    category: CATEGORIES.includes(data.category) ? data.category : '',
    source: data.source || 'AI 辅助生成',
    source_url: data.source_url || '',
    publish_date: data.publish_date || '',
    background: data.background || '',
    process: data.process || '',
    result: data.result || '',
    teaching_value: data.teaching_value || '',
    keywords: data.keywords?.length ? data.keywords : [...aiForm.keywords],
    professional_knowledge: data.professional_knowledge || [],
    profession: professionsList.length ? professionsList : [...aiForm.profession],
    ideological_elements: tags.length ? tags : [...aiForm.ideological_elements],
    content: data.content || '',
  }
}

async function saveDraftAndEdit() {
  if (!recordId.value) {
    ElMessage.warning('请等待生成完成后保存')
    return
  }
  saving.value = true
  try {
    const record = await getAiRecordApi(recordId.value)
    const data = record.result?.data || {}
    if (!data.title && !data.background) {
      ElMessage.warning('该记录没有可保存的结构化内容，请重新生成')
      return
    }
    const payload = buildPayloadFromData(data)
    payload.record_id = recordId.value
    const res = await createCaseApi(payload)
    ElMessage.success('已保存为草稿，请核对修改后提交审核')
    router.push(`/teacher/cases/${res.id}/edit`)
  } catch {
    // 拦截器提示
  } finally {
    saving.value = false
  }
}

async function onUploadFile(uploadFile) {
  const raw = uploadFile.raw
  if (!raw) return
  const ext = (raw.name.split('.').pop() || '').toLowerCase()
  if (!['txt', 'doc', 'docx', 'pdf'].includes(ext)) {
    ElMessage.warning('仅支持 txt / doc / docx / pdf 文件')
    return
  }
  if (raw.size > 20 * 1024 * 1024) {
    ElMessage.warning('文件大小不能超过 20MB')
    return
  }
  parsing.value = true
  parsed.value = null
  try {
    parsed.value = await parseCaseFileApi(raw)
    parsedFile.value = raw.name
    ElMessage.success('解析完成，请核对抽取结果')
  } catch {
    parsed.value = null
  } finally {
    parsing.value = false
  }
}

function resetUpload() {
  parsed.value = null
  parsedFile.value = ''
}

async function saveParsedAndEdit() {
  if (!parsed.value) return
  savingParsed.value = true
  try {
    const d = parsed.value
    const payload = {
      title: d.title || '',
      category: CATEGORIES.includes(d.category) ? d.category : '',
      source: d.source || '',
      source_url: d.source_url || '',
      publish_date: d.publish_date || '',
      background: d.background || '',
      process: d.process || '',
      result: d.result || '',
      teaching_value: d.teaching_value || '',
      keywords: d.keywords || [],
      professional_knowledge: d.professional_knowledge || [],
      profession: (d.profession || []).filter((name) => professionNames.value.has(name)),
      ideological_elements: (d.ideological_elements || []).filter((name) => allTagNames.value.has(name)),
      content: d.content || '',
    }
    const res = await createCaseApi(payload)
    ElMessage.success('已保存为草稿，请核对补全后提交审核')
    router.push(`/teacher/cases/${res.id}/edit`)
  } catch {
    // 拦截器提示
  } finally {
    savingParsed.value = false
  }
}

onMounted(loadDicts)
</script>

<style scoped>
.ai-layout {
  display: grid;
  grid-template-columns: 320px minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}
.inner-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius);
  padding: 18px;
}
.config-actions {
  display: flex;
  gap: 8px;
  margin-top: 6px;
}
.config-actions .el-button--primary {
  flex: 1;
}
.muted {
  margin-top: 12px;
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.7;
}
.result-col {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}
.result-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.result-title {
  font-size: 16px;
  font-weight: 600;
  font-family: var(--font-serif);
  color: var(--text-main);
}
.placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 220px;
  color: var(--text-secondary);
  text-align: center;
}
.placeholder p {
  margin: 0;
  font-size: 14px;
  line-height: 1.7;
}
.stream-text {
  white-space: pre-wrap;
  line-height: 1.9;
  font-size: 15px;
  color: var(--text-regular);
  background: #faf6ec;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 16px;
  max-height: 460px;
  overflow: auto;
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
.progress-line {
  margin-top: 10px;
  font-size: 13px;
  color: var(--warning);
}
.error-line {
  margin-top: 10px;
  font-size: 13px;
  color: var(--danger);
}
.eval-section {
  margin-top: 16px;
  padding: 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: #fffdf8;
}
.eval-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.ref-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
}
.eval-total {
  font-size: 14px;
  margin-bottom: 10px;
}
.eval-total b {
  font-size: 22px;
  color: var(--primary);
}
.eval-dims {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px 18px;
}
.eval-dim-head {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  margin-bottom: 4px;
}
.eval-comment {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-secondary);
}
.eval-suggest {
  margin: 10px 0 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-regular);
}
.result-actions {
  margin-top: 16px;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.ref-list {
  margin-top: 10px;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}
.ref-card {
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 10px 12px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 6px;
  transition: all 0.2s;
}
.ref-card:hover {
  border-color: var(--primary);
  background: #faf6ec;
}
.ref-name {
  font-size: 13px;
  color: var(--text-main);
  font-weight: 600;
  line-height: 1.5;
}
.ref-id {
  font-size: 12px;
  color: var(--text-secondary);
}
.upload-layout {
  max-width: 820px;
}
.uploader {
  width: 100%;
}
.parsed-box {
  margin-top: 18px;
}
.parsed-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.parsed-actions {
  display: flex;
  gap: 8px;
}
.parsed-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px 20px;
  font-size: 13px;
  line-height: 1.7;
  padding: 14px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: #faf6ec;
}
.parsed-row {
  min-width: 0;
  word-break: break-all;
}
.span-2 {
  grid-column: span 2;
}
.lbl {
  display: inline-block;
  width: 70px;
  color: var(--text-secondary);
}
.mb-12 {
  margin-bottom: 12px;
}
@media (max-width: 1000px) {
  .ai-layout {
    grid-template-columns: 1fr;
  }
  .eval-dims,
  .ref-list,
  .parsed-grid {
    grid-template-columns: 1fr;
  }
  .span-2 {
    grid-column: span 1;
  }
}
</style>
