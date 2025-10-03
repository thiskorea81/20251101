<template>
    <button class="btn" :class="{ secondary }" :disabled="disabled || loading">
      <span v-if="!loading"><slot /></span>
      <span v-else>처리중…</span>
    </button>
  </template>
  
  <script setup>
  defineProps({
    secondary: Boolean,
    disabled: Boolean,
    loading: Boolean
  })
  </script>
  