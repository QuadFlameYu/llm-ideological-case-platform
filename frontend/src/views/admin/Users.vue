<template>
  <div>
    <div class="page-header">
      <h1 class="page-title">用户管理</h1>
      <el-button type="primary" :icon="Plus" @click="openCreate">新建账号</el-button>
    </div>

    <div class="card">
      <div class="filter-row">
        <el-input v-model="filters.keyword" placeholder="用户名或昵称" clearable class="kw" @keyup.enter="reload" @clear="reload" />
        <el-select v-model="filters.role" placeholder="全部角色" clearable class="sel" @change="reload">
          <el-option label="学生" value="student" />
          <el-option label="教师" value="teacher" />
          <el-option label="管理员" value="admin" />
        </el-select>
        <el-select v-model="filters.status" placeholder="全部状态" clearable class="sel" @change="reload">
          <el-option label="正常" value="active" />
          <el-option label="已冻结" value="frozen" />
        </el-select>
        <el-button type="primary" :icon="Search" @click="reload">查询</el-button>
      </div>

      <el-table :data="records" v-loading="loading" style="width: 100%" class="mt-16">
        <el-table-column prop="username" label="用户名" min-width="120" />
        <el-table-column prop="nickname" label="昵称" min-width="120" />
        <el-table-column label="角色" width="100" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="ROLE_TYPES[row.role]">{{ ROLE_LABELS[row.role] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="row.status === 'active' ? 'success' : 'danger'">{{ ACCOUNT_STATUS_LABELS[row.status] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="160" align="center">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="300" fixed="right">
          <template #default="{ row }">
            <template v-if="row.id !== currentUserId">
              <el-button v-if="row.role === 'student'" size="small" link type="primary" @click="changeRole(row, 'teacher')">设为教师</el-button>
              <el-button v-else-if="row.role === 'teacher'" size="small" link type="primary" @click="changeRole(row, 'student')">设为学生</el-button>
              <el-button v-if="row.status === 'active'" size="small" link type="warning" @click="toggleStatus(row, 'frozen')">冻结</el-button>
              <el-button v-else size="small" link type="success" @click="toggleStatus(row, 'active')">解冻</el-button>
              <el-button size="small" link type="danger" @click="resetPwd(row)">重置密码</el-button>
            </template>
            <span v-else class="muted">当前账号</span>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="total > size" class="pagination">
        <el-pagination background layout="prev, pager, next, total" :total="total" :page-size="size" :current-page="page" @current-change="onPage" />
      </div>
    </div>

    <el-dialog v-model="createDialog" title="新建账号" width="460px">
      <el-form ref="createFormRef" :model="createForm" :rules="createRules" label-width="90px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="createForm.username" maxlength="64" placeholder="2-64 个字符，全局唯一" />
        </el-form-item>
        <el-form-item label="昵称" prop="nickname">
          <el-input v-model="createForm.nickname" maxlength="64" placeholder="显示名称" />
        </el-form-item>
        <el-form-item label="初始密码" prop="password">
          <el-input v-model="createForm.password" type="password" show-password :placeholder="PASSWORD_HINT" />
        </el-form-item>
        <el-form-item label="角色" prop="role">
          <el-radio-group v-model="createForm.role">
            <el-radio-button value="student">学生</el-radio-button>
            <el-radio-button value="teacher">教师</el-radio-button>
            <el-radio-button value="admin">管理员</el-radio-button>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" :loading="creating" :disabled="creating" @click="submitCreate">创建账号</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="tempDialog" title="临时密码" width="420px">
      <el-alert type="warning" :closable="false" show-icon title="请将临时密码转交用户，此密码仅展示一次" />
      <div class="temp-box">
        <div class="temp-label">{{ tempTarget }}</div>
        <div class="temp-pwd">{{ tempPassword }}</div>
      </div>
      <p class="muted">用户首次登录后须先修改密码；重置密码后该账号原有登录状态已失效。</p>
      <template #footer>
        <el-button type="primary" @click="tempDialog = false">我已记录</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import { listUsersApi, createUserApi, patchUserApi, resetUserPasswordApi } from '@/api'
import {
  ROLE_LABELS, ROLE_TYPES, ACCOUNT_STATUS_LABELS, PASSWORD_HINT,
} from '@/api/constants'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const currentUserId = userStore.userInfo?.id

const filters = reactive({ keyword: '', role: '', status: '' })
const page = ref(1)
const size = 12
const records = ref([])
const total = ref(0)
const loading = ref(false)

const createDialog = ref(false)
const createFormRef = ref(null)
const creating = ref(false)
const createForm = reactive({ username: '', nickname: '', password: '', role: 'student' })
const createRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入初始密码', trigger: 'blur' },
    { pattern: /^(?=.*[A-Za-z])(?=.*\d).{8,}$/, message: PASSWORD_HINT, trigger: 'blur' },
  ],
}

const tempDialog = ref(false)
const tempPassword = ref('')
const tempTarget = ref('')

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
    const data = await listUsersApi({
      keyword: filters.keyword || undefined,
      role: filters.role || undefined,
      status: filters.status || undefined,
      page: page.value,
      size,
    })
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

function openCreate() {
  Object.assign(createForm, { username: '', nickname: '', password: '', role: 'student' })
  createDialog.value = true
}

async function submitCreate() {
  await createFormRef.value.validate()
  creating.value = true
  try {
    await createUserApi({ ...createForm })
    ElMessage.success('账号创建成功')
    createDialog.value = false
    reload()
  } catch {
  } finally {
    creating.value = false
  }
}

async function changeRole(row, role) {
  const label = role === 'teacher' ? '设为教师' : '设为学生'
  try {
    await ElMessageBox.confirm(`确认将「${row.username}」${label}？变更后该账号需重新登录。`, label, {
      confirmButtonText: label,
      cancelButtonText: '取消',
      type: 'info',
    })
  } catch {
    return
  }
  try {
    await patchUserApi(row.id, { role })
    ElMessage.success('角色已调整')
    load()
  } catch {
  }
}

async function toggleStatus(row, status) {
  const label = status === 'frozen' ? '冻结' : '解冻'
  try {
    await ElMessageBox.confirm(`确认${label}账号「${row.username}」？${status === 'frozen' ? '冻结后该账号无法登录，既有令牌立即失效。' : ''}`, `${label}账号`, {
      confirmButtonText: label,
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await patchUserApi(row.id, { status })
    ElMessage.success(`已${label}`)
    load()
  } catch {
  }
}

async function resetPwd(row) {
  try {
    await ElMessageBox.confirm(`确认重置「${row.username}」的密码？重置后该账号原有登录状态失效，需使用临时密码登录并修改密码。`, '重置密码', {
      confirmButtonText: '重置密码',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    const data = await resetUserPasswordApi(row.id)
    tempPassword.value = data.temporary_password
    tempTarget.value = row.username
    tempDialog.value = true
  } catch {
  }
}

onMounted(load)
</script>

<style scoped>
.filter-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.kw {
  width: 220px;
}
.sel {
  width: 140px;
}
.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
.muted {
  color: var(--text-secondary);
  font-size: 13px;
}
.temp-box {
  margin: 16px 0 8px;
  padding: 16px;
  border-radius: 8px;
  background: #faf6ec;
  border: 1px dashed var(--border-color);
  text-align: center;
}
.temp-label {
  font-size: 13px;
  color: var(--text-secondary);
}
.temp-pwd {
  margin-top: 8px;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: 2px;
  color: var(--primary);
  font-family: monospace;
  user-select: all;
}
</style>
