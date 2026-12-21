<template>
  <div class="admin">
    <aside class="sidebar">
      <div class="sidebar-title">管理后台</div>
      <router-link v-for="item in menu" :key="item.path" :to="item.path" class="side-item" :class="{ active: isActive(item.path) }">
        <el-icon><component :is="item.icon" /></el-icon>
        <span>{{ item.label }}</span>
        <el-badge v-if="item.badge && item.badge > 0" :value="item.badge" class="side-badge" />
      </router-link>
    </aside>
    <div class="admin-content">
      <router-view />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useWorkbenchStore } from '@/stores/workbench'
import { DocumentChecked, Files, Upload, CollectionTag, User, DataAnalysis, Tickets } from '@element-plus/icons-vue'

const route = useRoute()
const workbench = useWorkbenchStore()

const menu = computed(() => [
  { path: '/admin/review', label: '审核队列', icon: DocumentChecked, badge: workbench.pendingReviewCount },
  { path: '/admin/cases', label: '案例管理', icon: Files },
  { path: '/admin/import', label: '批量导入', icon: Upload },
  { path: '/admin/dicts', label: '字典维护', icon: CollectionTag },
  { path: '/admin/users', label: '用户管理', icon: User },
  { path: '/admin/stats', label: '数据统计', icon: DataAnalysis },
  { path: '/admin/audit', label: '操作日志', icon: Tickets },
])

function isActive(path) {
  return route.path.startsWith(path)
}
</script>

<style scoped>
.admin {
  min-height: calc(100vh - 64px);
}
.sidebar {
  position: fixed;
  top: 64px;
  bottom: 0;
  left: 0;
  width: 220px;
  background: #fffdf8;
  box-shadow: 1px 0 0 #e6dcc8, 4px 0 18px rgba(122, 20, 32, 0.04);
  padding-top: 12px;
  z-index: 100;
  overflow-y: auto;
}
.sidebar-title {
  font-size: 14px;
  font-weight: 700;
  color: #8a7a68;
  padding: 12px 24px;
  letter-spacing: 1px;
  font-family: var(--font-serif);
}
.side-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 13px 24px;
  font-size: 14px;
  color: #5a4a3a;
  border-left: 3px solid transparent;
  transition: all 0.2s;
}
.side-item:hover {
  color: #a61b29;
  background: #f7f2e7;
}
.side-item.active {
  color: #a61b29;
  font-weight: 600;
  background: #f9e4e1;
  border-left-color: #a61b29;
}
.side-badge {
  margin-left: auto;
}
.admin-content {
  margin-left: 220px;
  padding: 20px 24px;
}
</style>
