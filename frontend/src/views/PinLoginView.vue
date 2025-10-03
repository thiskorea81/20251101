<template>
    <div class="card" style="max-width:420px; margin:0 auto;">
      <h1>간편비밀번호(PIN)</h1>
      <p class="muted">6자리 숫자로 빠르게 로그인할 수 있습니다.</p>
  
      <!-- 로그인 상태가 아니면 PIN 로그인 -->
      <form v-if="!auth.token" @submit.prevent="onPinLogin">
        <BaseInput id="username" label="아이디" v-model="username" autocomplete="username" />
        <BaseInput id="pin" label="PIN(6자리)" v-model="pin" maxlength="6" minlength="6" />
        <BaseButton :loading="loading">PIN으로 로그인</BaseButton>
        <div v-if="error" class="error" style="margin-top:10px">{{ error }}</div>
        <div class="helper" style="margin-top:10px">
          비밀번호로 로그인하시겠어요? <RouterLink to="/login">일반 로그인</RouterLink>
        </div>
      </form>
  
      <!-- 로그인 상태면 PIN 등록/해제 -->
      <div v-else>
        <div class="form-row">
          <div class="label">현재 계정</div>
          <div>{{ auth.username }} ({{ auth.role }})</div>
        </div>
        <form @submit.prevent="onEnable">
          <BaseInput id="pin-set" label="새 PIN(6자리)" v-model="newPin" maxlength="6" minlength="6" />
          <div class="row">
            <BaseButton :loading="loading">PIN 활성화/변경</BaseButton>
            <BaseButton secondary :loading="loading" @click.prevent="onDisable">PIN 해제</BaseButton>
          </div>
        </form>
        <div v-if="message" class="helper" style="margin-top:10px">{{ message }}</div>
        <div v-if="error" class="error" style="margin-top:10px">{{ error }}</div>
      </div>
    </div>
  </template>
  
  <script setup>
  import { ref } from 'vue'
  import { useRouter } from 'vue-router'
  import { useAuthStore } from '@/stores/auth'
  import BaseInput from '@/components/BaseInput.vue'
  import BaseButton from '@/components/BaseButton.vue'
  
  const router = useRouter()
  const auth = useAuthStore()
  
  const username = ref(localStorage.getItem('td_username') || '')
  const pin = ref('')
  const newPin = ref('')
  const loading = ref(false)
  const error = ref('')
  const message = ref('')
  
  async function onPinLogin(){
    error.value=''; loading.value=true
    try{
      await auth.pinLogin({ username: username.value, pin: pin.value })
      router.push('/')
    }catch(e){
      error.value = e?.response?.data?.detail || 'PIN 로그인 실패'
    }finally{
      loading.value=false
    }
  }
  async function onEnable(){
    error.value=''; message.value=''; loading.value=true
    try{
      await auth.pinEnable(newPin.value)
      message.value='PIN이 활성화/변경되었습니다.'
      newPin.value=''
    }catch(e){
      error.value = e?.response?.data?.detail || 'PIN 설정 실패'
    }finally{
      loading.value=false
    }
  }
  async function onDisable(){
    error.value=''; message.value=''; loading.value=true
    try{
      await auth.pinDisable()
      message.value='PIN이 해제되었습니다.'
    }catch(e){
      error.value = e?.response?.data?.detail || 'PIN 해제 실패'
    }finally{
      loading.value=false
    }
  }
  </script>
  