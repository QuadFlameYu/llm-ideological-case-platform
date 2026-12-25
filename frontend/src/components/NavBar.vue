<template>
  <header class="navbar">
    <div class="navbar-inner">
      <div class="left">
        <router-link to="/" class="logo">
          <el-icon class="logo-icon"><Reading /></el-icon>
          <span class="logo-text">
            <span class="logo-name">思政案例库</span>
            <span class="logo-sub">SIZHENG CASE LIBRARY</span>
          </span>
        </router-link>
        <nav class="menu">
          <router-link
            v-for="m in visibleMenus"
            :key="m.path"
            :to="m.path"
            class="menu-item"
            :class="{ active: isActive(m) }"
          >
            <el-icon><component :is="m.icon" /></el-icon>
            <span>{{ m.name }}</span>
            <el-badge v-if="m.badge" :value="m.badge" class="menu-badge" />
          </router-link>
        </nav>
      </div>
      <div class="right">
        <el-dropdown trigger="click" @command="handleCommand">
          <span class="user-trigger">
            <el-avatar :size="32" class="avatar">{{ userStore.displayName.slice(0, 1) }}</el-avatar>
            <span class="user-name">{{ userStore.displayName }}</span>
            <el-tag size="small" :type="roleType">{{ roleLabel }}</el-tag>
            <el-icon><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="profile">个人中心</el-dropdown-item>
              <el-dropdown-item v-if="userStore.canAI" command="ai">生成和上传案例</el-dropdown-item>
              <el-dropdown-item v-if="userStore.canAI" command="records">我的生成记录</el-dropdown-item>
              <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>
  </header>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  HomeFilled, Reading, MagicStick, Files, User, Setting, ArrowDown,
} from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { useWorkbenchStore } from '@/stores/workbench'
import { ROLE_LABELS, ROLE_TYPES } from '@/api/constants'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const workbench = useWorkbenchStore()

const roleLabel = computed(() => ROLE_LABELS[userStore.role] || '用户')
const roleType = computed(() => ROLE_TYPES[userStore.role] || 'info')

const visibleMenus = computed(() => {
  const menus = [
    { path: '/', name: '首页', icon: HomeFilled },
    { path: '/cases', name: '案例库', icon: Reading },
    { path: '/ai-generate', name: '生成和上传案例', icon: MagicStick, roles: ['teacher', 'admin'], activePrefixes: ['/ai-generate', '/ai-records'] },
    { path: '/teacher', name: '我的案例', icon: Files, roles: ['teacher', 'admin'], badge: workbench.supplementCount },
    { path: '/profile', name: '个人中心', icon: User },
    { path: '/admin', name: '后台管理', icon: Setting, roles: ['admin'], badge: workbench.pendingReviewCount },
  ]
  return menus.filter((m) => !m.roles || m.roles.includes(userStore.role))
})

function isActive(menu) {
  if (menu.path === '/') return route.path === '/'
  if (menu.path === '/cases') return route.path.startsWith('/cases')
  if (menu.activePrefixes) return menu.activePrefixes.some((prefix) => route.path.startsWith(prefix))
  return route.path.startsWith(menu.path)
}

async function handleCommand(command) {
  if (command === 'profile') router.push('/profile')
  else if (command === 'ai') router.push('/ai-generate')
  else if (command === 'records') router.push('/ai-records')
  else if (command === 'logout') {
    await userStore.logout()
    router.push('/login')
  }
}
</script>

<style scoped>
.navbar {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: 64px;
  background: rgba(255, 253, 248, 0.94);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  box-shadow: 0 1px 0 #e6dcc8, 0 6px 20px rgba(122, 20, 32, 0.04);
  z-index: 1000;
}
.navbar-inner {
  max-width: 1280px;
  margin: 0 auto;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
}
.left {
  display: flex;
  align-items: center;
  gap: 28px;
}
.logo {
  display: flex;
  align-items: center;
  gap: 8px;
}
.logo-icon {
  font-size: 26px;
  color: #fff;
  background: linear-gradient(135deg, #a61b29, #c9a227);
  border-radius: 8px;
  padding: 4px;
  box-sizing: content-box;
}
.logo-text {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}
.logo-name {
  font-size: 18px;
  font-weight: 700;
  color: #2b2118;
}
.logo-sub {
  font-size: 10px;
  color: #8a7a68;
  letter-spacing: 1px;
}
.menu {
  display: flex;
  gap: 4px;
}
.menu-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 8px 12px;
  font-size: 15px;
  color: #5a4a3a;
  border-radius: 6px;
  transition: color 0.2s, background 0.2s;
  white-space: nowrap;
}
.menu-item:hover {
  color: #a61b29;
  background: #f7f2e7;
}
.menu-item.active {
  color: #a61b29;
  font-weight: 600;
}
.menu-item.active::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 50%;
  transform: translateX(-50%);
  width: 20px;
  height: 3px;
  background: #a61b29;
  border-radius: 2px;
}
.menu-badge {
  margin-left: 2px;
}
.right {
  display: flex;
  align-items: center;
}
.user-trigger {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  color: var(--text-regular);
}
.avatar {
  background: linear-gradient(135deg, #a61b29, #c9a227);
  color: #fff;
  font-weight: 600;
}
.user-name {
  font-size: 14px;
}
@media (max-width: 980px) {
  .navbar-inner {
    padding: 0 12px;
  }
  .left {
    gap: 12px;
    min-width: 0;
    flex: 1;
  }
  .logo-text {
    display: none;
  }
  .menu {
    overflow-x: auto;
    scrollbar-width: none;
    -webkit-overflow-scrolling: touch;
  }
  .menu::-webkit-scrollbar {
    display: none;
  }
  .menu-item {
    padding: 6px 10px;
    font-size: 14px;
  }
  .user-name {
    display: none;
  }
  .menu-item.active::after {
    bottom: 2px;
  }
}
</style>
