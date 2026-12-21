import { BizError } from './request'

const API_PREFIX = '/api/v1'

export async function streamSSE(url, body, { onEvent, signal } = {}) {
  const token = localStorage.getItem('token')
  let response
  try {
    response = await fetch(`${API_PREFIX}${url}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(body || {}),
      signal,
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new BizError(-1, '网络异常，请稍后重试')
  }
  const contentType = response.headers.get('content-type') || ''
  const errorPayload = (payload) => {
    if (payload?.code === 2000) {
      localStorage.removeItem('token')
      localStorage.removeItem('userInfo')
      const current = window.location.pathname + window.location.search
      if (window.location.pathname !== '/login') {
        window.location.href = `/login?redirect=${encodeURIComponent(current)}`
      }
    }
    return new BizError(payload?.code ?? response.status, payload?.message || `请求失败（HTTP ${response.status}）`, payload?.data ?? null)
  }
  if (!response.ok || contentType.includes('application/json')) {
    let payload = null
    try {
      payload = await response.json()
    } catch {
      payload = null
    }
    if (payload) throw errorPayload(payload)
    throw new BizError(response.status, `请求失败（HTTP ${response.status}）`)
  }
  if (!response.body) throw new BizError(-1, '当前浏览器不支持流式响应')
  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  const dispatch = (event, data) => {
    if (!onEvent) return
    if (event === 'error') throw new BizError(data?.code ?? 6000, data?.message || 'AI 服务暂不可用')
    onEvent(event, data)
  }
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      let index = buffer.indexOf('\n\n')
      while (index >= 0) {
        const raw = buffer.slice(0, index)
        buffer = buffer.slice(index + 2)
        let event = 'message'
        const dataLines = []
        for (const line of raw.split('\n')) {
          if (line.startsWith(':')) continue
          if (line.startsWith('event:')) event = line.slice(6).trim()
          else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
        }
        if (dataLines.length) {
          let data
          try {
            data = JSON.parse(dataLines.join('\n'))
          } catch {
            data = null
          }
          if (data) dispatch(event, data)
        }
        index = buffer.indexOf('\n\n')
      }
    }
  } finally {
    try {
      await reader.cancel()
    } catch {
    }
  }
}
