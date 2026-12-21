<template>
  <div>
    <div class="page-header">
      <h1 class="page-title">字典维护</h1>
    </div>

    <div class="card">
      <el-tabs v-model="tab">
        <el-tab-pane label="思政标签" name="tags">
          <div class="tab-toolbar">
            <span class="muted">共 {{ tags.length }} 个标签（含停用），停用只影响新建与筛选，不影响历史案例关联。</span>
            <el-button type="primary" :icon="Plus" @click="openCreateTag">新增标签</el-button>
          </div>
          <el-table :data="tagTree" row-key="id" :tree-props="{ children: 'children' }" default-expand-all v-loading="loadingTags">
            <el-table-column prop="name" label="标签名称" min-width="220" />
            <el-table-column label="层级" width="90" align="center">
              <template #default="{ row }">{{ row.level === 1 ? '一级' : '二级' }}</template>
            </el-table-column>
            <el-table-column prop="sort_order" label="排序" width="80" align="center" />
            <el-table-column label="状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="row.is_active ? 'success' : 'info'">{{ row.is_active ? '启用' : '已停用' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="160">
              <template #default="{ row }">
                <el-button size="small" link type="primary" @click="openEditTag(row)">编辑</el-button>
                <el-button size="small" link :type="row.is_active ? 'warning' : 'success'" @click="toggleTag(row)">
                  {{ row.is_active ? '停用' : '启用' }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="专业字典" name="professions">
          <div class="tab-toolbar">
            <span class="muted">共 {{ professions.length }} 个专业（含停用）。</span>
            <el-button type="primary" :icon="Plus" @click="openCreateProfession">新增专业</el-button>
          </div>
          <el-table :data="professions" v-loading="loadingProfessions">
            <el-table-column prop="name" label="专业名称" min-width="240" />
            <el-table-column prop="sort_order" label="排序" width="90" align="center" />
            <el-table-column label="状态" width="110" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="row.is_active ? 'success' : 'info'">{{ row.is_active ? '启用' : '已停用' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="160">
              <template #default="{ row }">
                <el-button size="small" link type="primary" @click="openEditProfession(row)">编辑</el-button>
                <el-button size="small" link :type="row.is_active ? 'warning' : 'success'" @click="toggleProfession(row)">
                  {{ row.is_active ? '停用' : '启用' }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>

    <el-dialog v-model="tagDialog" :title="tagEditId ? '编辑思政标签' : '新增思政标签'" width="440px">
      <el-form label-width="90px">
        <el-form-item label="标签名称" required>
          <el-input v-model="tagForm.name" maxlength="64" placeholder="请输入标签名称" />
        </el-form-item>
        <template v-if="!tagEditId">
          <el-form-item label="层级" required>
            <el-radio-group v-model="tagForm.level">
              <el-radio-button :value="1">一级标签</el-radio-button>
              <el-radio-button :value="2">二级标签</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item v-if="tagForm.level === 2" label="父标签" required>
            <el-select v-model="tagForm.parent_id" placeholder="请选择一级标签" class="full">
              <el-option v-for="t in level1Tags" :key="t.id" :label="t.name" :value="t.id" />
            </el-select>
          </el-form-item>
        </template>
        <el-form-item label="排序">
          <el-input-number v-model="tagForm.sort_order" :min="0" :max="9999" />
        </el-form-item>
        <el-form-item v-if="tagEditId" label="状态">
          <el-switch v-model="tagForm.is_active" active-text="启用" inactive-text="停用" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="tagDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingTag" :disabled="savingTag" @click="saveTag">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="profDialog" :title="profEditId ? '编辑专业' : '新增专业'" width="420px">
      <el-form label-width="90px">
        <el-form-item label="专业名称" required>
          <el-input v-model="profForm.name" maxlength="64" placeholder="请输入专业名称" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="profForm.sort_order" :min="0" :max="9999" />
        </el-form-item>
        <el-form-item v-if="profEditId" label="状态">
          <el-switch v-model="profForm.is_active" active-text="启用" inactive-text="停用" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="profDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingProf" :disabled="savingProf" @click="saveProfession">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  adminTagsApi, createTagApi, patchTagApi,
  adminProfessionsApi, createProfessionApi, patchProfessionApi,
} from '@/api'

const tab = ref('tags')
const tags = ref([])
const professions = ref([])
const loadingTags = ref(false)
const loadingProfessions = ref(false)

const tagTree = computed(() => {
  const level1 = tags.value.filter((t) => t.level === 1)
  return level1.map((parent) => ({
    ...parent,
    children: tags.value.filter((t) => t.level === 2 && t.parent_id === parent.id),
  }))
})
const level1Tags = computed(() => tags.value.filter((t) => t.level === 1))

const tagDialog = ref(false)
const tagEditId = ref('')
const savingTag = ref(false)
const tagForm = reactive({ name: '', level: 1, parent_id: '', sort_order: 0, is_active: true })

const profDialog = ref(false)
const profEditId = ref('')
const savingProf = ref(false)
const profForm = reactive({ name: '', sort_order: 0, is_active: true })

async function loadTags() {
  loadingTags.value = true
  try {
    const data = await adminTagsApi()
    tags.value = data.items
  } catch {
    tags.value = []
  } finally {
    loadingTags.value = false
  }
}

async function loadProfessions() {
  loadingProfessions.value = true
  try {
    const data = await adminProfessionsApi()
    professions.value = data.items
  } catch {
    professions.value = []
  } finally {
    loadingProfessions.value = false
  }
}

function openCreateTag() {
  tagEditId.value = ''
  Object.assign(tagForm, { name: '', level: 1, parent_id: '', sort_order: tags.value.length, is_active: true })
  tagDialog.value = true
}

function openEditTag(row) {
  tagEditId.value = row.id
  Object.assign(tagForm, { name: row.name, level: row.level, parent_id: row.parent_id || '', sort_order: row.sort_order, is_active: row.is_active })
  tagDialog.value = true
}

async function saveTag() {
  if (!tagForm.name.trim()) {
    ElMessage.warning('请填写标签名称')
    return
  }
  savingTag.value = true
  try {
    if (tagEditId.value) {
      await patchTagApi(tagEditId.value, { name: tagForm.name.trim(), sort_order: tagForm.sort_order, is_active: tagForm.is_active })
      ElMessage.success('标签已更新')
    } else {
      const payload = { name: tagForm.name.trim(), level: tagForm.level, sort_order: tagForm.sort_order }
      if (tagForm.level === 2) payload.parent_id = tagForm.parent_id || null
      await createTagApi(payload)
      ElMessage.success('标签已新增')
    }
    tagDialog.value = false
    loadTags()
  } catch {
  } finally {
    savingTag.value = false
  }
}

async function toggleTag(row) {
  const label = row.is_active ? '停用' : '启用'
  try {
    await ElMessageBox.confirm(`确认${label}标签「${row.name}」？停用只影响新建与筛选，不影响历史案例关联。`, `${label}标签`, {
      confirmButtonText: label,
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await patchTagApi(row.id, { is_active: !row.is_active })
    ElMessage.success(`已${label}`)
    loadTags()
  } catch {
  }
}

function openCreateProfession() {
  profEditId.value = ''
  Object.assign(profForm, { name: '', sort_order: professions.value.length, is_active: true })
  profDialog.value = true
}

function openEditProfession(row) {
  profEditId.value = row.id
  Object.assign(profForm, { name: row.name, sort_order: row.sort_order, is_active: row.is_active })
  profDialog.value = true
}

async function saveProfession() {
  if (!profForm.name.trim()) {
    ElMessage.warning('请填写专业名称')
    return
  }
  savingProf.value = true
  try {
    if (profEditId.value) {
      await patchProfessionApi(profEditId.value, { name: profForm.name.trim(), sort_order: profForm.sort_order, is_active: profForm.is_active })
      ElMessage.success('专业已更新')
    } else {
      await createProfessionApi({ name: profForm.name.trim(), sort_order: profForm.sort_order })
      ElMessage.success('专业已新增')
    }
    profDialog.value = false
    loadProfessions()
  } catch {
  } finally {
    savingProf.value = false
  }
}

async function toggleProfession(row) {
  const label = row.is_active ? '停用' : '启用'
  try {
    await ElMessageBox.confirm(`确认${label}专业「${row.name}」？`, `${label}专业`, {
      confirmButtonText: label,
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await patchProfessionApi(row.id, { is_active: !row.is_active })
    ElMessage.success(`已${label}`)
    loadProfessions()
  } catch {
  }
}

function onTabChange(name) {
  if (name === 'tags' && tags.value.length === 0) loadTags()
  if (name === 'professions' && professions.value.length === 0) loadProfessions()
}

onMounted(() => {
  loadTags()
  loadProfessions()
})
</script>

<style scoped>
.tab-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.muted {
  color: var(--text-secondary);
  font-size: 13px;
}
.full {
  width: 100%;
}
</style>
