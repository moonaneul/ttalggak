<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { ArrowRight, CalendarDays, ChevronRight, ClipboardList, Clock3, MapPin, Utensils } from 'lucide-vue-next'
import hero from '../review/assets/home.webp'

type BookingStatus = 'requested' | 'approved' | 'rejected' | 'canceled'
interface Booking { id: string; guest: string; at: string; visitDate: string; count: number; hoursUntil: number; status: BookingStatus; reminded: boolean }
const query = new URLSearchParams(location.search)
const requestedBuild = Number(query.get('build'))
const build = Number.isSafeInteger(requestedBuild) && requestedBuild >= 1 ? requestedBuild : 2
const compact = query.get('compact') === '1'
const notices = query.get('notice') !== '0'
const cancellation = Math.min(48, Math.max(1, Number(query.get('cancellation')) || 2))
const desk = ref(query.get('view') === 'desk')
const active = ref<'menu' | 'booking'>(query.get('section') === 'booking' ? 'booking' : 'menu')
const label = { requested: '승인 대기', approved: '예약 확정', rejected: '예약 거절', canceled: '예약 취소' }
const visitDate = '2026-12-28'
const clocks = ['2026-12-27T17:59', '2026-12-27T18:00', '2026-12-27T18:01', '2026-12-26T18:00']
const testClock = ref(clocks[1])
const bookings = reactive<Booking[]>([
  { id: 'R-101', guest: '손님 A', at: '18:00', visitDate, count: 2, status: 'approved', reminded: false, hoursUntil: 27 },
  { id: 'R-102', guest: '손님 B', at: '19:00', visitDate, count: 3, status: 'canceled', reminded: false, hoursUntil: 28 },
])
const draft = reactive({ guest: '시연 손님', at: '18:30', count: 2, hoursUntil: cancellation + 2 })
const guestReservation = ref('')
const noticeRun = ref(false)
const announcement = ref('')
const current = computed(() => bookings.find(item => item.id === guestReservation.value))
const menu = [
  { name: '토마토 라구 파파르델레', description: '천천히 끓인 토마토 소스와 넓은 생면', price: '19,000원' },
  { name: '버섯 리소토', description: '제철 버섯과 파르미지아노를 곁들인 쌀 요리', price: '18,000원' },
  { name: '레몬 부라타 샐러드', description: '부라타 치즈와 산뜻한 레몬 드레싱', price: '13,000원' },
]
function createBooking() {
  if (!draft.guest.trim() || draft.count < 1 || draft.count > 6) return
  guestReservation.value = 'R-' + (101 + bookings.length)
  bookings.push({ id: guestReservation.value, visitDate, ...draft, guest: draft.guest.trim(), status: 'requested', reminded: false })
  announcement.value = '예약 요청을 접수했습니다.'
}
function handleBooking(row: Booking, status: 'approved' | 'rejected') {
  if (row.status !== 'requested') return
  row.status = status
  announcement.value = row.id + '의 예약 결과를 기록했습니다.'
}
function cancelBooking(row: Booking) {
  if (row.hoursUntil < cancellation) { announcement.value = '예약 시간에 가까워 매장으로 전화해 주세요.'; return }
  if (row.status !== 'approved') return
  row.status = 'canceled'
  announcement.value = '예약을 취소했습니다.'
}
function runNotice() {
  if (!notices) return
  const [clockDate, time] = testClock.value.split('T')
  const nextDate = new Date(Date.parse(clockDate + 'T00:00:00Z') + 86_400_000).toISOString().slice(0, 10)
  const due = bookings.filter(booking => booking.visitDate === nextDate)
  if (time !== '18:00' || !due.length) {
    announcement.value = '0건 · 방문 전날 18:00 조건과 일치하는 예약이 없습니다.'
    return
  }
  noticeRun.value = true
  let sent = 0
  for (const booking of due) {
    if (booking.reminded) continue
    if (booking.status === 'approved' || (build === 1 && booking.status === 'canceled')) {
      booking.reminded = true
      sent++
    }
  }
  announcement.value = sent + '건의 안내 문자 발송을 시연했습니다.'
}
if (compact && desk.value && query.get('evidence') === '1') runNotice()
</script>

