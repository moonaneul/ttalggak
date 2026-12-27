<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, ClipboardCheck, ExternalLink, FileText, PackageCheck, Sparkles } from 'lucide-vue-next'
import { acceptDelivery, answerInspectionHelp, askInspectionHelp, goTo, inspectionContract, inspectionItems, inspectionReady, journey, latestContract, latestDelivery, participant, pendingRepair, recordInspection, requestRepair, sampleFor, submitDelivery } from './journey'
import RolePicker from './RolePicker.vue'
import WorkflowHeading from './WorkflowHeading.vue'
import ProjectNav from './ProjectNav.vue'

defineProps<{ inspection: boolean }>()
const router = useRouter()
const contract = computed(() => latestContract())
const delivered = computed(() => latestDelivery())
const items = computed(() => inspectionItems(delivered.value))
const basis = computed(() => inspectionContract(delivered.value))
const repair = computed(pendingRepair)
const checks = computed(() => delivered.value?.checks ?? {})
const submitEnabled = computed(() => journey.role === 'developer' && participant() && !!contract.value && (!delivered.value || !!repair.value) && !journey.accepted)
const canInspect = computed(() => journey.role === 'owner' && !!delivered.value && !repair.value && !journey.accepted)
const resultNames = { pass: '검수 통과', fail: '수정 필요', help: '확인 어려움' } as const
const passed = computed(() => items.value.filter(item => checks.value[item.id]?.status === 'pass').length)
const allPass = computed(() => !!delivered.value && inspectionReady(delivered.value))
const focusId = ref('notification')
const selected = computed(() => items.value.find(item => item.id === focusId.value) ?? items.value[0])
const selectedCheck = computed(() => selected.value ? checks.value[selected.value.id] : undefined)
const help = computed(() => delivered.value?.help.filter(entry => entry.itemId === selected.value?.id) ?? [])
const awaitingHelp = computed(() => help.value.some(entry => !entry.answer))
const observation = ref('')
const passWriting = ref(false)
const repairWriting = ref(false)
const evidenceComparison = ref(false)
const beforeDelivery = computed(() => journey.deliveries.find(item => item.withDemoDefect))
const canCompare = computed(() => !!(beforeDelivery.value && delivered.value && delivered.value.version > beforeDelivery.value.version))
const notes = ref('')
const evidence = ref('')
const correction = ref('')
const question = ref('')
const reply = ref('')
const replyEvidence = ref('')
watch([delivered, repair], ([, fix]) => {
  notes.value = fix ? (fix.itemId === 'notification' ? '취소 예약을 발송 대상에서 제외하도록 수정했습니다.' : '') : '메뉴, 예약, 점주 승인과 계약에서 합의한 기능을 구현했습니다.'
  evidence.value = fix ? (fix.itemId === 'notification' ? '납품 샘플 점주 화면에서 취소 예약 행이 발송 제외되는지 확인했습니다.' : '') : '납품 샘플에서 손님 예약 화면과 점주 확인 화면을 준비했습니다.'
}, { immediate: true })
watch([selected, delivered], () => {
  observation.value = selectedCheck.value?.observation ?? ''
  correction.value = ''
  question.value = ''
  reply.value = ''
  replyEvidence.value = ''
  passWriting.value = false
  repairWriting.value = false
}, { immediate: true })
function deliver() {
  if (!submitDelivery(notes.value, evidence.value)) return
  if (delivered.value && delivered.value.version > 1) goTo('/inspection')
}
function confirmInspection() {
  if (acceptDelivery()) goTo('/payment')
}
function openInspection() { router.push(goTo('/inspection')) }
function openPayment() { router.push(goTo('/payment')) }
function submitRepair() {
  const item = selected.value
  if (!item || !observation.value.trim() || !correction.value.trim()) return
  if (recordInspection(item.id, 'fail', observation.value) && requestRepair(item.id, correction.value)) repairWriting.value = false
}
function savePass(id: string) { if (recordInspection(id, 'pass', observation.value)) passWriting.value = false }
function changeResult(id: string, status: 'fail' | 'help') {
  if (recordInspection(id, status, '')) { passWriting.value = false; observation.value = '' }
}
function statusFor(id: string) {
  const check = checks.value[id]
  if (delivered.value?.help.some(entry => entry.itemId === id && !entry.answer)) return '답변 대기'
  return check ? resultNames[check.status] : '확인 전'
}
</script>

