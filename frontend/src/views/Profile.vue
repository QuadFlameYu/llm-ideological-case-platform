<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">个人中心</h1>
    </div>

    <el-alert
      v-if="userStore.mustChangePassword"
      class="mb-16"
      type="warning"
      :closable="false"
      show-icon
      title="当前为临时密码"
      description="请先修改初始密码，修改后需要使用新密码重新登录。"
    />

    <div class="card">
      <el-tabs v-model="activeTab" @tab-change="onTabChange">
        <el-tab-pane label="个人资料" name="profile">
          <div class="info-list">
            <div class="info-row"><span>用户名</span><b>{{ userStore.userInfo?.username }}</b></div>
            <div class="info-row"><span>角色</span><el-tag size="small" :type="ROLE_TYPES[userStore.role]">{{ ROLE_LABELS[userStore.role] }}</el-tag></div>
            <div class="info-row"><span>账号状态</span><el-tag size="small" :type="userStore.userInfo?.status === 'active' ? 'success' : 'danger'">{{ ACCOUNT_STATUS_LABELS[userStore.userInfo?.status] }}</el-tag></div>
            <div class="info-row"><span>注册时间</span><span>{{ formatTime(userStore.userInfo?.created_at) }}</span></div>
          </div>
          <el-divider />
          <el-form :model="profileForm" label-width="90px" class="narrow-form">
            <el-form-item label="昵称">
              <el-input v-model="profileForm.nickname" maxlength="64" show-word-limit placeholder="请输入昵称" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="savingProfile" @click="saveProfile">保存修改</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <el-tab-pane label="修改密码" name="password">
          <el-form ref="pwdFormRef" :model="pwdForm" :rules="pwdRules" label-width="110px" class="narrow-form">
            <el-form-item label="原密码" prop="old_password">
              <el-input v-model="pwdForm.old_password" type="password" show-password placeholder="请输入原密码" />
            </el-form-item>
            <el-form-item label="新密码" prop="new_password">
              <el-input v-model="pwdForm.new_password" type="password" show-password :placeholder="PASSWORD_HINT" />
            </el-form-item>
            <el-form-item label="确认新密码" prop="confirm">
              <el-input v-model="pwdForm.confirm" type="password" show-password placeholder="请再次输入新密码" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="savingPwd" @click="savePassword">确认修改</el-button>
            </el-form-item>
          </el-form>
          <p class="muted">{{ PASSWORD_HINT }}；修改成功后需要重新登录。</p>
        </el-tab-pane>

        <el-tab-pane label="我的收藏" name="favorites">
          <div v-loading="loadingFavorites">
            <div v-if="favorites.length === 0 && !loadingFavorites" class="empty-block muted">暂无收藏的案例</div>
            <div v-for="fav in favorites" :key="fav.id" class="list-row" @click="router.push(`/cases/${fav.id}`)">
              <div class="row-main">
                <div class="row-title">
                  {{ fav.title || '（未命名案例）' }}
                  <el-tag v-if="fav.review_status === 'offline'" size="small" type="info" class="ml-8">已下线</el-tag>
                </div>
                <div class="row-meta">
                  <span>{{ fav.category || '未分类' }}</span>
                  <span>{{ (fav.profession || []).slice(0, 2).join('、') }}</span>
                  <span>收藏于 {{ formatTime(fav.favorited_at) }}</span>
                </div>
              </div>
              <el-icon><ArrowRight /></el-icon>
            </div>
            <div v-if="favTotal > pageSize" class="pagination">
              <el-pagination background layout="prev, pager, next" :total="favTotal" :page-size="pageSize" :current-page="favPage" @current-change="onFavPage" />
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="问答记录" name="asks">
          <div v-loading="loadingAsks">
            <div v-if="asks.length === 0 && !loadingAsks" class="empty-block muted">暂无问答记录</div>
            <div v-for="rec in asks" :key="rec.id" class="qa-item">
              <div class="qa-head">
                <el-tag size="small" type="danger" effect="plain">问</el-tag>
                <span class="qa-question">{{ rec.question }}</span>
                <span class="qa-time">{{ formatTime(rec.created_at) }}</span>
              </div>
              <div class="qa-answer">{{ rec.answer }}</div>
              <div class="qa-foot">
                <span class="muted">案例：</span>
                <a v-if="rec.case_id" class="link" @click.prevent="router.push(`/cases/${rec.case_id}`)">{{ rec.case_title || rec.case_id }}</a>
                <span v-else class="muted">{{ rec.case_title || '—' }}</span>
              </div>
            </div>
            <div v-if="askTotal > pageSize" class="pagination">
              <el-pagination background layout="prev, pager, next" :total="askTotal" :page-size="pageSize" :current-page="askPage" @current-change="onAskPage" />
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane v-if="userStore.canAI" label="生成记录" name="records">
          <div v-loading="loadingRecords">
            <div v-if="records.length === 0 && !loadingRecords" class="empty-block muted">暂无生成记录</div>
            <div v-for="rec in records" :key="rec.id" class="list-row">
              <div class="row-main">
                <div class="row-title">
                  {{ (rec.ideological_elements || []).join('、') }} · {{ (rec.profession || []).join('、') }}
                  <el-tag size="small" :type="rec.status === 'saved' ? 'success' : 'info'" class="ml-8">{{ rec.status === 'saved' ? '已另存为草稿' : '仅生成' }}</el-tag>
                </div>
                <div class="row-meta">
                  <span v-if="rec.total_score != null">综合评分：{{ rec.total_score }}</span>
                  <span v-if="rec.keywords?.length">关键词：{{ rec.keywords.join('、') }}</span>
                  <span>{{ formatTime(rec.created_at) }}</span>
                </div>
              </div>
              <div class="row-actions">
                <el-button size="small" @click="viewRecord(rec.id)">查看</el-button>
                <el-button size="small" type="danger" plain @click="removeRecord(rec.id)">删除</el-button>
              </div>
            </div>
            <div v-if="recordTotal > pageSize" class="pagination">
              <el-pagination background layout="prev, pager, next" :total="recordTotal" :page-size="pageSize" :current-page="recordPage" @current-change="onRecordPage" />
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <el-dialog v-model="recordDialog" title="生成记录详情" width="760px">
      <template v-if="recordDetail">
        <div class="detail-line">
          <span class="muted">生成条件：</span>
          <span>思政方向 {{ (recordDetail.request?.ideological_elements || []).join('、') }}；专业 {{ (recordDetail.request?.profession || []).join('、') }}；关键词 {{ (recordDetail.request?.keywords || []).join('、') || '无' }}</span>
        </div>
        <div class="detail-line">
          <span class="muted">综合评分：</span>
          <b class="score">{{ recordDetail.evaluation?.total ?? '—' }}</b>
          <el-tag v-if="recordDetail.case_id" size="small" type="success" class="ml-8">已另存为 {{ recordDetail.case_id }}</el-tag>
        </div>
        <div v-if="recordDetail.evaluation?.dimensions?.length" class="dim-list">
          <div v-for="dim in recordDetail.evaluation.dimensions" :key="dim.name" class="dim-item">
            <div class="dim-head">
              <span>{{ dim.name }}</span>
              <b>{{ dim.score }}/10</b>
            </div>
            <el-progress :percentage="dim.score * 10" :show-text="false" :stroke-width="8" />
            <div v-if="dim.comment" class="muted dim-comment">{{ dim.comment }}</div>
          </div>
        </div>
        <div v-if="recordDetail.evaluation?.suggestions?.length" class="suggest-box">
          <div class="muted">修改建议：</div>
          <ul>
            <li v-for="(s, idx) in recordDetail.evaluation.suggestions" :key="idx">{{ s }}</li>
          </ul>
        </div>
        <div v-if="recordDetail.references?.length" class="detail-line">
          <span class="muted">参考案例：</span>
          <a v-for="ref in recordDetail.references" :key="ref.id" class="link ref-link" @click.prevent="router.push(`/cases/${ref.id}`)">{{ ref.id }} {{ ref.title }}</a>
        </div>
        <el-divider>生成结果</el-divider>
        <pre class="result-text">{{ recordDetail.result?.content }}</pre>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowRight } from '@element-plus/icons-vue'
