<template>
    <div class="card" style="max-width:1100px; margin:0 auto;">
      <h1>사용자 명단</h1>
      <p class="muted">관리자가 업로드/등록한 사용자 계정 목록입니다. 학생은 행을 클릭하거나 ‘자세히’로 상세를 확인하세요.</p>
  
      <!-- 필터 -->
      <div class="row" style="gap:10px; margin:12px 0;">
        <input class="input" style="flex:1" v-model="q" placeholder="이름/아이디/이메일 검색" @keyup.enter="fetchList(1)" />
        <select class="input" style="width:180px" v-model="role" @change="fetchList(1)">
          <option value="">전체 역할</option>
          <option value="ADMIN">ADMIN</option>
          <option value="TEACHER">TEACHER</option>
          <option value="STUDENT">STUDENT</option>
        </select>
        <button class="btn" @click="fetchList(1)">조회</button>
      </div>
  
      <!-- 테이블 -->
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th style="width:190px">아이디</th>
              <th style="width:110px">역할</th>
              <th style="width:160px">이름</th>
              <th>이메일</th>
              <th style="width:120px">이메일 인증</th>
              <th style="width:120px">PIN 사용</th>
              <th style="width:110px">자세히</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="u in items" :key="u.username" @click="u.role==='STUDENT' && openDetail(u.username)" style="cursor:pointer">
              <td><code>{{ u.username }}</code></td>
              <td>{{ u.role }}</td>
              <td>{{ u.name }}</td>
              <td>{{ u.email || '-' }}</td>
              <td>{{ u.email_verified ? '예' : '아니오' }}</td>
              <td>{{ u.pin_enabled ? '예' : '아니오' }}</td>
              <td>
                <button class="btn secondary small" @click.stop="openDetail(u.username)">자세히</button>
              </td>
            </tr>
            <tr v-if="!loading && items.length===0">
              <td colspan="7" class="muted" style="text-align:center">결과가 없습니다.</td>
            </tr>
          </tbody>
        </table>
      </div>
  
      <!-- 페이지네이션 -->
      <div class="row" style="justify-content:space-between; margin-top:12px">
        <div class="muted">총 {{ total }}건</div>
        <div class="row" style="gap:8px">
          <button class="btn secondary" :disabled="page<=1 || loading" @click="fetchList(page-1)">이전</button>
          <div style="align-self:center">페이지 {{ page }}</div>
          <button class="btn secondary" :disabled="page * size >= total || loading" @click="fetchList(page+1)">다음</button>
        </div>
      </div>
  
      <div v-if="error" class="error" style="margin-top:10px">{{ error }}</div>
    </div>
  
    <!-- 상세 패널 -->
    <div v-if="detail.open" class="detail-backdrop" @click.self="detail.open=false">
      <div class="detail-card">
        <h2>사용자 상세</h2>
        <p class="muted">학생 데이터가 연결된 경우, 나이스 업로드 결과(학년/반/번호/성별/생년월일/주소/비고/연락처)를 보여줍니다.</p>
  
        <div v-if="detail.loading" class="helper">불러오는 중…</div>
        <div v-else-if="detail.error" class="error">{{ detail.error }}</div>
  
        <template v-else>
          <div class="grid">
            <div><b>아이디</b><div><code>{{ detail.user.username }}</code></div></div>
            <div><b>역할</b><div>{{ detail.user.role }}</div></div>
            <div><b>이름</b><div>{{ detail.user.name }}</div></div>
            <div><b>이메일</b><div>{{ detail.user.email || '-' }}</div></div>
            <div><b>이메일 인증</b><div>{{ detail.user.email_verified ? '예' : '아니오' }}</div></div>
            <div><b>PIN 사용</b><div>{{ detail.user.pin_enabled ? '예' : '아니오' }}</div></div>
          </div>
  
          <div v-if="detail.student" style="margin-top:14px">
            <h3>학생 정보</h3>
            <div class="grid">
              <div><b>학년</b><div>{{ detail.student.grade }}</div></div>
              <div><b>반</b><div>{{ detail.student.class }}</div></div>
              <div><b>번호</b><div>{{ detail.student.number }}</div></div>
              <div><b>성명</b><div>{{ detail.student.name }}</div></div>
              <div><b>학생개인번호</b><div>{{ detail.student.student_no }}</div></div>
              <div><b>성별</b><div>{{ detail.student.gender }}</div></div>
              <div><b>생년월일</b><div>{{ detail.student.birth }}</div></div>
              <div class="col-span-2"><b>주소</b><div>{{ detail.student.address }}</div></div>
              <div class="col-span-2"><b>비고</b><div>{{ detail.student.note }}</div></div>
            </div>
  
            <h3 style="margin-top:10px">연락처</h3>
            <ul>
              <li v-for="c in (detail.student.contacts||[])" :key="c.who+c.phone">
                {{ c.who }}: {{ c.phone }}
              </li>
              <li v-if="!(detail.student.contacts||[]).length" class="muted">등록된 연락처 없음</li>
            </ul>
          </div>
  
          <div v-else class="muted" style="margin-top:12px">정보가 연결되지 않은 사용자입니다.</div>
        </template>
  
        <div class="row" style="justify-content:flex-end; margin-top:16px">
          <button class="btn secondary" @click="detail.open=false">닫기</button>
        </div>
      </div>
    </div>
  </template>
  
  <script setup>
  import { ref, onMounted } from 'vue'
  import http from '@/api/http'
  
  const items = ref([])
  const total = ref(0)
  const page  = ref(1)
  const size  = ref(20)
  const q     = ref('')
  const role  = ref('')
  const loading = ref(false)
  const error = ref('')
  
  const detail = ref({ open:false, loading:false, error:'', user:{}, student:null })
  
  async function fetchList(p = 1){
    loading.value = true; error.value = ''
    try{
      page.value = p
      const { data } = await http.get('/upload/admin/users', {
        params: { q: q.value, role: role.value, page: page.value, size: size.value }
      })
      items.value = data.items
      total.value = data.total
    }catch(e){
      error.value = e?.response?.data?.detail || '조회 실패'
    }finally{
      loading.value = false
    }
  }
  
  async function openDetail(username){
    detail.value = { open:true, loading:true, error:'', user:{}, student:null }
    try{
      const { data } = await http.get(`/upload/admin/user/${encodeURIComponent(username)}`)
      detail.value.user = data.user
      detail.value.student = data.student
    }catch(e){
      detail.value.error = e?.response?.data?.detail || '상세 조회 실패'
    }finally{
      detail.value.loading = false
    }
  }
  
  onMounted(()=> fetchList(1))
  </script>
  
  <style scoped>
  .table-wrap{ overflow:auto; border:1px solid var(--border); border-radius: var(--radius) }
  .table{ width:100%; border-collapse: collapse; font-size:14px }
  .table th, .table td{ padding:10px 12px; border-bottom:1px solid var(--border) }
  .table thead th{ background:#0f1218; text-align:left; position:sticky; top:0; z-index:1 }
  code{ background:#0f1218; padding:2px 6px; border-radius:6px; border:1px solid var(--border) }
  
  .detail-backdrop{
    position:fixed; inset:0; background:rgba(0,0,0,.5); display:flex; align-items:center; justify-content:center;
    z-index:50;
  }
  .detail-card{
    width:min(900px, 92vw); background:linear-gradient(180deg, var(--card), var(--card-2));
    border:1px solid var(--border); border-radius: var(--radius); padding:20px;
  }
  .grid{
    display:grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap:10px;
  }
  .col-span-2{ grid-column: span 2 }
  </style>
  