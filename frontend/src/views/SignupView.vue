<template>
  <AuthCard title="회원가입" subtitle="관리자 또는 교사만 가입할 수 있습니다.">
    <form @submit.prevent="onSubmit">
      <BaseInput id="username" label="아이디" v-model="form.username" autocomplete="username" />
      <BaseInput id="password" label="비밀번호" type="password" v-model="form.password" autocomplete="new-password" />
      <BaseInput id="name" label="이름" v-model="form.name" />
      <div class="form-row">
        <label class="label" for="role">역할</label>
        <select id="role" class="input" v-model="form.role">
          <option value="ADMIN">관리자</option>
          <option value="TEACHER">교사</option>
        </select>
      </div>
      <BaseInput id="email" label="이메일(선택)" type="email" v-model="form.email" autocomplete="email" />
      <BaseButton :loading="auth.loading">가입하기</BaseButton>
      <div class="helper">이미 계정이 있나요? <RouterLink to="/login">로그인</RouterLink></div>
      <div v-if="auth.error" class="error" style="margin-top:10px">{{ auth.error }}</div>
    </form>
  </AuthCard>
</template>

<script setup>
import { reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import AuthCard from '@/components/AuthCard.vue'
import BaseInput from '@/components/BaseInput.vue'
import BaseButton from '@/components/BaseButton.vue'

const router = useRouter()
const auth = useAuthStore()
const form = reactive({
  username: '',
  password: '',
  name: '',
  role: 'TEACHER',
  email: ''
})

async function onSubmit(){
  try{
    await auth.signup(form)
    // 가입 후 로그인 화면으로
    router.push('/login')
  }catch(e){ /* store.error가 메시지 제공 */ }
}
</script>
