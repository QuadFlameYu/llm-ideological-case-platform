<template>
  <div class="status-page">
    <div class="status-code">404</div>
    <div class="status-title">页面不存在</div>
    <div class="status-desc">您访问的地址无效或页面已移除。</div>
    <div class="status-actions">
      <el-button type="primary" @click="router.push('/')">返回首页</el-button>
    </div>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
const router = useRouter()
</script>

<style scoped>
.status-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  background: var(--bg-page);
  padding: 20px;
  text-align: center;
}
.status-code {
  font-size: 96px;
  font-weight: 700;
  font-family: var(--font-serif);
  color: var(--primary);
  line-height: 1;
}
.status-title {
  font-size: 22px;
  font-weight: 600;
  color: var(--text-main);
}
.status-desc {
  font-size: 14px;
  color: var(--text-secondary);
}
.status-actions {
  margin-top: 12px;
}
</style>