import {
  myFavoritesApi,
  listAskRecordsApi,
  listAiRecordsApi,
  getAiRecordApi,
  deleteAiRecordApi,
} from '@/api'
import { useUserStore } from '@/stores/user'
import { useWorkbenchStore } from '@/stores/workbench'
import {
  ROLE_LABELS,
  ROLE_TYPES,
  ACCOUNT_STATUS_LABELS,
  PASSWORD_HINT,
} from '@/api/constants'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const workbench = useWorkbenchStore()

const activeTab = ref('profile')
const pageSize = 6
const profileForm = reactive({ nickname: userStore.userInfo?.nickname || '' })
const savingProfile = ref(false)
const pwdFormRef = ref(null)
const pwdForm = reactive({ old_password: '', new_password: '', confirm: '' })
const savingPwd = ref(false)

const favorites = ref([])
const favTotal = ref(0)
const favPage = ref(1)
const loadingFavorites = ref(false)
const asks = ref([])
const askTotal = ref(0)
const askPage = ref(1)
const loadingAsks = ref(false)
const records = ref([])
const recordTotal = ref(0)
const recordPage = ref(1)
const loadingRecords = ref(false)
const recordDialog = ref(false)
const recordDetail = ref(null)

const pwdRules = {
  old_password: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { pattern: /^(?=.*[A-Za-z])(?=.*\d).{8,}$/, message: PASSWORD_HINT, trigger: 'blur' },
  ],
  confirm: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_, value, cb) => {
        if (value !== pwdForm.new_password) cb(new Error('两次输入的密码不一致'))
        else cb()
      },
      trigger: 'blur',
    },
  ],
}

