import axios from 'axios'
import { ElMessage } from 'element-plus'

export class BizError extends Error {
  constructor(code, message, data = null) {
    super(message)
    this.code = code
    this.data = data
  }
}

const service = axios.create({
  baseURL: '/api/v1',
  timeout: 30000,
})

service.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

function redirectLogin() {
  localStorage.removeItem('token')
  localStorage.removeItem('userInfo')
  const current = window.location.pathname + window.location.search
  if (window.location.pathname !== '/login') {
    window.location.href = `/login?redirect=${encodeURIComponent(current)}`
  }
}

function notify(message, silent, type = 'error') {
  if (!silent && message) ElMessage[type](message)
}

function rejectBusiness(payload, config) {
  const silent = config?.silent
  const code = payload?.code
  const message = payload?.message || '请求失败'
  if (code === 2000) {
    redirectLogin()
    return Promise.reject(new BizError(code, message))
  }
  if (code === 2002) {
    notify(message, silent)
    redirectLogin()
    return Promise.reject(new BizError(code, message))
  }
  if (!silent) {
    if (code === 4001 && payload?.data?.missing?.length) {
      ElMessage.error(`${message}：${payload.data.missing.join('、')}`)
    } else if (code === 2001) {
      ElMessage.warning(message)
    } else {
      ElMessage.error(message)
    }
  }
  return Promise.reject(new BizError(code, message, payload?.data ?? null))
}

service.interceptors.response.use(
  (response) => {
    if (response.config.responseType === 'blob') return response
    const payload = response.data
    if (payload && typeof payload.code === 'number') {
      if (payload.code === 0) return payload.data
      return rejectBusiness(payload, response.config)
    }
    return payload
  },
  (error) => {
    const config = error.config || {}
    if (error.response) {
      const payload = error.response.data
      if (payload && typeof payload.code === 'number') {
        return rejectBusiness(payload, config)
      }
      const status = error.response.status
      if (status === 401) {
        redirectLogin()
        return Promise.reject(new BizError(2000, '登录已失效，请重新登录'))
      }
      notify(status === 403 ? '无权限执行该操作' : '请求失败', config.silent, status === 403 ? 'warning' : 'error')
      return Promise.reject(new BizError(status, '请求失败'))
    }
    if (error.code === 'ECONNABORTED') {
      notify('请求超时，请稍后重试', config.silent)
      return Promise.reject(new BizError(-2, '请求超时'))
    }
    notify('网络异常，请稍后重试', config.silent)
    return Promise.reject(new BizError(-1, '网络异常'))
  },
)

export function get(url, params, config = {}) {
  return service.get(url, { params, ...config })
}

export function post(url, data, config = {}) {
  return service.post(url, data, config)
}

export function put(url, data, config = {}) {
  return service.put(url, data, config)
}

export function patch(url, data, config = {}) {
  return service.patch(url, data, config)
}

export function del(url, config = {}) {
  return service.delete(url, config)
}

export function upload(url, formData, config = {}) {
  return service.post(url, formData, { timeout: 120000, ...config })
}

function filenameFromDisposition(disposition) {
  if (!disposition) return ''
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if (utf8) {
    try {
      return decodeURIComponent(utf8[1])
    } catch {
      return utf8[1]
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(disposition)
  return plain ? plain[1] : ''
}

export async function download(url, params, fallbackName, config = {}) {
  const response = await service.get(url, { params, responseType: 'blob', timeout: 120000, ...config })
  const name = filenameFromDisposition(response.headers['content-disposition']) || fallbackName
  const blob = response.data
  const href = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = href
  link.download = name
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(href)
  return name
}

export default service
