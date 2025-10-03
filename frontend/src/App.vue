<template>
  <div class="app">
    <header class="topbar">
      <div class="brand"><RouterLink to="/">교사 다이어리</RouterLink></div>
      <nav class="nav">
  <template v-if="!auth.isAuthed">
    <RouterLink to="/login">로그인</RouterLink>
    <RouterLink to="/signup">회원가입</RouterLink>
  </template>
  <template v-else>
    <RouterLink to="/upload">업로드</RouterLink>
    <!-- ADMIN 전용 사용자 메뉴 -->
    <RouterLink v-if="auth.role==='ADMIN'" to="/users">사용자</RouterLink>
    <RouterLink to="/change-password">비번변경</RouterLink>
    <button class="btn secondary small" @click="doLogout">로그아웃</button>
  </template>
</nav>

    </header>

    <main class="container">
      <RouterView />
    </main>

    <footer class="footer">© {{ new Date().getFullYear() }} Teacher Diary</footer>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

function doLogout(){
  auth.logout()
  router.push('/login')
}
</script>