<template>
  <div class="restaurant" :class="{ compact }">
    <div class="sample-label">{{ compact ? '납품 샘플 점주 화면' : '딸깍으로 의뢰한 레스토랑 웹사이트 · 납품 시연용' }} <span>납품본 {{ build }}</span></div>
    <header v-if="!compact" class="restaurant-header">
      <div class="restaurant-wrap"><a href="#top" class="restaurant-logo"><Utensils :size="21" /> 트라토리아 소담</a><nav aria-label="샘플 이용 화면"><button type="button" :aria-pressed="!desk" @click="desk = false; announcement = ''">손님 화면</button><button type="button" :aria-pressed="desk" @click="desk = true; announcement = ''">점주 화면</button></nav></div>
    </header>
    <main class="restaurant-wrap" id="top">
      <template v-if="desk">
        <header class="desk-heading"><div><h1>오늘의 예약 관리</h1><p>예약 승인, 취소 상태와 안내 문자 발송 결과를 확인합니다.</p></div><button v-if="notices" type="button" class="sample-button" @click="runNotice">전날 안내 문자 발송 테스트</button></header>
        <label v-if="notices && !compact" class="sample-clock">시연 기준 시각 (KST) <select v-model="testClock"><option v-for="value in clocks" :key="value" :value="value">{{ value.replace('T', ' ') }}</option></select><small>시연 예약 방문일 {{ visitDate }} · 발송 기록은 이 화면에만 남습니다.</small></label>
        <ul class="bookings" aria-label="예약과 문자 발송 내역">
          <li v-for="row in bookings" :key="row.id" :data-booking="row.id"><div><b>{{ row.id }} · {{ row.guest }}</b><span>{{ row.at }} · {{ row.count }}명</span></div><span class="booking-status" :data-state="row.status">{{ label[row.status] }}</span><strong v-if="noticeRun" class="notice-status">{{ row.reminded ? '문자 발송됨' : '발송 대상 제외' }}</strong><div v-if="row.status === 'requested'" class="sample-actions"><button class="sample-button" type="button" @click="handleBooking(row, 'approved')">승인</button><button class="sample-button outline" type="button" @click="handleBooking(row, 'rejected')">거절</button></div></li>
        </ul>
      </template>
      <template v-else>
        <div class="restaurant-hero">
          <div><p class="sample-more"><MapPin :size="17" /> 서울 · 가상 매장</p><h1>저녁이 기다려지는<br>동네 이탈리안 식당.</h1><p>트라토리아 소담에서 생면 파스타와 작은 접시를 준비합니다. 메뉴를 고르고 방문 시간을 예약해 보세요.</p><button type="button" class="sample-button" @click="active = 'booking'">테이블 예약 <ArrowRight :size="18" /></button></div>
          <img :src="hero" alt="레스토랑의 가상 시연 이미지" width="1152" height="768">
        </div>
        <div class="sample-tabs" role="group" aria-label="메뉴 및 예약"><button type="button" :aria-pressed="active === 'menu'" @click="active = 'menu'">저녁 메뉴</button><button type="button" :aria-pressed="active === 'booking'" @click="active = 'booking'">예약 신청</button></div>
        <section v-if="active === 'menu'" class="sample-menu" aria-label="저녁 메뉴">
          <article v-for="dish in menu" :key="dish.name"><h2>{{ dish.name }}</h2><p>{{ dish.description }}</p><b>{{ dish.price }}</b></article>
        </section>
        <section v-else class="sample-booking">
          <form v-if="!current" @submit.prevent="createBooking">
            <h2><CalendarDays :size="22" /> 예약할 시간을 골라 주세요.</h2><p>시연 예약은 이름과 시간이 브라우저에서만 처리됩니다.</p>
            <label>예약 이름<input v-model="draft.guest" maxlength="32" required></label><label>방문 시간<select v-model="draft.at"><option>18:00</option><option>18:30</option><option>19:00</option></select></label><label>인원<input v-model.number="draft.count" type="number" min="1" max="6" required></label><label>현재부터 방문까지<select v-model.number="draft.hoursUntil"><option :value="cancellation + 2">취소 기한 전</option><option :value="cancellation">취소 기한과 같은 시각</option><option :value="cancellation - 1">취소 기한 후</option></select></label><button class="sample-button">예약 요청 <ChevronRight :size="18" /></button>
          </form>
          <article v-else><h2><ClipboardList :size="22" /> 예약 {{ current.id }}</h2><p>{{ current.guest }} · {{ current.at }} · {{ current.count }}명</p><strong>{{ label[current.status] }}</strong><p class="sample-more"><Clock3 :size="16" /> 방문 {{ cancellation }}시간 전까지 온라인으로 취소할 수 있어요.</p><button v-if="current.status === 'approved'" type="button" class="sample-button outline" @click="cancelBooking(current)">예약 취소</button></article>
        </section>
      </template>
      <p v-if="announcement" class="sample-result" role="status">{{ announcement }}</p>
    </main>
    <footer v-if="!compact" class="restaurant-wrap restaurant-footer">트라토리아 소담 · 가상 레스토랑 · 예약·문자 발송 시연</footer>
  </div>
</template>
