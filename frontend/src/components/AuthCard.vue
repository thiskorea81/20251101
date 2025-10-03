<template>
    <div class="card" style="max-width:420px; margin:0 auto;">
      <h1>{{ title }}</h1>
      <p v-if="subtitle" class="muted">{{ subtitle }}</p>
      <slot />
    </div>
  </template>
  
  <script setup>
  defineProps({
    title: { type: String, required: true },
    subtitle: String
  })
  </script>
  