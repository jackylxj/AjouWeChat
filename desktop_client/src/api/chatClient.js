export class ChatClient {
  constructor(baseUrl = 'http://127.0.0.1:8000') {
    this.baseUrl = baseUrl.replace(/\/$/, '')
    this.token = ''
    this.user = null
    this.ws = null
    this.heartbeatTimer = null
    this.reconnectTimer = null
    this.listeners = new Map()
    this.seqCounter = 0
  }

  setServerUrl(url) {
    this.baseUrl = url.replace(/\/$/, '')
  }

  on(event, fn) {
    if (!this.listeners.has(event)) this.listeners.set(event, new Set())
    this.listeners.get(event).add(fn)
    return () => this.listeners.get(event)?.delete(fn)
  }

  emit(event, data) {
    for (const fn of this.listeners.get(event) || []) {
      fn(data)
    }
  }

  async request(path, options = {}) {
    const headers = { ...(options.headers || {}) }
    if (this.token) headers.Authorization = `Bearer ${this.token}`
    if (options.body && !(options.body instanceof FormData)) {
      headers['Content-Type'] = 'application/json'
      options.body = JSON.stringify(options.body)
    }
    const res = await fetch(`${this.baseUrl}${path}`, { ...options, headers })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
    return data
  }

  async register(username, password, nickname, rememberMe = false) {
    const data = await this.request('/api/auth/register', {
      method: 'POST',
      body: { username, password, nickname, remember_me: rememberMe }
    })
    this.token = data.token
    this.user = data.user
    this.connectWs()
    return data
  }

  async login(username, password, rememberMe = false) {
    const data = await this.request('/api/auth/login', {
      method: 'POST',
      body: { username, password, remember_me: rememberMe }
    })
    this.token = data.token
    this.user = data.user
    this.connectWs()
    return data
  }

  async restoreSession(baseUrl, token) {
    this.setServerUrl(baseUrl)
    this.token = token
    const user = await this.request('/api/auth/me')
    this.user = user
    this.connectWs()
    return { user, token }
  }

  applyAuth(user, token) {
    this.token = token
    this.user = user
    this.connectWs()
  }

  createQrLogin(rememberMe = false) {
    return this.request('/api/auth/qr/create', { method: 'POST', body: { remember_me: rememberMe } })
  }

  getQrStatus(qrId) {
    return this.request(`/api/auth/qr/status/${encodeURIComponent(qrId)}`)
  }

  logout() {
    this.token = ''
    this.user = null
    clearInterval(this.heartbeatTimer)
    clearTimeout(this.reconnectTimer)
    if (this.ws) {
      this.ws.onclose = null
      this.ws.close()
      this.ws = null
    }
  }

  connectWs() {
    if (!this.token) return
    clearInterval(this.heartbeatTimer)
    clearTimeout(this.reconnectTimer)
    if (this.ws) {
      this.ws.onopen = null
      this.ws.onmessage = null
      this.ws.onclose = null
      try {
        this.ws.close()
      } catch {}
      this.ws = null
    }
    const wsBase = this.baseUrl.replace(/^http/, 'ws')
    const ws = new WebSocket(`${wsBase}/ws?token=${encodeURIComponent(this.token)}`)
    this.ws = ws

    ws.onopen = () => {
      this.emit('ws_status', 'connected')
      this.heartbeatTimer = setInterval(() => {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
          this.ws.send(JSON.stringify({ type: 'ping', seq: `p_${Date.now()}` }))
        }
      }, 15000)
    }

    ws.onmessage = (evt) => {
      try {
        const frame = JSON.parse(evt.data)
        this.emit(frame.type, frame)
      } catch {
        // ignore invalid frame
      }
    }

    ws.onclose = () => {
      clearInterval(this.heartbeatTimer)
      this.emit('ws_status', 'disconnected')
      if (this.token) {
        this.reconnectTimer = setTimeout(() => this.connectWs(), 3000)
      }
    }
  }

  sendChat(targetType, targetId, content, msgType = 'text') {
    const seq = `m_${++this.seqCounter}_${Date.now()}`
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(
        JSON.stringify({
          type: 'chat',
          seq,
          payload: { target_type: targetType, target_id: targetId, msg_type: msgType, content }
        })
      )
    }
    return seq
  }

  sendRtcSignal(payload) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type: 'rtc_signal', payload }))
    }
  }

  searchUsers(q) {
    return this.request(`/api/users/search?q=${encodeURIComponent(q)}`)
  }
  getUserProfile(userId) {
    return this.request(`/api/users/${userId}`)
  }
  sendFriendRequest(toUserId, message = '') {
    return this.request('/api/friends/request', { method: 'POST', body: { to_user_id: toUserId, message } })
  }
  getFriendRequests() {
    return this.request('/api/friends/requests')
  }
  acceptFriendRequest(id) {
    return this.request(`/api/friends/requests/${id}/accept`, { method: 'POST' })
  }
  rejectFriendRequest(id) {
    return this.request(`/api/friends/requests/${id}/reject`, { method: 'POST' })
  }
  getFriends() {
    return this.request('/api/friends')
  }
  updateFriendRemark(friendId, remark) {
    return this.request(`/api/friends/${friendId}/remark`, { method: 'POST', body: { remark } })
  }
  getGroups() {
    return this.request('/api/groups')
  }
  createGroup(name, memberIds) {
    return this.request('/api/groups', { method: 'POST', body: { name, member_ids: memberIds } })
  }
  getGroupDetail(groupId) {
    return this.request(`/api/groups/${groupId}`)
  }
  updateGroup(groupId, payload) {
    return this.request(`/api/groups/${groupId}/update`, { method: 'POST', body: payload })
  }
  inviteGroupMembers(groupId, userIds) {
    return this.request(`/api/groups/${groupId}/invite`, { method: 'POST', body: { user_ids: userIds } })
  }
  kickGroupMember(groupId, userId) {
    return this.request(`/api/groups/${groupId}/kick`, { method: 'POST', body: { user_id: userId } })
  }
  leaveGroup(groupId) {
    return this.request(`/api/groups/${groupId}/leave`, { method: 'POST' })
  }
  updateMyAvatar(avatarUrl) {
    return this.request('/api/auth/avatar', { method: 'POST', body: { avatar: avatarUrl } })
  }
  getGroupMembers(groupId) {
    return this.request(`/api/groups/${groupId}/members`)
  }
  getConversations() {
    return this.request('/api/conversations')
  }
  getMessages(targetType, targetId) {
    return this.request(`/api/messages?target_type=${targetType}&target_id=${targetId}&limit=100`)
  }
  markRead(targetType, targetId) {
    return this.request('/api/messages/read', { method: 'POST', body: { target_type: targetType, target_id: targetId } })
  }
  recallMessage(msgId) {
    return this.request(`/api/messages/${msgId}/recall`, { method: 'POST' })
  }
  async uploadFile(file) {
    const form = new FormData()
    form.append('file', file)
    return this.request('/api/upload', { method: 'POST', body: form })
  }
  getMoments(userId = null) {
    const q = userId ? `?user_id=${encodeURIComponent(userId)}` : ''
    return this.request(`/api/moments${q}`)
  }
  createMoment(content, images = []) {
    return this.request('/api/moments', { method: 'POST', body: { content, images } })
  }
  likeMoment(id) {
    return this.request(`/api/moments/${id}/like`, { method: 'POST' })
  }
  commentMoment(id, text) {
    return this.request(`/api/moments/${id}/comment`, { method: 'POST', body: { text } })
  }
  deleteMoment(id) {
    return this.request(`/api/moments/${id}`, { method: 'DELETE' })
  }
  resolveUrl(url) {
    if (!url) return ''
    return url.startsWith('http') ? url : `${this.baseUrl}${url}`
  }
}

export const chatClient = new ChatClient()
