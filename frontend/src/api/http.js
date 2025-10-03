import axios from 'axios'

const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  withCredentials: false
})

// 요청에 토큰 헤더 주입 (localStorage 사용으로 순환참조 회피)
http.interceptors.request.use((config) => {
  const token = localStorage.getItem('td_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// 401 처리: 로그인으로 이동
http.interceptors.response.use(
  res => res,
  err => {
    if (err?.response?.status === 401) {
      localStorage.removeItem('td_token')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

export default http
