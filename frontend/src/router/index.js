import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '@/views/LoginView.vue'
import SignupView from '@/views/SignupView.vue'
import ChangePasswordView from '@/views/ChangePasswordView.vue'
import UsersListView from '@/views/UsersListView.vue' // 새로 추가할 화면

const routes = [
  { path: '/', redirect: '/upload' },
  { path: '/login', component: LoginView },
  { path: '/signup', component: SignupView },
  { path: '/change-password', component: ChangePasswordView, meta: { requiresAuth: true } },
  { path: '/pin-login', component: () => import('@/views/PinLoginView.vue') },
  { path: '/upload', component: () => import('@/views/UploadersView.vue'), meta: { requiresAuth: true } },
  { path: '/upload', component: () => import('@/views/UploadersView.vue'), meta: { requiresAuth: true } },
  { path: '/users', component: UsersListView, meta: { requiresAuth: true, requiresAdmin: true } },

]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem('td_token')
  const role  = localStorage.getItem('td_role')
  // 보호 라우트 → 비로그인 시 로그인으로
  if (to.meta.requiresAuth && !token) return next('/login')
  if (to.meta.requiresAdmin && role !== 'ADMIN') return next('/upload')
  // 이미 로그인했는데 /login으로 가려 하면 업로드로 보냄
  if (to.path === '/login' && token) return next('/upload')
  next()
})

export default router
