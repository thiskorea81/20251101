import { defineStore } from 'pinia'
import http from '@/api/http'

const LS_TOKEN = 'td_token'
const LS_ROLE = 'td_role'
const LS_MCPW = 'td_mcpw'
const LS_USERNAME = 'td_username'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem(LS_TOKEN) || null,
    role: localStorage.getItem(LS_ROLE) || null,
    mustChangePw: localStorage.getItem(LS_MCPW) === 'true',
    username: localStorage.getItem(LS_USERNAME) || null,
    loading: false,
    error: null
  }),

  getters: {
    isAuthed: (s) => !!s.token,
  },

  actions: {
    // --- 내부 유틸 ---
    _setSession({ token, role, username, mustChangePw }) {
      this.token = token
      this.role = role
      this.username = username || this.username
      this.mustChangePw = !!mustChangePw

      if (token) localStorage.setItem(LS_TOKEN, token); else localStorage.removeItem(LS_TOKEN)
      if (role) localStorage.setItem(LS_ROLE, role); else localStorage.removeItem(LS_ROLE)
      if (username) localStorage.setItem(LS_USERNAME, username); else localStorage.removeItem(LS_USERNAME)
      localStorage.setItem(LS_MCPW, String(!!mustChangePw))
    },

    // ==============
    // 기본 로그인/가입
    // ==============
    async login({ username, password }) {
      this.loading = true; this.error = null
      try {
        const body = new URLSearchParams()
        body.append('username', username)
        body.append('password', password)
        const { data } = await http.post('/auth/login', body)
        this._setSession({
          token: data.token,
          role: data.role,
          username,
          mustChangePw: data.must_change_pw
        })
        return data
      } catch (e) {
        this.error = e?.response?.data?.detail || '로그인 실패'
        throw e
      } finally {
        this.loading = false
      }
    },

    async signup({ username, password, name, role, email }) {
      this.loading = true; this.error = null
      try {
        const body = new URLSearchParams()
        body.append('username', username)
        body.append('password', password)
        body.append('name', name)
        body.append('role', role)
        if (email) body.append('email', email)
        await http.post('/auth/signup', body)
      } catch (e) {
        this.error = e?.response?.data?.detail || '회원가입 실패'
        throw e
      } finally {
        this.loading = false
      }
    },

    logout() {
      this._setSession({ token: null, role: null, username: null, mustChangePw: false })
      this.error = null
    },

    // ===================
    // 계정 관리(비번/이메일)
    // ===================
    async changePassword({ current_password, new_password }) {
      this.loading = true; this.error = null
      try {
        const body = new URLSearchParams()
        body.append('current_password', current_password)
        body.append('new_password', new_password)
        await http.post('/auth/change-password', body)
        // 강제변경 해제
        this.mustChangePw = false
        localStorage.setItem(LS_MCPW, 'false')
      } catch (e) {
        this.error = e?.response?.data?.detail || '비밀번호 변경 실패'
        throw e
      } finally {
        this.loading = false
      }
    },

    async updateEmail(email) {
      this.loading = true; this.error = null
      try {
        const body = new URLSearchParams()
        body.append('email', email)
        await http.post('/auth/update-email', body)
      } catch (e) {
        this.error = e?.response?.data?.detail || '이메일 업데이트 실패'
        throw e
      } finally {
        this.loading = false
      }
    },

    // ======================
    // 비밀번호 재설정(이메일)
    // ======================
    async requestPasswordReset(email) {
      this.loading = true; this.error = null
      try {
        const body = new URLSearchParams()
        body.append('email', email)
        const { data } = await http.post('/auth/request-reset', body)
        return data
      } catch (e) {
        this.error = e?.response?.data?.detail || '재설정 메일 요청 실패'
        throw e
      } finally {
        this.loading = false
      }
    },

    async resetVerify(token) {
      try {
        const { data } = await http.get('/auth/reset-verify', { params: { token } })
        return data // { ok, username }
      } catch (e) {
        this.error = e?.response?.data?.detail || '재설정 토큰 검증 실패'
        throw e
      }
    },

    async resetPassword({ token, new_password }) {
      this.loading = true; this.error = null
      try {
        const body = new URLSearchParams()
        body.append('token', token)
        body.append('new_password', new_password)
        await http.post('/auth/reset', body)
      } catch (e) {
        this.error = e?.response?.data?.detail || '비밀번호 재설정 실패'
        throw e
      } finally {
        this.loading = false
      }
    },

    // ================
    // 간편비밀번호(PIN)
    // ================
    async pinLogin({ username, pin }) {
      this.loading = true; this.error = null
      try {
        const body = new URLSearchParams()
        body.append('username', username)
        body.append('pin', pin)
        const { data } = await http.post('/auth/pin/login', body)
        this._setSession({
          token: data.token,
          role: data.role,
          username
        })
        return data
      } catch (e) {
        this.error = e?.response?.data?.detail || 'PIN 로그인 실패'
        throw e
      } finally {
        this.loading = false
      }
    },

    async pinEnable(pin) {
      this.loading = true; this.error = null
      try {
        const body = new URLSearchParams()
        body.append('pin', pin)
        await http.post('/auth/pin/enable', body)
      } catch (e) {
        this.error = e?.response?.data?.detail || 'PIN 설정 실패'
        throw e
      } finally {
        this.loading = false
      }
    },

    async pinDisable() {
      this.loading = true; this.error = null
      try {
        await http.post('/auth/pin/disable')
      } catch (e) {
        this.error = e?.response?.data?.detail || 'PIN 해제 실패'
        throw e
      } finally {
        this.loading = false
      }
    }
  }
})
