<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft, ArrowRight, CalendarDays, ClipboardList, Send, Sparkles, Store, Utensils, MessageSquare } from 'lucide-vue-next'
import { requestText } from '../studio-content'
import { availableFeatures, review, sendConsultation, answerCancellation, resetConsultation, handoffToPosting } from './model'
import { consultationExample, goTo, inJourney } from './journey'

const router = useRouter()
const input = ref('')
const thread = ref<HTMLElement | null>(null)
const draft = ref<HTMLElement | null>(null)
const error = ref('')
const canContinue = computed(() => Boolean(review.brief.title.trim()) && review.brief.features.length > 0)
const examples = [
  { name: '메뉴·예약 웹사이트', icon: Store, question: inJourney ? consultationExample : requestText },
  { name: '메뉴 소개만', icon: Utensils, question: '이탈리안 레스토랑 메뉴 소개 화면만 만들고 싶어요. 예약은 필요 없어요.' },
  { name: '예약 화면만', icon: CalendarDays, question: '레스토랑 온라인 예약 화면이 필요해요.' },
]
function send(text: string) {
  sendConsultation(text)
  input.value = ''
  scrollThread()
}
function sendOnEnter(event: KeyboardEvent) {
  if (event.isComposing || event.keyCode === 229 || event.shiftKey) return
  event.preventDefault()
  send(input.value)
}
function chooseLimit(value: string) {
  answerCancellation(value)
  scrollThread()
}
function scrollThread() {
  nextTick(() => { if (thread.value) thread.value.scrollTop = thread.value.scrollHeight })
}
function draftNext() {
  if (inJourney) {
    if (canContinue.value) router.push(goTo('/posting'))
    return
  }
  if (!handoffToPosting()) error.value = '초안을 넘길 수 없어요. 제목과 기능을 확인한 뒤 다시 시도해 주세요.'
}
</script>

<template>
  <div class="wrap route consult-page">
    <nav class="crumb" aria-label="페이지 경로"><RouterLink to="/" aria-label="홈으로"><ArrowLeft :size="16" /> 홈</RouterLink><span> / </span><span>의뢰 작성</span></nav>
    <header class="route-heading">
      <div><h1>AI 의뢰 상담</h1><p>만들고 싶은 것을 이야기하면 공고에 필요한 내용을 정리해요.</p></div>
      <button v-if="review.messages.length > 1" class="button text" type="button" @click="resetConsultation(); error = ''">상담 다시 시작</button>
    </header>
    <div class="consult-grid">
      <section class="panel chat-panel" aria-labelledby="chat-heading">
        <header class="panel-heading"><span class="soft-icon"><Sparkles :size="20" /></span><div><h2 id="chat-heading">딸깍 상담</h2><p>시연용 상담 응답</p></div></header>
        <div ref="thread" class="chat-thread" role="log" aria-live="polite" aria-label="상담 대화" tabindex="0">
          <div v-for="(message, index) in review.messages" :key="index" class="chat-message" :class="message.from">
            <div v-if="message.from === 'assistant'" class="assistant-avatar"><Sparkles :size="16" /></div>
            <div><span class="speaker">{{ message.from === 'owner' ? '의뢰인' : '딸깍 상담' }}</span><p>{{ message.message }}</p></div>
          </div>
          <div v-if="review.brief.features.includes('온라인 예약') && !review.cancelPolicy" class="quick-answer">
            <button class="inline-option" type="button" @click="chooseLimit('방문 2시간 전까지 직접 취소')">방문 2시간 전까지</button>
            <button class="inline-option" type="button" @click="chooseLimit('개발자와 취소 조건 협의')">개발자와 협의할게요</button>
          </div>
        </div>
        <div class="composer">
          <div class="suggestions" v-if="review.messages.length === 1">
            <button v-for="example in examples" :key="example.name" class="inline-option" type="button" @click="send(example.question)"><component :is="example.icon" :size="16" /> {{ example.name }}</button>
          </div>
          <form class="message-form" @submit.prevent="send(input)">
            <textarea v-model="input" aria-label="상담 메시지" placeholder="예. 전화 예약을 자주 놓쳐서 온라인으로 예약을 받고 싶어요." rows="2" @keydown.enter="sendOnEnter"></textarea>
            <button class="button primary send-button" type="submit" :disabled="!input.trim()" aria-label="메시지 보내기"><Send :size="19" /></button>
          </form>
          <details v-if="inJourney" class="consult-examples"><summary>기능 예시 보기</summary><div><a href="/sample/" target="_blank" rel="noopener">메뉴 소개</a><a href="/sample/?section=booking" target="_blank" rel="noopener">온라인 예약 화면</a><a href="/sample/?view=desk" target="_blank" rel="noopener">점주용 예약 관리</a></div></details>
          <button v-if="canContinue" class="button text draft-jump" type="button" @click="draft?.focus()">작성 중인 의뢰서 보기 <ArrowRight :size="17" /></button>
        </div>
      </section>
      <aside ref="draft" class="panel draft-panel" aria-labelledby="draft-heading" tabindex="-1">
        <header class="panel-heading"><span class="soft-icon neutral"><ClipboardList :size="20" /></span><div><h2 id="draft-heading">작성 중인 의뢰서</h2><p>내용을 직접 수정할 수 있어요.</p></div></header>
        <div class="draft-content">
          <label class="field-label">공고 제목<input v-model="review.brief.title" placeholder="상담을 시작하면 제목이 채워집니다."></label>
          <fieldset class="feature-fields"><legend>필요한 기능</legend>
            <label v-for="feature in availableFeatures" :key="feature" class="feature-toggle"><input v-model="review.brief.features" type="checkbox" :value="feature"> {{ feature }}</label>
          </fieldset>
          <label v-if="review.brief.features.includes('온라인 예약')" class="field-label">예약 취소 조건<input v-model="review.cancelPolicy" placeholder="개발자와 협의"></label>
          <div v-if="!review.cancelPolicy" class="draft-note"><MessageSquare :size="17" /><span>{{ review.brief.features.length ? '운영 조건은 공고를 올리기 전 수정할 수 있어요.' : '시연 예시를 선택하거나 메시지를 보내면 여기서 확인할 수 있어요.' }}</span></div>
        </div>
        <footer class="panel-actions"><p v-if="error" class="error" role="alert">{{ error }}</p><button class="button primary full" type="button" :disabled="!canContinue" @click="draftNext">공고 작성으로 이동 <ArrowRight :size="18" /></button></footer>
      </aside>
    </div>
  </div>
</template>
