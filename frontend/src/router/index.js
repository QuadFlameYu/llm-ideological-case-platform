import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '@/stores/user'

const routes = [
  { path: '/login', name: 'Login', component: () => import('@/views/Login.vue'), meta: { public: true, title: '登录' } },
  { path: '/', name: 'Home', component: () => import('@/views/Home.vue'), meta: { requiresAuth: true, title: '首页' } },
  { path: '/cases', name: 'CaseList', component: () => import('@/views/CaseList.vue'), meta: { requiresAuth: true, title: '案例库' } },
  { path: '/cases/:id', name: 'CaseDetail', component: () => import('@/views/CaseDetail.vue'), meta: { requiresAuth: true, title: '案例详情' } },
  { path: '/profile', name: 'Profile', component: () => import('@/views/Profile.vue'), meta: { requiresAuth: true, title: '个人中心' } },
  {
    path: '/ai-generate',
    name: 'AIGenerate',
    component: () => import('@/views/AIGenerate.vue'),
    meta: { requiresAuth: true, roles: ['teacher', 'admin'], title: '生成和上传案例' },
  },
  {
    path: '/ai-records',
    name: 'AIRecords',
    component: () => import('@/views/AIRecords.vue'),
    meta: { requiresAuth: true, roles: ['teacher', 'admin'], title: '我的生成记录' },
  },
  {
    path: '/teacher',
    name: 'TeacherWorkbench',
    component: () => import('@/views/teacher/Workbench.vue'),
    meta: { requiresAuth: true, roles: ['teacher', 'admin'], title: '教师工作区' },
  },
  {
    path: '/teacher/cases/new',
    name: 'CaseCreate',
    component: () => import('@/views/teacher/CaseEdit.vue'),
    meta: { requiresAuth: true, roles: ['teacher', 'admin'], title: '新建案例' },
  },
  {
    path: '/teacher/cases/:id/edit',
    name: 'CaseEdit',
    component: () => import('@/views/teacher/CaseEdit.vue'),
    meta: { requiresAuth: true, roles: ['teacher', 'admin'], title: '编辑案例' },
  },
  {
    path: '/admin',
    component: () => import('@/views/admin/AdminLayout.vue'),
    redirect: '/admin/review',
    meta: { requiresAuth: true, roles: ['admin'], title: '管理后台' },
    children: [
      {
        path: 'review',
        name: 'AdminReview',
        component: () => import('@/views/admin/Review.vue'),
        meta: { requiresAuth: true, roles: ['admin'], title: '审核队列' },
      },
      {
        path: 'review/:id',
        name: 'AdminReviewDetail',
        component: () => import('@/views/admin/Review.vue'),
        meta: { requiresAuth: true, roles: ['admin'], title: '审核详情' },
      },
      {
        path: 'cases',
        name: 'AdminCases',
        component: () => import('@/views/admin/Cases.vue'),
        meta: { requiresAuth: true, roles: ['admin'], title: '案例管理' },
      },
      {
        path: 'users',
        name: 'AdminUsers',
        component: () => import('@/views/admin/Users.vue'),
        meta: { requiresAuth: true, roles: ['admin'], title: '用户管理' },
      },
      {
        path: 'import',
        name: 'AdminImport',
        component: () => import('@/views/admin/Import.vue'),
        meta: { requiresAuth: true, roles: ['admin'], title: '批量导入' },
      },
      {
        path: 'dicts',
        name: 'AdminDicts',
        component: () => import('@/views/admin/Dicts.vue'),
        meta: { requiresAuth: true, roles: ['admin'], title: '字典维护' },
      },
      {
        path: 'stats',
        name: 'AdminStats',
        component: () => import('@/views/admin/Stats.vue'),
        meta: { requiresAuth: true, roles: ['admin'], title: '数据统计' },
      },
      {
        path: 'audit',
        name: 'AdminAudit',
        component: () => import('@/views/admin/Audit.vue'),
        meta: { requiresAuth: true, roles: ['admin'], title: '操作日志' },
      },
    ],
  },
  { path: '/403', name: 'Forbidden', component: () => import('@/views/Forbidden.vue'), meta: { requiresAuth: true, title: '无权限' } },
  { path: '/404', name: 'NotFound', component: () => import('@/views/NotFound.vue'), meta: { public: true, title: '页面不存在' } },
  { path: '/:pathMatch(.*)*', redirect: '/404' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  document.title = to.meta.title ? `${to.meta.title} - 思政案例库` : '思政案例库'
  const store = useUserStore()
  if (to.meta.public) {
    if (to.path === '/login' && store.isLogin) return { path: '/' }
    return true
  }
  if (!store.isLogin) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  if (!store.restored) {
    try {
      await store.fetchMe()
    } catch {
      store.clearAuth()
      return { path: '/login', query: { redirect: to.fullPath } }
    }
  }
  if (store.mustChangePassword && to.path !== '/profile') {
    return { path: '/profile', query: { force: '1' } }
  }
  if (to.meta.roles && !to.meta.roles.includes(store.role)) {
    return { path: '/403' }
  }
  return true
})

export default router
