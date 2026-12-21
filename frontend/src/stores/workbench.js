import { defineStore } from 'pinia'
import { myCasesApi, listReviewsApi } from '@/api'

export const useWorkbenchStore = defineStore('workbench', {
  state: () => ({
    supplementCount: 0,
    pendingReviewCount: 0,
  }),
  actions: {
    async refresh() {
      const userInfo = JSON.parse(localStorage.getItem('userInfo') || 'null')
      const role = userInfo?.role
      if (role === 'teacher' || role === 'admin') {
        try {
          const data = await myCasesApi({ review_status: 'needs_supplement', page: 1, size: 1 })
          this.supplementCount = data.total
        } catch {
          this.supplementCount = 0
        }
      }
      if (role === 'admin') {
        try {
          const data = await listReviewsApi({ page: 1, size: 1 })
          this.pendingReviewCount = data.total
        } catch {
          this.pendingReviewCount = 0
        }
      }
    },
  },
})
