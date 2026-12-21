<template>
  <div>
    <div class="page-header">
      <h1 class="page-title">批量导入</h1>
      <el-button :icon="Download" @click="downloadTemplate">下载 CSV 模板</el-button>
    </div>

    <div class="card">
      <el-alert type="info" :closable="false" show-icon class="mb-16">
        <template #title>导入说明</template>
        <ul class="tips">
          <li>文件为 UTF-8 编码的 CSV，首行为表头，一行一条案例；建议不超过 2000 行、20MB。</li>
          <li>列名与案例字段一致：id,title,category,source,source_url,publish_date,collect_date,profession,keywords,background,content,process,result,professional_knowledge,ideological_elements,teaching_value,review_status,version。</li>
          <li>多值字段（profession、keywords、professional_knowledge、ideological_elements）使用英文分号「;」分隔。</li>
          <li>人工整理导入（manual）校验通过后进入待审核队列；网络采集批次（crawler）校验与知识库同步通过后直接发布。</li>
          <li>建议先「预检」再「确认导入」；校验失败的行不写入，不影响同批次其他行。</li>
        </ul>
      </el-alert>

      <div class="import-row">
        <el-upload
          drag
          :auto-upload="false"
          :limit="1"
          accept=".csv"
          :on-change="onFileChange"
          :on-remove="onFileRemove"
          :on-exceed="onExceed"
          class="uploader"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">将 CSV 文件拖到此处，或 <em>点击选择文件</em></div>
          <template #tip>
            <div class="el-upload__tip">仅支持 .csv 文件，大小不超过 20MB</div>
          </template>
        </el-upload>
        <div class="import-options">
          <el-form label-position="top">
            <el-form-item label="批次来源">
              <el-radio-group v-model="origin">
                <el-radio-button value="manual">人工整理导入</el-radio-button>
                <el-radio-button value="crawler">网络采集</el-radio-button>
              </el-radio-group>
            </el-form-item>
            <p class="muted">
              {{ origin === 'manual' ? '校验通过的案例进入待审核队列，由管理员审核后发布。' : '校验通过且知识库同步成功的案例直接发布；同步失败的保留为草稿可重试。' }}
            </p>
            <div class="import-actions">
              <el-button :loading="dryLoading" :disabled="!file || dryLoading || importLoading" @click="dryRun">预检校验</el-button>
              <el-button type="primary" :loading="importLoading" :disabled="!file || dryLoading || importLoading" @click="confirmImport">确认导入</el-button>
            </div>
          </el-form>
        </div>
      </div>

      <div v-if="result" class="result-box">
        <div class="result-head">
          <h3 class="result-title">{{ result.dry ? '预检结果' : '导入结果' }}</h3>
          <div class="result-stats">
            <el-tag type="info">总行数 {{ result.total }}</el-tag>
            <el-tag type="success">成功 {{ result.succeeded }}</el-tag>
            <el-tag :type="result.failed > 0 ? 'danger' : 'info'">失败 {{ result.failed }}</el-tag>
          </div>
        </div>
        <el-table v-if="result.errors?.length" :data="result.errors" size="small" max-height="320" class="mt-12">
          <el-table-column prop="row" label="行号" width="90" />
          <el-table-column prop="reason" label="原因" />
        </el-table>
        <p v-if="!result.errors?.length" class="muted mt-12">全部行校验通过。</p>
        <div v-if="!result.dry && origin === 'manual' && result.succeeded > 0" class="mt-12">
          <el-button type="primary" plain @click="router.push('/admin/review')">前往审核队列处理</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { UploadFilled, Download } from '@element-plus/icons-vue'
import { importCasesApi } from '@/api'

const router = useRouter()
const file = ref(null)
const origin = ref('manual')
const dryLoading = ref(false)
const importLoading = ref(false)
const result = ref(null)

function onFileChange(uploadFile) {
  const raw = uploadFile.raw
  if (!raw) return
  if (!raw.name.toLowerCase().endsWith('.csv')) {
    ElMessage.warning('仅支持 CSV 文件')
    return
  }
  if (raw.size > 20 * 1024 * 1024) {
    ElMessage.warning('文件大小不能超过 20MB')
    return
  }
  file.value = raw
  result.value = null
}

function onFileRemove() {
  file.value = null
}

function onExceed() {
  ElMessage.warning('一次只支持上传一个文件，请先移除已选文件')
}

function downloadTemplate() {
  const header = 'id,title,category,source,source_url,publish_date,collect_date,profession,keywords,background,content,process,result,professional_knowledge,ideological_elements,teaching_value,review_status,version'
  const sample = ',示例案例标题,行业案例,示例来源,https://example.com/source,20260101,20260101,软件工程;计算机科学与技术,关键词1;关键词2,这里是案例背景摘要。,https://example.com/doc.pdf,这里是案例实施过程描述，需不少于二十个字符。,这里是案例成果成效。,专业知识点1;专业知识点2,科技自立自强;自主创新,这里是案例的教学应用价值。,V1.1'
  const blob = new Blob([`﻿${header}\n${sample}\n`], { type: 'text/csv;charset=utf-8' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = '案例导入模板.csv'
  link.click()
  URL.revokeObjectURL(link.href)
}

async function dryRun() {
  if (!file.value) return
  dryLoading.value = true
  try {
    const data = await importCasesApi(file.value, { dryRun: true, origin: origin.value })
    result.value = { dry: true, ...data }
    ElMessage.success(`预检完成：成功 ${data.succeeded} 行，失败 ${data.failed} 行`)
  } catch {
  } finally {
    dryLoading.value = false
  }
}

async function confirmImport() {
  if (!file.value) return
  try {
    await ElMessageBox.confirm(
      `确认以「${origin.value === 'manual' ? '人工整理导入' : '网络采集'}」来源导入该文件？${origin.value === 'crawler' ? '校验与同步通过的案例将直接发布。' : '导入的案例将进入待审核队列。'}`,
      '确认导入',
      { confirmButtonText: '确认导入', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }
  importLoading.value = true
  try {
    const data = await importCasesApi(file.value, { dryRun: false, origin: origin.value })
    result.value = { dry: false, ...data }
    ElMessage.success(`导入完成：成功 ${data.succeeded} 行，失败 ${data.failed} 行`)
  } catch {
  } finally {
    importLoading.value = false
  }
}
</script>

<style scoped>
.tips {
  margin: 0;
  padding-left: 18px;
  line-height: 1.9;
  font-size: 13px;
}
.import-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 380px;
  gap: 24px;
  align-items: start;
}
.uploader {
  width: 100%;
}
.import-options {
  padding: 4px 0;
}
.muted {
  color: var(--text-secondary);
  font-size: 13px;
  line-height: 1.7;
  margin: 0 0 12px;
}
.import-actions {
  display: flex;
  gap: 8px;
}
.result-box {
  margin-top: 24px;
  padding-top: 16px;
  border-top: 1px solid var(--border-color);
}
.result-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.result-title {
  margin: 0;
  font-size: 16px;
  font-family: var(--font-serif);
}
.result-stats {
  display: flex;
  gap: 8px;
}
@media (max-width: 900px) {
  .import-row {
    grid-template-columns: 1fr;
  }
}
</style>