function formatTime(value) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

async function saveProfile() {
  const nickname = profileForm.nickname.trim()
  if (!nickname) {
    ElMessage.warning('请填写昵称')
    return
  }
  savingProfile.value = true
  try {
    await userStore.updateProfile({ nickname })
    ElMessage.success('资料已更新')
  } catch {
  } finally {
    savingProfile.value = false
  }
}

async function savePassword() {
  await pwdFormRef.value.validate()
  savingPwd.value = true
  try {
    await userStore.changePassword({ old_password: pwdForm.old_password, new_password: pwdForm.new_password })
    router.push('/login')
  } catch {
  } finally {
    savingPwd.value = false
  }
}

async function loadFavorites() {
  loadingFavorites.value = true
  try {
    const data = await myFavoritesApi({ page: favPage.value, size: pageSize })
    favorites.value = data.records
    favTotal.value = data.total
  } catch {
    favorites.value = []
  } finally {
    loadingFavorites.value = false
  }
}

async function loadAsks() {
  loadingAsks.value = true
  try {
    const data = await listAskRecordsApi({ page: askPage.value, size: pageSize })
    asks.value = data.records
    askTotal.value = data.total
  } catch {
    asks.value = []
  } finally {
    loadingAsks.value = false
  }
}

async function loadRecords() {
  loadingRecords.value = true
  try {
    const data = await listAiRecordsApi({ page: recordPage.value, size: pageSize })
    records.value = data.records
    recordTotal.value = data.total
  } catch {
    records.value = []
  } finally {
    loadingRecords.value = false
  }
}

function onTabChange(name) {
  if (name === 'favorites' && favorites.value.length === 0) loadFavorites()
  if (name === 'asks' && asks.value.length === 0) loadAsks()
  if (name === 'records' && records.value.length === 0) loadRecords()
}

function onFavPage(p) {
  favPage.value = p
  loadFavorites()
}
function onAskPage(p) {
  askPage.value = p
  loadAsks()
}
function onRecordPage(p) {
  recordPage.value = p
  loadRecords()
}

async function viewRecord(id) {
  try {
    recordDetail.value = await getAiRecordApi(id)
    recordDialog.value = true
  } catch {
  }
}

async function removeRecord(id) {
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
    await deleteAiRecordApi(id)
    ElMessage.success('已删除')
    loadRecords()
  } catch {
  }
}

onMounted(() => {
  if (route.query.force === '1' || userStore.mustChangePassword) activeTab.value = 'password'
  if (userStore.mustChangePassword) workbench.refresh()
})
</script>

<style scoped>
.narrow-form {
  max-width: 460px;
}
.info-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-width: 460px;
}
.info-row {
  display: flex;
  align-items: center;
  gap: 16px;
}
.info-row > span:first-child {
  width: 80px;
  color: var(--text-secondary);
  font-size: 14px;
}
.muted {
  color: var(--text-secondary);
  font-size: 13px;
}
.empty-block {
  text-align: center;
  padding: 28px;
}
.list-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  margin-bottom: 10px;
  cursor: pointer;
  transition: all 0.2s;
}
.list-row:hover {
  border-color: var(--primary);
  background: #faf6ec;
}
.row-main {
  min-width: 0;
  flex: 1;
}
.row-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-main);
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.row-meta {
  margin-top: 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}
.row-actions {
  display: flex;
  gap: 6px;
  flex: none;
}
.ml-8 {
  margin-left: 8px;
}
.qa-item {
  padding: 14px 16px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  margin-bottom: 10px;
}
.qa-head {
  display: flex;
  align-items: center;
  gap: 8px;
}
.qa-question {
  font-weight: 600;
  color: var(--text-main);
  flex: 1;
}
.qa-time {
  font-size: 12px;
  color: var(--text-secondary);
}
.qa-answer {
  margin-top: 8px;
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-regular);
  white-space: pre-wrap;
}
.qa-foot {
  margin-top: 8px;
  font-size: 13px;
}
.link {
  color: var(--primary);
  cursor: pointer;
}
.link:hover {
  text-decoration: underline;
}
.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
.detail-line {
  margin-bottom: 10px;
  font-size: 14px;
  line-height: 1.7;
}
.score {
  font-size: 20px;
  color: var(--primary);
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
