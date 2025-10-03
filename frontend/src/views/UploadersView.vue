<template>
    <div class="container" style="max-width:980px">
      <div class="card" style="margin-bottom:20px">
        <h1>업로드 센터</h1>
        <p class="muted">관리자/담임용 업로드 페이지입니다. 역할에 따라 사용 가능한 섹션이 달라집니다.</p>
        <div class="helper">현재 역할: <strong>{{ auth.role || '게스트' }}</strong></div>
      </div>
  
      <!-- 관리자 전용: 사용자 CSV -->
      <FileDropzone
        v-if="isAdmin"
        title="관리자: 사용자 CSV 업로드"
        help="컬럼: username,password,full_name,role[,email]. 학생 username은 s+개인번호 형식"
        accept=".csv,text/csv"
        :loading="state.admin.loading"
        :error="state.admin.error"
        :success="state.admin.success"
        @upload="onAdminCsv"
        @clear="clear('admin')"
      />
  
      <!-- 담임/관리자: 나이스 엑셀 -->
      <div style="height:16px"></div>
      <FileDropzone
        v-if="isTeacherOrAdmin"
        title="담임: 나이스 엑셀 업로드"
        help="시트명: 생기부다운로드, 컬럼: 학년,반,번호,성명,학생개인번호,성별,생년월일,주소,비고"
        accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        :loading="state.naes.loading"
        :error="state.naes.error"
        :success="state.naes.success"
        @upload="onNaesXlsx"
        @clear="clear('naes')"
      />
  
      <!-- 담임/관리자: 연락처 엑셀 -->
      <div style="height:16px"></div>
      <FileDropzone
        v-if="isTeacherOrAdmin"
        title="담임: 연락처 엑셀 업로드"
        help="시트명: 생기부다운로드, 컬럼: 학생개인번호,연락처,보호자1연락처,보호자2연락처"
        accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        :loading="state.contacts.loading"
        :error="state.contacts.error"
        :success="state.contacts.success"
        @upload="onContactsXlsx"
        @clear="clear('contacts')"
      />
  
      <!-- 권한 안내 -->
      <div v-if="!isTeacherOrAdmin && !isAdmin" class="card" style="margin-top:20px">
        <p class="muted">권한이 없습니다. 관리자 또는 담임 교사 계정으로 로그인하세요.</p>
      </div>
    </div>
  </template>
  
  <script setup>
  import { reactive, computed } from 'vue'
  import http from '@/api/http'
  import { useAuthStore } from '@/stores/auth'
  import FileDropzone from '@/components/FileDropzone.vue'
  
  const auth = useAuthStore()
  
  const isAdmin = computed(()=> auth.role === 'ADMIN')
  const isTeacherOrAdmin = computed(()=> auth.role === 'TEACHER' || auth.role === 'ADMIN')
  
  const state = reactive({
    admin: { loading:false, error:'', success:'' },
    naes:  { loading:false, error:'', success:'' },
    contacts:{ loading:false, error:'', success:'' }
  })
  
  function clear(key){
    state[key].error=''; state[key].success=''
  }
  
  async function upload({ url, file, key }){
    state[key].loading = true; state[key].error=''; state[key].success=''
    try{
      const fd = new FormData()
      fd.append('file', file, file.name)
      const { data } = await http.post(url, fd, { headers: { 'Content-Type':'multipart/form-data' } })
      state[key].success = JSON.stringify(data)
    }catch(e){
      // 서버에서 JSON 에러 객체를 반환할 수 있음
      const detail = e?.response?.data?.detail
      state[key].error = typeof detail === 'string' ? detail : JSON.stringify(detail || '업로드 실패')
    }finally{
      state[key].loading = false
    }
  }
  
  function onAdminCsv(file){
    if (!isAdmin.value){ state.admin.error='관리자만 가능합니다.'; return }
    upload({ url:'/upload/admin/users-csv', file, key:'admin' })
  }
  function onNaesXlsx(file){
    if (!isTeacherOrAdmin.value){ state.naes.error='담임 또는 관리자만 가능합니다.'; return }
    upload({ url:'/upload/homeroom/naes-xlsx', file, key:'naes' })
  }
  function onContactsXlsx(file){
    if (!isTeacherOrAdmin.value){ state.contacts.error='담임 또는 관리자만 가능합니다.'; return }
    upload({ url:'/upload/homeroom/contacts-xlsx', file, key:'contacts' })
  }
  </script>
  