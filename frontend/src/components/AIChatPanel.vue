<template>
  <div class="chat-panel">
    <div class="chat-header">
      <el-icon><ChatDotRound /></el-icon>
      <span class="chat-title">AI 问答</span>
      <span class="chat-sub">{{ title }}</span>
      <span class="chat-note">回答仅基于当前案例内容</span>
    </div>
    <div ref="msgBox" class="chat-body">
      <div v-for="m in messages" :key="m.id" class="msg-row" :class="m.role">
        <div class="msg-bubble">
          <div class="msg-text">{{ m.content }}<span v-if="m.streaming" class="cursor">▍</span></div>
          <div v-if="m.references?.length" class="msg-refs">
            <span class="refs-label">依据</span>
            <el-tag v-for="(ref, i) in m.references" :key="i" size="small" effect="plain">{{ ref.section }}</el-tag>
          </div>
        </div>
      </div>
      <div v-if="answerProgress && answering" class="chat-progress">{{ answerProgress }}</div>
      <div v-if="messages.length === 1" class="suggestions">
        <span class="suggest-label">试试这样问：</span>
        <span v-for="s in suggestions" :key="s" class="suggest-chip" @click="send(s)">{{ s }}</span>
      </div>
    </div>
    <div class="chat-input">
      <el-input
        v-model="question"
        type="textarea"
        :rows="2"
        maxlength="500"
        placeholder="针对当前案例提问，例如：该案例体现了哪些思政元素？"
        :disabled="answering"
        @keyup.enter.exact.prevent="send()"
      />
      <div class="input-btns">
        <el-button v-if="answering" type="danger" plain :icon="CircleClose" @click="stop">停止</el-button>
        <el-button type="primary" :loading="answering" :disabled="answering || !question.trim()" :icon="Promotion" @click="send()">发送</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { nextTick, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { ChatDotRound, CircleClose, Promotion } from '@element-plus/icons-vue'
import { streamAskApi, streamAskRecordApi } from '@/api'

const props = defineProps({
  caseId: { type: String, default: '' },
  recordId: { type: String, default: '' },
  title: { type: String, default: '' },
})

const suggestions = [
  '该案例体现了哪些思政元素？',
  '它在专业教学中有何价值？',
  '案例的实施过程有哪些亮点？',
]

const msgBox = ref(null)
const messages = ref([])
const question = ref('')
const answering = ref(false)
const answerProgress = ref('')
let controller = null
let seq = 0

function greeting() {
  seq += 1
  return {
    id: seq,
    role: 'ai',
    content: `你好，我可以针对「${props.title || '当前案例'}」为你解答问题。你可以问我：这个案例体现了哪些思政元素？它在专业教学中有何价值？`,
    references: [],
    streaming: false,
  }
}

function reset() {
  seq = 0
  messages.value = [greeting()]
  question.value = ''
  answering.value = false
  answerProgress.value = ''
  if (controller) controller.abort()
  controller = null
}

function scrollBottom() {
  nextTick(() => {
    if (msgBox.value) msgBox.value.scrollTop = msgBox.value.scrollHeight
  })
}

async function send(preset) {
  const q = (typeof preset === 'string' ? preset : question.value).trim()
  if (!q || answering.value) return
  question.value = ''
  seq += 1
  messages.value.push({ id: seq, role: 'user', content: q, references: [], streaming: false })
  seq += 1
  const aiMsg = reactive({ id: seq, role: 'ai', content: '', references: [], streaming: true })
  messages.value.push(aiMsg)
  scrollBottom()
  answering.value = true
  answerProgress.value = ''
  controller = new AbortController()
  const currentController = controller
  try {
    const handlers = {
      signal: currentController.signal,
      onEvent(event, data) {
        if (event === 'progress') answerProgress.value = data.message || '正在检索案例内容…'
        else if (event === 'references') aiMsg.references = data.items || []
        else if (event === 'content') {
          aiMsg.content += data.delta || ''
          answerProgress.value = ''
          scrollBottom()
        } else if (event === 'done') {
          aiMsg.streaming = false
          answering.value = false
          answerProgress.value = ''
        }
      },
    }
    if (props.recordId) await streamAskRecordApi(props.recordId, { question: q }, handlers)
    else await streamAskApi(props.caseId, { question: q }, handlers)
  } catch (e) {
    if (e.name === 'AbortError') {
      aiMsg.content += aiMsg.content ? '\n\n（已停止生成，以上内容未完成）' : '（已停止生成）'
    } else {
      const message = e.message || '暂时无法回答，请稍后重试'
      if (!aiMsg.content) aiMsg.content = `暂时无法回答：${message}`
      question.value = q
      ElMessage.error(message)
    }
  } finally {
    aiMsg.streaming = false
    answering.value = false
    answerProgress.value = ''
    controller = null
    scrollBottom()
  }
}

function stop() {
  if (controller) controller.abort()
  answering.value = false
}

watch(
  () => [props.caseId, props.recordId],
  () => reset(),
  { immediate: true },
)
</script>

<style scoped>
.chat-panel {
  border: 1px solid var(--border-color);
  border-radius: 12px;
  overflow: hidden;
  background: var(--bg-card);
  box-shadow: var(--shadow);
}
.chat-header {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 11px 16px;
  background: #f7f2e7;
  border-bottom: 1px solid var(--border-color);
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
  font-family: var(--font-serif);
}
.chat-title {
  font-size: 15px;
}
.chat-sub {
  font-weight: 400;
  color: var(--text-secondary);
  font-size: 12px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  max-width: 42%;
}
.chat-note {
  margin-left: auto;
  font-size: 12px;
  font-weight: 400;
  color: var(--text-secondary);
}
.chat-body {
  height: 360px;
  overflow-y: auto;
  padding: 14px 16px;
  background: var(--bg-card);
}
.msg-row {
  display: flex;
  margin-bottom: 12px;
}
.msg-row.ai {
  justify-content: flex-start;
}
.msg-row.user {
  justify-content: flex-end;
}
.msg-bubble {
  max-width: 80%;
  padding: 9px 13px;
  border-radius: 10px;
  font-size: 14px;
  line-height: 1.75;
}
.msg-row.ai .msg-bubble {
  background: #f3eadb;
  color: var(--text-main);
}
.msg-row.user .msg-bubble {
  background: var(--primary);
  color: #fff;
}
.msg-text {
  white-space: pre-wrap;
  word-break: break-word;
}
.msg-refs {
  margin-top: 8px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.refs-label {
  font-size: 12px;
  color: var(--text-secondary);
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
.chat-progress {
  font-size: 13px;
  color: var(--warning);
  margin-bottom: 10px;
}
.suggestions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}
.suggest-label {
  font-size: 12px;
  color: var(--text-secondary);
}
.suggest-chip {
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  background: #f9e4e1;
  color: var(--primary-dark);
  cursor: pointer;
  transition: all 0.2s;
}
.suggest-chip:hover {
  background: var(--primary);
  color: #fff;
}
.chat-input {
  display: flex;
  gap: 10px;
  padding: 12px;
  border-top: 1px solid var(--border-color);
  background: #faf6ec;
  align-items: flex-end;
}
.input-btns {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex-shrink: 0;
}
</style>
