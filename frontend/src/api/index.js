import { get, post, put, patch, del, upload, download } from './request'
import { streamSSE } from './sse'

export const loginApi = (data) => post('/auth/login', data)
export const logoutApi = () => post('/auth/logout')
export const getMeApi = () => get('/users/me')
export const updateMeApi = (data) => patch('/users/me', data)
export const changePasswordApi = (data) => put('/users/me/password', data)

export const listUsersApi = (params) => get('/users', params)
export const createUserApi = (data) => post('/users', data)
export const patchUserApi = (id, data) => patch(`/users/${id}`, data)
export const resetUserPasswordApi = (id) => post(`/users/${id}/reset-password`)
export const listAuditLogsApi = (params) => get('/audit-logs', params)

export const searchCasesApi = (params) => get('/cases', params)
export const getCaseApi = (id) => get(`/cases/${id}`)
export const favoriteCaseApi = (id) => post(`/cases/${id}/favorite`)
export const unfavoriteCaseApi = (id) => del(`/cases/${id}/favorite`)
export const myFavoritesApi = (params) => get('/users/me/favorites', params)
export const exportCaseApi = (id, title) => download(`/cases/${id}/export`, null, `案例_${id}_${title || ''}.docx`)
export const exportCasesApi = (params) => download('/admin/cases/export', params, '案例导出.csv')

export const listTagsApi = (params) => get('/tags', params)
export const listProfessionsApi = (params) => get('/professions', params)
export const homeDataApi = () => get('/home/index-data')

export const createCaseApi = (data) => post('/cases', data)
export const patchCaseApi = (id, data) => patch(`/cases/${id}`, data)
export const deleteCaseApi = (id) => del(`/cases/${id}`)
export const submitCaseApi = (id) => post(`/cases/${id}/submit`)
export const parseCaseFileApi = (file) => {
  const form = new FormData()
  form.append('file', file)
  return upload('/cases/parse', form)
}
export const reviseCaseApi = (id) => post(`/cases/${id}/revise`)
export const myCasesApi = (params) => get('/users/me/cases', params)
export const caseReviewInfoApi = (id) => get(`/cases/${id}/review`)

export const streamGenerateApi = (body, handlers) => streamSSE('/ai/generate', body, handlers)
export const listAiRecordsApi = (params) => get('/ai/records', params)
export const getAiRecordApi = (id) => get(`/ai/records/${id}`)
export const deleteAiRecordApi = (id) => del(`/ai/records/${id}`)
export const streamAskApi = (caseId, body, handlers) => streamSSE(`/ai/ask/${caseId}`, body, handlers)
export const streamAskRecordApi = (recordId, body, handlers) => streamSSE(`/ai/ask-record/${recordId}`, body, handlers)
export const listAskRecordsApi = (params) => get('/users/me/ask-records', params)

export const listReviewsApi = (params) => get('/admin/reviews', params)
export const reviewCaseApi = (id, data) => post(`/admin/cases/${id}/review`, data)
export const batchReviewApi = (data) => post('/admin/reviews/batch', data)
export const adminCasesApi = (params) => get('/admin/cases', params)
export const adminPatchCaseApi = (id, data) => patch(`/admin/cases/${id}`, data)
export const offlineCaseApi = (id, data) => post(`/admin/cases/${id}/offline`, data)
export const importCasesApi = (file, { dryRun = false, origin = 'manual' } = {}) => {
  const form = new FormData()
  form.append('file', file)
  form.append('dry_run', dryRun ? 'true' : 'false')
  form.append('origin', origin)
  return upload('/admin/cases/import', form)
}
export const adminTagsApi = () => get('/admin/tags')
export const createTagApi = (data) => post('/admin/tags', data)
export const patchTagApi = (id, data) => patch(`/admin/tags/${id}`, data)
export const adminProfessionsApi = () => get('/admin/professions')
export const createProfessionApi = (data) => post('/admin/professions', data)
export const patchProfessionApi = (id, data) => patch(`/admin/professions/${id}`, data)
export const adminStatisticsApi = () => get('/admin/statistics/home')
