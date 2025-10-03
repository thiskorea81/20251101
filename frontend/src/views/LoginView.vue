<template>
  <AuthCard title="로그인" subtitle="원하는 방식으로 로그인하세요.">
    <!-- 로그인 방식 토글 -->
    <div class="row" style="margin-bottom:12px">
      <button
        type="button"
        class="btn"
        :class="{ secondary: mode !== 'password' }"
        @click="switchMode('password')">
        비밀번호
      </button>
      <button
        type="button"
        class="btn"
        :class="{ secondary: mode !== 'pin' }"
        @click="switchMode('pin')">
        PIN
      </button>
    </div>

    <!-- 비밀번호 로그인 -->
    <form v-if="mode==='password'" @submit.prevent="onSubmitPassword">
      <BaseInput id="username" label="아이디" v-model="username" autocomplete="username" />
      <BaseInput id="password" label="비밀번호" type="password" v-model="password" autocomplete="current-password" />
      <BaseButton :loading="auth.loading">로그인</BaseButton>
      <div class="helper">
        처음이신가요? <RouterLink to="/signup">회원가입</RouterLink>
      </div>
      <div v-if="auth.error" class="error" style="margin-top:10px">{{ auth.error }}</div>
    </form>

    <!-- PIN 로그인 -->
    <form v-else @submit.prevent="onSubmitPin">
      <BaseInput id="username-pin" label="아이디" v-model="username" autocomplete="username" />
      <BaseInput
        id="pin"
        label="PIN(6자리)"
        type="password"
        v-model="pin"
        maxlength="6"
        minlength="6"
      />
      <BaseButton :loading="auth.loading">PIN으로 로그인</BaseButton>
      <div class="helper">
        비밀번호로 로그인하시겠어요?
        <a href="#" @click.prevent="switchMode('password')">일반 로그인</a>
      </div>
      <div v-if="auth.error" class="error" style="margin-top:10px">{{ auth.error }}</div>
    </form>
  </AuthCard>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import AuthCard from '@/components/AuthCard.vue'
import BaseInput from '@/components/BaseInput.vue'
import BaseButton from '@/components/BaseButton.vue'

const router = useRouter()
const auth = useAuthStore()

const mode = ref('password') // 'password' | 'pin'
const username = ref(localStorage.getItem('td_username') || '')
const password = ref('')
const pin = ref('')

function switchMode(next){
  auth.error = null
  mode.value = next
}

async function onSubmitPassword(){
  try{
    const res = await auth.login({ username: username.value, password: password.value })
    if (res?.must_change_pw) {
      router.push('/change-password')
    } else {
      router.push('/upload')
    }
  }catch(e){ /* 에러는 store.error로 표시됨 */ }
}

async function onSubmitPin(){
  try{
    await auth.pinLogin({ username: username.value, pin: pin.value })
    router.push('/upload')
  }catch(e){ /* 에러는 store.error로 표시됨 */ }
}
</script>
