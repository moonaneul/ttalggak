<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ArrowLeft, ArrowRight, CheckCircle2, ChevronsUpDown, Clock3, Search, Sparkles, Send } from 'lucide-vue-next'
import { candidateDetails } from './model'
import type { PersonId } from '../studio-content'
import sheet from './assets/people.webp'
import { unlockStage, invite, inviteStatus, journey } from './journey'

const query = ref('')
const area = ref<'all' | PersonId>('all')
const opened = ref<PersonId | ''>('')
const requesting = ref<PersonId | ''>('')
const hours = ref(48)
const now = ref(Date.now())
let clock: number | undefined
onMounted(() => { clock = window.setInterval(() => { now.value = Date.now() }, 1000) })
onUnmounted(() => window.clearInterval(clock))
const invitations = computed(() => Object.keys(journey.invites).length)
const offerCount = computed(() => Object.keys(journey.offers).length)
const filters = [{ id: 'all', label: '모두' }, { id: 'booking', label: '예약·매장 관리' }, { id: 'web', label: '문자 인증' }] as const
const profiles = computed(() => candidateDetails.filter(profile => {
  const text = [profile.name, profile.specialty, profile.project, ...profile.tech].join(' ').toLocaleLowerCase()
  return (area.value === 'all' || area.value === profile.id) && text.includes(query.value.trim().toLocaleLowerCase())
}))
function selectRequest(id: PersonId) {
  requesting.value = requesting.value === id ? '' : id
  hours.value = journey.invites[id]?.hours ?? 48
}
function sendRequest(id: PersonId) {
  if (!Number.isInteger(hours.value) || hours.value < 1 || hours.value > 168) return
  if (!invite(id, hours.value)) return
  unlockStage('/offer')
  now.value = Date.now()
  requesting.value = ''
}
</script>

<template>
  <div class="wrap route developers-page">
    <nav class="crumb" aria-label="페이지 경로"><RouterLink to="/posting"><ArrowLeft :size="16" /> 내 공고</RouterLink><span> / </span><span>개발자 추천</span></nav>
    <header class="route-heading">
      <div><h1>개발자 추천</h1><p>필요한 기능과 비슷한 작업을 해본 후보를 비교해 보세요.</p></div>
      <label class="developer-search"><Search :size="18" /><input v-model="query" type="search" aria-label="개발자 검색" placeholder="이름, 전문 분야, 기술 검색"></label>
    </header>
    <aside v-if="journey.posting" class="recommend-context" aria-label="추천 기준">
      <span class="soft-icon"><Sparkles :size="21" /></span><div><b>{{ journey.posting.title }}</b><p>공고에 포함된 기능 {{ journey.posting.features.join(', ') }}</p></div><span class="status">시연 추천</span>
    </aside>
    <div class="results-toolbar">
      <div class="filters" role="group" aria-label="추천 분야 필터">
        <button v-for="item in filters" :key="item.id" class="inline-option" type="button" :aria-pressed="area === item.id" @click="area = item.id">{{ item.label }}</button>
      </div>
      <span aria-live="polite">후보 <b>{{ profiles.length }}명</b></span>
    </div>
    <div class="candidate-grid" v-if="profiles.length">
      <article v-for="profile in profiles" :key="profile.id" class="panel candidate">
        <header class="candidate-head">
          <div class="portrait"><div class="tile" :class="'face-' + profile.image"><img :src="sheet" alt="" width="1536" height="1024"></div></div>
          <div><h2>{{ profile.name }}</h2><p>{{ profile.specialty }}</p></div>
        </header>
        <div class="candidate-content">
          <figure class="project-thumb" role="group" :aria-label="profile.project + ' 합성 작업 예시'">
            <div class="art-crop"><div class="tile" :class="'work-' + profile.image"><img :src="sheet" alt="" width="1536" height="1024"></div></div>
            <figcaption><span>포트폴리오 예시</span><b>{{ profile.project }}</b></figcaption>
          </figure>
          <ul class="tech-list" aria-label="사용 기술"><li v-for="tech in profile.tech" :key="tech">{{ tech }}</li></ul>
          <div class="match-reason"><CheckCircle2 :size="18" /><div><b>추천 이유</b><p>{{ profile.fit }}</p></div></div>
          <p class="candidate-question"><b>의뢰 전에 확인할 점</b> {{ profile.ask }}</p>
          <div class="profile-extra" v-show="opened === profile.id" :id="'candidate-' + profile.id">
            <h3>포트폴리오 근거</h3><p>{{ profile.evidence }}</p>
          </div>
          <p v-if="journey.invites[profile.id]" class="invited" role="status"><CheckCircle2 :size="17" /> {{ { submitted: '제안 제출 완료', pending: '응답 대기 · ' + journey.invites[profile.id]?.hours + '시간', expired: '응답 기한 만료', none: '' }[inviteStatus(profile.id, now)] }}</p>
          <form v-if="requesting === profile.id" class="request-line" @submit.prevent="sendRequest(profile.id)">
            <label class="field-label"><Clock3 :size="15" /> 응답 기한 (시간)<input v-model.number="hours" type="number" min="1" max="168" required></label>
            <button class="button primary" type="submit"><Send :size="17" /> 요청 기록</button>
          </form>
        </div>
        <footer class="candidate-actions">
          <button class="button outline" type="button" :aria-controls="'candidate-' + profile.id" :aria-expanded="opened === profile.id" @click="opened = opened === profile.id ? '' : profile.id"><ChevronsUpDown :size="17" /> {{ opened === profile.id ? '상세 접기' : '프로필 상세' }}</button>
          <button v-if="!journey.candidate && ['none', 'expired'].includes(inviteStatus(profile.id, now))" class="button primary" type="button" :aria-expanded="requesting === profile.id" @click="selectRequest(profile.id)">{{ requesting === profile.id ? '요청 접기' : inviteStatus(profile.id, now) === 'expired' ? '다시 요청' : '지원 요청' }} <ArrowRight :size="16" /></button>
        </footer>
      </article>
    </div>
    <section v-else class="panel empty"><h2>일치하는 개발자가 없어요.</h2><p>이름이나 기술을 다시 입력하거나 분야 필터를 초기화해 보세요.</p><button type="button" class="button outline" @click="query = ''; area = 'all'">필터 초기화</button></section>
    <p class="demo-disclosure">프로필 이미지와 작업 썸네일은 가상 시연 이미지입니다.</p>
    <div v-if="invitations" class="flow-links">
      <RouterLink class="button outline demo-only" to="/offer">시연 참여자 선택</RouterLink>
      <RouterLink v-if="offerCount" class="button primary" to="/compare">받은 제안 {{ offerCount }}건 보기 <ArrowRight :size="17" /></RouterLink>
      <p v-if="journey.error" class="error" role="alert">{{ journey.error }}</p>
    </div>
  </div>
</template>
