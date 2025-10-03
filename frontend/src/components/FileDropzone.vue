<template>
    <div class="card" :style="{margin:'0 auto', maxWidth: wide ? '100%' : '640px'}">
      <h1>{{ title }}</h1>
      <p v-if="help" class="muted">{{ help }}</p>
  
      <div
        class="dropzone"
        :class="{ dragging }"
        @dragenter.prevent="dragging = true"
        @dragover.prevent
        @dragleave.prevent="dragging = false"
        @drop.prevent="onDrop"
      >
        <div class="dz-inner">
          <div class="dz-icon">📄</div>
          <div class="dz-text">
            <div class="dz-main">{{ placeholder }}</div>
            <div class="dz-sub">{{ acceptHint }}</div>
          </div>
          <label class="dz-btn">
            <input type="file" :accept="accept" @change="onPick" hidden />
            {{ buttonText }}
          </label>
        </div>
      </div>
  
      <div v-if="file" class="helper" style="margin-top:10px">
        선택됨: <strong>{{ file.name }}</strong> ({{ pretty(file.size) }})
      </div>
  
      <div class="row" style="margin-top:14px">
        <button class="btn" :disabled="!file || loading" @click="emitUpload">
          <span v-if="!loading">업로드</span>
          <span v-else>업로드 중…</span>
        </button>
        <button class="btn secondary" :disabled="loading" @click="clear">초기화</button>
      </div>
  
      <div v-if="error" class="error" style="margin-top:10px">{{ error }}</div>
      <div v-if="success" class="helper" style="margin-top:10px">{{ success }}</div>
    </div>
  </template>
  
  <script setup>
  import { ref, computed } from 'vue'
  
  const props = defineProps({
    title: { type: String, required: true },
    help: String,
    accept: { type: String, default: '' }, // e.g. ".csv" or ".xlsx,.xlsm,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    placeholder: { type: String, default: '여기에 파일을 끌어다 놓거나, 버튼을 눌러 선택하세요.' },
    buttonText: { type: String, default: '파일 선택' },
    wide: { type: Boolean, default: false },
    loading: { type: Boolean, default: false },
    error: String,
    success: String
  })
  const emit = defineEmits(['upload', 'clear'])
  
  const file = ref(null)
  const dragging = ref(false)
  
  const acceptHint = computed(() => {
    return props.accept ? `허용 형식: ${props.accept}` : '허용 형식: 제한 없음'
  })
  
  function onPick(e){
    const f = e.target.files?.[0]
    if (f) file.value = f
  }
  function onDrop(e){
    dragging.value = false
    const f = e.dataTransfer?.files?.[0]
    if (f) file.value = f
  }
  function emitUpload(){
    if (!file.value) return
    emit('upload', file.value)
  }
  function clear(){
    file.value = null
    emit('clear')
  }
  function pretty(bytes){
    if (!bytes && bytes !== 0) return ''
    const units = ['B','KB','MB','GB']
    let i = 0, n = bytes
    while(n >= 1024 && i < units.length-1){ n/=1024; i++ }
    return `${n.toFixed(1)} ${units[i]}`
  }
  </script>
  
  <style scoped>
  .dropzone{
    border:1px dashed var(--border);
    background:#0f1218;
    border-radius: var(--radius);
    padding:24px; transition: .15s border-color;
  }
  .dropzone.dragging{ border-color: var(--focus) }
  .dz-inner{ display:flex; align-items:center; gap:14px; justify-content:space-between }
  .dz-icon{ font-size:26px }
  .dz-text{ flex:1; }
  .dz-main{ font-weight:600; margin-bottom:4px }
  .dz-sub{ color:var(--muted); font-size:13px }
  .dz-btn{
    cursor:pointer; padding:10px 12px; border:1px solid var(--border);
    border-radius:10px; background:transparent; color:var(--text);
  }
  </style>
  