<template>
  <div class="wrap route journey-page">
    <WorkflowHeading v-if="inspection" :title="journey.accepted ? '재검수 완료' : '수정 요청과 재검수'" summary="같은 계약 기준으로 현재 납품본을 확인하고 결과를 기록합니다." section="납품 및 검수" />
    <WorkflowHeading v-else title="납품 및 AI 검수 안내" summary="개발자가 결과물과 확인 자료를 제출하고, 의뢰인이 계약 조건대로 확인합니다." section="납품 및 검수" />
    <RolePicker />
    <div v-if="delivered" class="project-band flow-band">
      <div><p>검수 기준 · 계약 v{{ delivered.contractVersion }}</p><h2>레스토랑 웹사이트 납품본 {{ delivered.version }}</h2></div>
      <div class="button-row"><span class="status">{{ journey.accepted ? '시연 검수 완료' : repair ? '수정 요청 전달됨' : delivered.version > 1 ? '재검수 진행' : '검수 진행' }}</span><a :href="sampleFor()" target="_blank" rel="noopener" class="button outline">납품 샘플 열기 <ExternalLink :size="17" /></a></div>
    </div>
    <ProjectNav />
    <div class="flow-split delivery-grid">
      <section class="panel workflow-panel">
        <header class="panel-heading"><span class="soft-icon"><PackageCheck :size="20" /></span><h2>{{ submitEnabled ? (delivered ? '수정본 제출' : '납품 제출') : '납품본과 확인 증빙' }}</h2></header>
        <form v-if="submitEnabled" @submit.prevent="deliver">
          <div class="flow-body flow-fields">
            <section v-if="repair" class="note-box flow-fields" aria-label="받은 수정 요청">
              <h3>{{ repair.title }} · 수정 요청 접수</h3>
              <p>계약 v{{ repair.contractVersion }} · 납품본 {{ repair.deliveryVersion }}</p>
              <p><b>관련 계약 조건</b> {{ repair.expected }}</p>
              <p><b>의뢰인이 확인한 결과</b> {{ repair.observation }}</p>
              <p><b>수정 범위</b> {{ repair.request }}</p>
            </section>
            <label class="field-label">구현 내용<textarea v-model="notes" rows="3" required></textarea></label>
            <label class="field-label">확인 증빙<textarea v-model="evidence" rows="3" required></textarea></label>
            <p>제출 기준 · 계약 v{{ contract?.version }} / 납품본 {{ (delivered?.version ?? 0) + 1 }}</p>
          </div>
          <footer class="flow-actions"><button class="button primary">{{ delivered ? '수정본 제출' : '납품 제출' }} <ArrowRight :size="18" /></button></footer>
        </form>
        <form v-else-if="inspection && canInspect && repairWriting && selected" class="flow-body flow-fields" @submit.prevent="submitRepair">
          <h3>수정 요청 · 계약 v{{ delivered?.contractVersion }} / 납품본 {{ delivered?.version }}</h3>
          <p>{{ selected.title }} · {{ selected.expected }}</p>
          <label class="field-label">실제 확인 결과<textarea v-model="observation" rows="2" required></textarea></label>
          <label class="field-label">수정할 내용<textarea v-model="correction" rows="2" required></textarea></label>
          <div class="button-row"><button class="button primary">수정 요청 제출</button><button class="button outline" type="button" @click="repairWriting = false">납품 화면 보기</button></div>
        </form>
        <div v-else-if="delivered" class="flow-body">
          <section v-if="inspection && canCompare" class="delivery-compare">
            <h3>수정 전후 증빙</h3><p>같은 예약 R-102의 방문 전날 문자 발송 결과를 비교합니다.</p>
            <button class="button outline" type="button" :aria-expanded="evidenceComparison" aria-controls="repair-evidence" @click="evidenceComparison = !evidenceComparison">{{ evidenceComparison ? '발송 결과 비교 닫기' : '발송 결과 나란히 보기' }}</button>
            <div v-if="evidenceComparison" id="repair-evidence" class="repair-pair">
              <figure><figcaption>수정 전 · 납품본 {{ beforeDelivery?.version }}</figcaption><iframe :src="sampleFor(beforeDelivery) + '&view=desk&compact=1&evidence=1'" title="수정 전 발송 결과"></iframe></figure>
              <figure><figcaption>수정 후 · 납품본 {{ delivered.version }}</figcaption><iframe :src="sampleFor() + '&view=desk&compact=1&evidence=1'" title="수정 후 발송 결과"></iframe></figure>
            </div>
          </section>
          <template v-if="!evidenceComparison">
            <p>{{ delivered.notes }}</p><div class="info-line"><FileText :size="17" /> {{ delivered.evidence }}</div>
            <iframe v-if="basis?.reminder" :key="delivered.version" :src="sampleFor() + '&view=desk&compact=1'" title="레스토랑 납품 샘플 점주 화면" class="sample-embed"></iframe>
          </template>
          <div v-if="journey.deliveries.length > 1" class="delivery-history">
            <h3>납품 이력</h3>
            <a v-for="item in journey.deliveries" :key="item.version" :href="sampleFor(item) + '&view=desk'" target="_blank" rel="noopener">납품본 {{ item.version }} · 계약 v{{ item.contractVersion }} <ExternalLink :size="14" /></a>
            <details v-for="prior in journey.deliveries.slice(0, -1)" :key="prior.version" class="note-box repair-history">
              <summary>납품본 {{ prior.version }} 검수 이력 · 계약 v{{ prior.contractVersion }}</summary>
              <div v-for="item in inspectionItems(prior)" :key="item.id">
                <p><b>{{ item.title }}</b> · {{ prior.checks[item.id] ? resultNames[prior.checks[item.id]!.status] : '확인 전' }}</p>
                <p v-if="prior.checks[item.id]?.observation">{{ prior.checks[item.id]?.checkedBy }} · {{ prior.checks[item.id]?.observation }}</p>
                <p v-for="(entry, index) in prior.help.filter(entry => entry.itemId === item.id)" :key="index">{{ entry.question }} · {{ entry.answer || '답변 대기' }} {{ entry.evidence }}</p>
              </div>
            </details>
            <details v-for="item in journey.repairs" :key="item.deliveryVersion" class="note-box repair-history">
              <summary>납품본 {{ item.deliveryVersion }} 수정 기록 · 계약 v{{ item.contractVersion }}</summary>
              <p><b>{{ item.title }}</b> · 수정 필요</p>
              <p>{{ item.observation }}</p><p>{{ item.request }}</p>
              <p v-if="item.revisedVersion">보완본 · 납품본 {{ item.revisedVersion }}</p>
            </details>
          </div>
        </div>
        <div v-else class="flow-body"><p>개발자가 납품을 제출하면 확인 자료가 표시됩니다.</p></div>
      </section>
      <aside class="panel workflow-panel">
        <header class="panel-heading"><span class="soft-icon neutral"><Sparkles :size="20" /></span><div><h2>계약을 기준으로 확인</h2><p>시연용 AI 검수 안내 · 계약 v{{ basis?.version }} · {{ submitEnabled ? '납품 준비' : '결과는 의뢰인이 기록합니다.' }}</p></div></header>
        <div v-if="(delivered || submitEnabled) && participant()" class="flow-body">
          <div class="inspection-summary"><b>{{ submitEnabled ? '제출 전 확인할 기준 ' + items.length + '개' : items.length + '개 항목 중 ' + passed + '개 통과' }}</b><span>{{ submitEnabled ? '의뢰인에게 전달할 결과물과 확인 자료를 준비하세요.' : inspection ? '확인한 결과를 직접 기록할 수 있어요.' : '납품본에서 확인할 순서와 결과를 먼저 살펴보세요.' }}</span></div>
          <div class="inspection-picker" role="group" aria-label="계약 검수 항목">
            <button v-for="item in items" :key="item.id" type="button" class="inline-option" :data-criterion="item.id" :aria-pressed="selected?.id === item.id" @click="focusId = item.id">
              {{ item.title }}<small v-if="!submitEnabled">{{ statusFor(item.id) }}</small>
            </button>
          </div>
          <section v-if="selected" class="inspection-item" aria-label="선택한 검수 항목">
            <h3>{{ selected.title }}</h3>
            <p class="muted">{{ selected.basis }}</p><p><b>준비</b> {{ selected.prepare }}</p><p><b>실행</b> {{ selected.action }}</p><p class="expected"><b>기대 결과</b> {{ selected.expected }}</p>
            <p v-if="selectedCheck?.observation && !submitEnabled"><b>실제 확인 · {{ selectedCheck.checkedBy }}</b> {{ selectedCheck.observation }}</p>
            <a v-if="delivered && !submitEnabled" class="evidence-link" :href="sampleFor() + selected.route" target="_blank" rel="noopener">선택한 항목의 납품 화면 열기 <ExternalLink :size="14" /></a>
            <div v-if="inspection && canInspect && !awaitingHelp" class="button-row item-buttons" role="group" :aria-label="selected.title + ' 검수 결과'">
              <button class="inline-option" type="button" @click="passWriting = true; repairWriting = false">검수 통과</button>
              <button class="inline-option" type="button" @click="changeResult(selected.id, 'fail')">수정 필요</button>
              <button class="inline-option" type="button" @click="changeResult(selected.id, 'help'); repairWriting = false">확인 어려움</button>
            </div>
            <form v-if="inspection && canInspect && passWriting" class="flow-fields" @submit.prevent="savePass(selected.id)">
              <label class="field-label">실제 확인 내용<textarea v-model="observation" rows="2" required></textarea></label>
              <button class="button outline form-button">확인 내용 저장</button>
            </form>
            <button v-if="inspection && canInspect && selectedCheck?.status === 'fail' && !passWriting && !repairWriting" type="button" class="button outline form-button" @click="repairWriting = true">수정 요청 작성</button>
            <details v-if="inspection && help.length && selectedCheck?.status !== 'help'" class="note-box">
              <summary>이 항목의 확인 도움 기록</summary>
              <p v-for="(entry, index) in help" :key="index">{{ entry.question }} · {{ entry.answer }} {{ entry.evidence }}</p>
            </details>
            <div v-if="inspection && selectedCheck?.status === 'help'" class="note-box flow-fields">
              <h3>확인 도움</h3><p>계약 v{{ basis?.version }} · 납품본 {{ delivered?.version }} · {{ selected.title }}</p>
              <div v-for="(entry, index) in help" :key="index"><p>{{ entry.question }}</p><p v-if="entry.answer" class="quote-line answer">{{ entry.answer }}</p><p v-if="entry.evidence">확인 자료 · {{ entry.evidence }}</p></div>
              <p v-if="awaitingHelp" role="status">개발자 답변 대기</p>
              <p v-else-if="help.length">답변을 읽고 직접 다시 확인한 뒤 결과를 기록해 주세요.</p>
              <form v-if="canInspect && !awaitingHelp && !passWriting" class="flow-fields" @submit.prevent="askInspectionHelp(selected.id, question)"><label class="field-label">확인할 내용<textarea v-model="question" rows="2" required></textarea></label><button class="button outline form-button">검수 도움 요청</button></form>
              <form v-if="journey.role === 'developer' && awaitingHelp && !journey.accepted && !repair" class="flow-fields" @submit.prevent="answerInspectionHelp(selected.id, reply, replyEvidence)"><label class="field-label">확인 방법 답변<textarea v-model="reply" rows="2" required></textarea></label><label class="field-label">확인 자료 메모<input v-model="replyEvidence"></label><button class="button outline form-button">설명과 증빙 추가</button></form>
            </div>
          </section>
          <div class="note-box inspection-limit">
            <p v-if="basis?.features.includes('문자 안내')"><b>범위 추가 확인</b> 계약은 ‘문자 안내’를 포함합니다. 승인·거절 결과 문자는 최초 상담 요청으로, 구체적인 발송 범위는 양측이 확인해야 합니다.</p>
            <p v-if="basis?.reminder"><b>운영 미검증</b> 시연 시계와 발송 기록으로 확인합니다. 운영 자동 실행·실제 SMS·새로고침 이후 중복 방지는 별도 검증입니다.</p>
          </div>
          <p v-if="repair && journey.role === 'owner'" class="info-line">수정 요청을 전달했습니다. 보완본이 오면 계약 v{{ repair.contractVersion }}로 다시 검수합니다.</p>
        </div>
        <footer class="flow-actions">
          <button v-if="delivered && !inspection" class="button primary" type="button" @click="openInspection">납품본 검수하기 <ArrowRight :size="17" /></button>
          <button v-if="inspection && canInspect" class="button primary" type="button" :disabled="!allPass" @click="confirmInspection"><ClipboardCheck :size="17" /> 시연 검수 완료로 기록 ({{ passed }}/{{ items.length }})</button>
          <button v-if="inspection && journey.accepted" class="button primary" type="button" @click="openPayment">지급 기록으로 이동 <ArrowRight :size="17" /></button>
        </footer>
      </aside>
    </div>
    <p v-if="journey.error" class="error flow-error" role="alert">{{ journey.error }}</p>
  </div>
</template>
