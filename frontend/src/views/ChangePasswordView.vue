<template>
    <AuthCard title="비밀번호 변경" subtitle="보안을 위해 새 비밀번호로 변경하세요.">
      <form @submit.prevent="onSubmit">
        <BaseInput id="cur" label="현재 비밀번호" type="password" v-model="cur" autocomplete="current-password" />
        <BaseInput id="next" label="새 비밀번호" type="password" v-model="next" autocomplete="new-password" />
        <BaseButton :loading="auth.loading">변경하기</BaseButton>
        <div v-if="msg" class="helper">{{ msg }}</div>
        <div v-if="err" class="error" style="margin-top:10px">{{ err }}</div>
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
  
  const auth = useAuthStore()
  const router = useRouter()
  const cur = ref('')
  const next = ref('')
  const msg = ref('')
  const err = ref('')
  
  async function onSubmit(){
    try{
      await auth.changePassword({ current_password: cur.value, new_password: next.value })
      msg.value = '비밀번호가 변경되었습니다.'
      setTimeout(()=> router.push('/upload'), 700)
    }catch(e){
      err.value = e?.response?.data?.detail || '변경에 실패했습니다.'
    }
  }
  </script>
  