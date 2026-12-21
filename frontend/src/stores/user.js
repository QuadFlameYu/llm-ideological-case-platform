import { defineStore } from 'pinia'
import { ElMessage } from 'element-plus'
import { loginApi, logoutApi, getMeApi, updateMeApi, changePasswordApi } from '@/api'

export const useUserStore = defineStore('user', {
  state: () => ({
    token: localStorage.getItem('token') || '',
    userInfo: JSON.parse(localStorage.getItem('userInfo') || 'null'),
    restored: false,
  }),
  getters: {
    isLogin: (state) => !!state.token,
    role: (state) => (state.userInfo ? state.userInfo.role : ''),
    isStudent: (state) => state.userInfo?.role === 'student',
    isTeacher: (state) => state.userInfo?.role === 'teacher',
    isAdmin: (state) => state.userInfo?.role === 'admin',
    canAI: (state) => ['teacher', 'admin'].includes(state.userInfo?.role),
    canAdmin: (state) => state.userInfo?.role === 'admin',
    mustChangePassword: (state) => !!state.userInfo?.must_change_password,
    displayName: (state) => state.userInfo?.nickname || state.userInfo?.username || '用户',
  },
  actions: {
    setUser(user) {
      this.userInfo = user
      if (user) localStorage.setItem('userInfo', JSON.stringify(user))
      else localStorage.removeItem('userInfo')
    },
    clearAuth() {
      this.token = ''
      this.userInfo = null
      this.restored = false
      localStorage.removeItem('token')
      localStorage.removeItem('userInfo')
    },
    async login(form) {
      const data = await loginApi({ username: form.username, password: form.password })
      this.token = data.token
      localStorage.setItem('token', data.token)
      this.setUser(data.user)
      this.restored = true
      return data.user
    },
    async fetchMe() {
      if (!this.token) return null
      const user = await getMeApi()
      this.setUser(user)
      this.restored = true
      return user
    },
    async logout() {
      try {
        await logoutApi()
      } catch {
      }
      this.clearAuth()
    },
    async updateProfile(payload) {
      const user = await updateMeApi(payload)
      this.setUser(user)
      return user
    },
    async changePassword(payload) {
      await changePasswordApi(payload)
      this.clearAuth()
      ElMessage.success('密码修改成功，请重新登录')
      return true
    },
  },
})
