/** Read-only UI boundary. Java remains the authority for authorization/facts/citations. */
export const topicLabels = {
  SCOPE: '개발 범위', PAYMENT: '계약 금액·지급', SCHEDULE: '개발 일정', ACCEPTANCE: '납품·검수',
  CHANGE: '변경 계약', DEFECT: '하자보수', IP: '저작권·지식재산권', PRIVACY: '개인정보',
  CONFIDENTIALITY: '비밀유지', TERMINATION: '계약 해제·해지', DAMAGES: '손해배상', DISPUTE: '분쟁 해결',
} as const
export type Topic = keyof typeof topicLabels
export type Guard = { workspaceId: string; revisionId: string; rowVersion: number; stateEpoch: number; snapshotHash: string }
export type ScopeItem = {
  requirementId:string; title:string; text:string; scopeType:'INCLUDED'|'EXCLUDED'|'DEFERRED'
  additionalAmountWon:number; additionalDays:number
  source:{ id:string; direct:boolean; title:string; text:string; scope:string|null; answer:string|null }
  changed:boolean
}
export type Citation = {
  citation_id: string; law_name: string; article_no: number; article_branch: number; title: string
  effective_on: string; article_effective_on: string | null; mst: string; source_url: string
  fragments: { locator: string; official_label: string; node_kind: string; original_text: string; fragment_sha256: string }[]
}
export type EvidenceTopic = { topic: Topic; candidates: Citation[] }
type ConditionSource = { law: Citation; passages: { label: string; text: string }[] }
export type ConditionGuide = { question: string; limit: string; sources: ConditionSource[] }
type GuideRule = { question: string; limit: string; digest: string; refs: [string,string[]][] }
// These notes explain prerequisites, independently of Qwen's fact-only checks.
const conditions: Partial<Record<Topic, GuideRule>> = {
  SCOPE: {
    question: '어떤 결과물을 완성하면 보수를 지급하기로 했나요?',
    limit: '일의 완성과 그 결과에 대한 보수를 약정했는지 확인하세요. 도급에 해당하는지와 세부 작업의 포함 여부는 별도로 검토해야 해요.',
    refs: [['001706:664',['A0664.00']]],
    digest: '0e4c6c46f6c5b5be7fbccb9b629fcb264ca3b0d8b1177b3b4e63ea0e36df08d6',
  },
  SCHEDULE: {
    question: '납품 기한은 특정 날짜인가요, 어떤 조건이 충족되는 날인가요?',
    limit: '기한의 종류에 따라 지체책임의 시작 시점이 달라질 수 있어요. 기한이 없다면 이행 요청을 받은 시점도 확인하세요. 착수일만으로 지체 여부를 정할 수 없어요.',
    refs: [['001706:387',['A0387.00/P0001','A0387.00/P0002']]],
    digest: 'f189bafd4a60a2805ac275b9e23e11239458f8d112bdb4baf8bdd8bd5f3a783e',
  },
  ACCEPTANCE: {
    question: '하도급법상 원사업자와 수급사업자 사이의 위탁 거래에 해당하나요?',
    limit: '당사자의 지위와 위탁 유형을 먼저 확인하세요. 적용 대상이라면 양측이 객관적이고 공정한 검사 기준과 방법을 협의했는지 살펴보세요. 계약상 검수 기간은 따로 확인해야 해요.',
    refs: [['001590:9',['A0009.00/P0001']]],
    digest: '9b9ecddf5b97e69748fdb7b3b1cb2175e87673126c460c29c99d08bcdc6730ac',
  },
  CHANGE: {
    question: '업무 범위가 바뀔 때 금액과 기간을 어떻게 조정하기로 했나요?',
    limit: '소프트웨어 진흥법상 소프트웨어사업 계약에 해당하는지 확인하세요. 해당한다면 과업 변경 절차와 금액·기간 변경 절차가 계약서에 각각 명시됐는지 살펴보세요. 추가 비용은 자동으로 정해지지 않아요.',
    refs: [['000751:38',['A0038.00/P0002']],['003989:30',['A0030.00/I0002','A0030.00/I0003']]],
    digest: '88c99c93abc6e900d86980776a25381b1bfcdcebdf60c2cc51c164a27ee8b0c3',
  },
  CONFIDENTIALITY: {
    question: '비공개 자료에 독립된 경제적 가치가 있고 실제로 비밀로 관리했나요?',
    limit: '계약에서 비밀로 지정한 자료가 법률상 영업비밀인지 따로 확인하세요. 공개 여부와 관리 방식, 업무상 유용성을 살펴보고 반환·폐기 절차는 계약에서 확인하세요.',
    refs: [['000308:2',['A0002.00/I0002']]],
    digest: '5e5a08df9fc2bf3324be7194dbaee34aca08a6b94daf3e258ed10f22b6c42d9a',
  },
  TERMINATION: {
    question: '계약 종료 사유가 해제인지 해지인지 확인했나요?',
    limit: '아래 조항은 계약을 해제한 경우의 원상회복에 관한 내용이에요. 해지나 합의 종료에 그대로 적용하지 마세요. 이미 제공한 작업, 받은 대금과 제삼자의 권리는 전문가와 확인하세요.',
    refs: [['001706:548',['A0548.00/P0001']]],
    digest: '8a3e5e10d01c8507f0d62948deb6199bd090bd7ab8420a895e7766fdec8dda14',
  },
}
const reviewedDates = new Map([
  ['2026-12-21','4057fae47e7a4103bad6c78f79588c403856970c4cfc6d029939e8ead2a237e4'],
  ['2026-12-22','46dd655e36d6a7d7290077fe81486fb90790a9b3339267032801f976b94cae46'],
  ['2026-12-23','e7b33c0665f081e40cb07ff9ede8e5804ee9148add01cd1f233854a68ebb20fa'],
])

async function shaJson(value: unknown): Promise<string> {
  const bytes = new TextEncoder().encode(JSON.stringify(value))
  const digest = new Uint8Array(await globalThis.crypto.subtle.digest('SHA-256',bytes))
  return Array.from(digest,b=>b.toString(16).padStart(2,'0')).join('')
}

// The launcher supplies sorted, public version metadata. Reproduce both the
// known snapshot and the requested day's digest independently of the response.
export async function matchesDailyProof(day: string, pin: string, encoded?: string): Promise<boolean> {
  const anchor = '2026-12-23'
  if (!encoded || !date(day) || day < anchor) return false
  try {
    const { plan, current } = JSON.parse(encoded)
    if ('as_of_kst' in plan) return false
    const derive = async (d: string) => shaJson({as_of_kst:d, current,
      plan_sha256:await shaJson({as_of_kst:d, ...plan})})
    return await derive(anchor) === reviewedDates.get(anchor) && await derive(day) === pin
  } catch { return false }
}

/** undefined for ordinary topics, null to withhold the entire guide on missing or altered evidence. */
export async function conditionGuide(group: EvidenceTopic, asOf: string, snapshot: string): Promise<ConditionGuide|null|undefined> {
  const rule = conditions[group.topic]
  if (!rule) return undefined
  if (!globalThis.crypto?.subtle) return null
  const proof = import.meta.env?.VITE_LEGAL_PROOF
  if (proof ? !await matchesDailyProof(asOf,snapshot,proof) : reviewedDates.get(asOf) !== snapshot) return null
  const sources: ConditionSource[] = []
  const rows: unknown[][] = []
  for (const [key,locations] of rule.refs) {
    const matches = group.candidates.filter(a=>a.citation_id===key)
    if (matches.length!==1) return null
    const law = matches[0]
    const row: unknown[] = [key,law.law_name,law.article_no,law.article_branch,law.title,law.mst,
      law.effective_on,law.article_effective_on,law.source_url]
    const passages = []
    for (const locator of locations) {
      const found = law.fragments.filter(f=>f.locator===locator)
      if (found.length!==1) return null
      const f = found[0]
      row.push([locator,f.node_kind,f.official_label,f.original_text,f.fragment_sha256])
      passages.push({label:excerptLabel(f.node_kind,f.official_label),text:f.original_text})
    }
    rows.push(row)
    sources.push({law,passages})
  }
  try {
    if (await shaJson(rows)!==rule.digest) return null
  } catch { return null }
  return {question:rule.question,limit:rule.limit,sources}
}
type Inspection = {
  start: string; reviewDays: number; recheckDays: number
  criteria: {
    criterionId: string; requirementId: string; title: string; inspector: string; required: boolean
    method: string; expectedResult: string; environmentJson: string
  }[]
}
export type ContractPreviewView = {
  inspection: Inspection | null
  baseAmountWon:number; baseDurationDays:number; agreedStart:boolean
  clauseSources: Record<ClauseTask,string>
  payment: { clause: string; dueDate: string | null } | null
  basisDigest: string; snapshot: string
  guard: Guard; amountWon: number; durationDays: number; items: ScopeItem[]; unresolved: string[]
  agreementState: 'SAVED_DRAFT_TERMS' | 'DRAFT_TERMS_INCOMPLETE'; asOfKst: string; topics: EvidenceTopic[]
}

const hex = (value: unknown): value is string => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
const id = (value: unknown): value is string => typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value)
const date = (value: unknown): value is string => typeof value === 'string' && /^[0-9]{4}-\d{2}-\d{2}$/.test(value) &&
  !value.startsWith('0000') && Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0,10) === value
const integer = (value: unknown): value is number => typeof value === 'number' && Number.isSafeInteger(value) && value >= 0
const record = (value: unknown): Record<string, unknown> => {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) throw new Error('Invalid contract preview shape')
  return value as Record<string, unknown>
}
const string = (value: unknown): string => { if (typeof value !== 'string') throw new Error('Invalid text'); return value }
const list = (value: unknown): unknown[] => { if (!Array.isArray(value)) throw new Error('Invalid list'); return value }
function equalGuard(value: unknown, expected: Guard) {
  const g = record(value)
  if (g.workspaceId !== expected.workspaceId || g.revisionId !== expected.revisionId ||
      g.rowVersion !== expected.rowVersion || g.stateEpoch !== expected.stateEpoch || g.snapshotHash !== expected.snapshotHash) {
    throw new Error('Contract preview version mismatch')
  }
}
export function validGuard(g: Guard): boolean {
  return id(g.workspaceId) && id(g.revisionId) && integer(g.rowVersion) && integer(g.stateEpoch) && hex(g.snapshotHash)
}

export function officialSource(value: string, mst: string, effective: string): string | undefined {
  const exact = `https://www.law.go.kr/DRF/lawService.do?target=eflaw&type=XML&MST=${mst}&efYd=${effective.replaceAll('-', '')}`
  return /^[0-9]+$/.test(mst) && date(effective) && value === exact ? value : undefined
}

function nonblank(value: unknown): string {
  const text = string(value)
  if (!text.trim()) throw new Error('Blank saved condition')
  return text
}

function readInspection(schedule: Record<string,unknown>, raw: unknown, items: ScopeItem[]): Inspection {
  const { reviewStartRule, explicitReviewDate, reviewDays, recheckDays } = schedule
  if (!integer(reviewDays) || reviewDays < 1 || reviewDays > 3650 ||
      !integer(recheckDays) || recheckDays < 1 || recheckDays > 3650) throw new Error('Invalid inspection period')
  let start: string
  if (reviewStartRule === 'EXPLICIT_DATE' && date(explicitReviewDate)) start = explicitReviewDate
  else if (reviewStartRule === 'SUBMISSION' && explicitReviewDate === null) start = '납품 제출일'
  else if (reviewStartRule === 'ACCESS_CONFIRMED' && explicitReviewDate === null) start = '접근 확인일'
  else throw new Error('Invalid inspection start')

  const included = new Map(items.filter(i=>i.scopeType==='INCLUDED').map(i=>[i.requirementId,i.title]))
  const covered = new Set<string>(), ids = new Set<string>()
  const inspectors = new Map([['CLIENT','의뢰인'],['DEVELOPER','개발자'],['EXTERNAL_REPORT','외부 검수 자료']])
  const criteria = list(raw).map(value=>{
    const c = record(value)
    const title = included.get(string(c.requirementId))
    const inspector = inspectors.get(string(c.inspectorType))
    if (!id(c.criterionId) || ids.has(c.criterionId) || !title || !inspector || typeof c.required !== 'boolean')
      throw new Error('Invalid inspection criterion')
    const requirementId = string(c.requirementId)
    ids.add(c.criterionId)
    covered.add(requirementId)
    return {criterionId:c.criterionId,requirementId,title,inspector,required:c.required,
      method:nonblank(c.method),expectedResult:nonblank(c.expectedResult),environmentJson:nonblank(c.environmentJson)}
  })
  if (!included.size || covered.size !== included.size) throw new Error('Missing inspection criteria')
  return {start,reviewDays,recheckDays,criteria}
}

/** Return only the display fields; no raw response cache or legal conclusions. */
export function readContractPreview(value: unknown, expected: Guard): ContractPreviewView {
  return readEnvelope(value, expected, false)
}

function readEnvelope(value: unknown, expected: Guard, paymentMode: boolean | 'clause'): ContractPreviewView {
  if (!validGuard(expected)) throw new Error('Invalid contract version')
  const root = record(value)
  if (root.schemaVersion !== 'contract-intelligence-handoff-v1' || root.task !== 'CONTRACT_INTELLIGENCE' ||
      (paymentMode === 'clause' ? root.status !== 'CLAUSE_REVIEW_ONLY' : paymentMode ? root.status !== 'PAYMENT_REVIEW_ONLY' : root.status !== 'PREVIEW_ONLY_MODEL_NOT_CONFIGURED' || root.modelCalled !== false) || root.allowCommit !== false) {
    throw new Error('Unexpected contract preview mode')
  }
  const preview = record(root.preview); const legal = record(root.legalEvidence)
  equalGuard(preview.guard, expected); equalGuard(legal.guard, expected)
  if (preview.schemaVersion !== 'contract-intelligence-preview-v1' || preview.status !== 'DRAFT_ONLY_REQUIRES_USER_REVIEW' ||
      preview.legalReviewStatus !== 'NOT_EXECUTED' || preview.externalTransfer !== 'PROHIBITED' ||
      legal.schemaVersion !== 'contract-intelligence-legal-evidence-v1' || legal.status !== 'TOPIC_CANDIDATES_ONLY' ||
      legal.legalDecision !== 'NOT_EXECUTED' || legal.externalTransfer !== 'PROHIBITED' ||
      !hex(preview.basisDigest) || legal.basisDigest !== preview.basisDigest || !hex(legal.snapshotSha256) || !date(legal.asOfKst)) {
    throw new Error('Unexpected legal review state')
  }
  const agreementState = preview.agreementState
  if (agreementState !== 'DRAFT_TERMS_INCOMPLETE' && agreementState !== 'SAVED_DRAFT_TERMS') throw new Error('Unknown agreement state')
  const facts = record(preview.facts)
  if (!integer(facts.amountWon) || facts.amountWon === 0 || !integer(facts.durationDays) || facts.durationDays === 0) throw new Error('Invalid saved amounts')
  const items: ScopeItem[] = list(facts.items).map(value => {
    const i = record(value); const scopeType = i.scopeType
    if (!id(i.requirementId) || typeof scopeType !== 'string' || !['INCLUDED','EXCLUDED','DEFERRED'].includes(scopeType)) throw new Error('Invalid requirement')
    if(!integer(i.additionalAmountWon)||!integer(i.additionalDays)) throw new Error('Invalid scope adjustments')
    const origin=record(i.origin), original=record(origin.sourceItem)
    const direct=origin.postingItemId===null
    const sourceId=string(original.sourceId)
    if(!sourceId.trim() || (direct ? origin.draftItemId!==sourceId || original.scopeState!==null :
        !id(sourceId) || origin.postingItemId!==sourceId || origin.draftItemId!==null || typeof original.scopeState!=='string'))
      throw new Error('Wrong requirement source')
    const source={ id:sourceId,direct,title:string(original.title),text:string(original.text),
      scope:direct?null:string(original.scopeState),answer:origin.originalAnswerText===null?null:string(origin.originalAnswerText) }
    const changed=source.title!==i.title || source.text!==i.text ||
      (source.scope!==null && source.scope.toUpperCase()!==scopeType)
    return { requirementId: i.requirementId, title: string(i.title), text: string(i.text), scopeType: scopeType as ScopeItem['scopeType'],
      additionalAmountWon:i.additionalAmountWon, additionalDays:i.additionalDays,source,changed }
  })
  if (items.length === 0 || new Set(items.map(i => i.requirementId)).size !== items.length ||
      new Set(items.map(i=>i.source.id)).size!==items.length || items.some(i=>i.source.direct!==items[0].source.direct))
    throw new Error('Invalid requirements')
  if(!integer(facts.baseAmountWon)||!integer(facts.baseDurationDays)||
      items.reduce((sum,i)=>sum+i.additionalAmountWon,facts.baseAmountWon)!==facts.amountWon||
      items.reduce((sum,i)=>sum+i.additionalDays,facts.baseDurationDays)!==facts.durationDays) throw new Error('Unreconciled adjustments')
  const unresolved = list(preview.unresolved).map(string)
  const missing = items.filter(i=>i.scopeType==='DEFERRED').map(i=>'requirement:'+i.requirementId)
  if (agreementState === 'DRAFT_TERMS_INCOMPLETE') {
    if (facts.schedule !== null || list(facts.criteria).length || list(facts.payments).length ||
        Object.keys(record(facts.savedTerms)).length) throw new Error('Unexpected unsaved conditions')
    missing.push('schedule','acceptanceCriteria','paymentTerms','additionalCosts','cancellationClause',
      'defectSupportClause','paymentClause','sourceCodeClause')
  } else if (missing.length) throw new Error('Unresolved scope in saved draft')
  const actual = new Set(unresolved)
  if (actual.size !== unresolved.length || missing.length !== unresolved.length || missing.some(key=>!actual.has(key)))
    throw new Error('Inconsistent unresolved conditions')
  const seen = new Set<string>()
  const topics: EvidenceTopic[] = list(legal.topics).map(value => {
    const t = record(value); const topic = string(t.topic)
    if (!Object.hasOwn(topicLabels, topic) || seen.has(topic) || t.applicability !== 'UNVERIFIED') throw new Error('Invalid legal topic')
    seen.add(topic)
    const candidates = list(t.candidates).map(value => {
      const c = record(value)
      if (c.applicability !== 'UNVERIFIED' || !integer(c.article_no) || !integer(c.article_branch) || !date(c.effective_on) ||
          (c.article_effective_on !== null && !date(c.article_effective_on))) throw new Error('Invalid law version')
      const source = officialSource(string(c.source_url), string(c.mst), c.effective_on)
      if (!source || c.effective_on > (legal.asOfKst as string) || (c.article_effective_on && c.article_effective_on > (legal.asOfKst as string))) throw new Error('Invalid source reference')
      const fragments = list(c.fragments).map(value => {
        const f = record(value)
        if (!hex(f.fragment_sha256)) throw new Error('Invalid excerpt')
        return { locator: string(f.locator), official_label: string(f.official_label), node_kind: string(f.node_kind), original_text: string(f.original_text), fragment_sha256: f.fragment_sha256 }
      })
      if (fragments.length === 0) throw new Error('Missing law text')
      return { citation_id: string(c.citation_id), law_name: string(c.law_name), article_no: c.article_no,
        article_branch: c.article_branch, title: string(c.title), effective_on: c.effective_on,
        article_effective_on: c.article_effective_on, mst: string(c.mst), source_url: source, fragments }
    })
    if (candidates.length > 5 || new Set(candidates.map(c => c.citation_id)).size !== candidates.length ||
        t.retrievalStatus !== (candidates.length ? 'CANDIDATES_REQUIRE_REVIEW' : 'NEEDS_REVIEW')) throw new Error('Invalid candidate set')
    return { topic: topic as Topic, candidates }
  })
  if (seen.size !== Object.keys(topicLabels).length) throw new Error('Missing legal topics')
  let payment = null
  if (agreementState === 'SAVED_DRAFT_TERMS') {
    const payments = list(facts.payments)
    const row = record(payments[0])
    const clause = string(record(facts.savedTerms).paymentClause)
    if (payments.length !== 1 || !clause.trim() || row.conditionText !== clause || row.amountWon !== facts.amountWon ||
        (row.dueDate !== null && !date(row.dueDate))) throw new Error('Invalid payment terms')
    payment = { clause, dueDate: row.dueDate }
  }
  const terms = payment ? record(facts.savedTerms) : {}
  const code = string(terms.sourceCodeClause ?? '')
  const schedule=payment ? record(facts.schedule) : {}
  const agreedStart=schedule.startMode==='AGREED_START'
  if(payment && (agreedStart ? schedule.startDate!==null || schedule.deliveryDueDate!==null :
      schedule.startMode!=='FIXED_DATE' || !date(schedule.startDate) || !date(schedule.deliveryDueDate) ||
      Date.parse(schedule.deliveryDueDate)-Date.parse(schedule.startDate)!==facts.durationDays*86400000)) throw new Error('Invalid work dates')
  const inspection = payment ? readInspection(schedule,facts.criteria,items) : null
  const labels={INCLUDED:'포함',EXCLUDED:'제외',DEFERRED:'미정'}
  const rows=Object.keys(terms).sort().map(k=>string(terms[k]))
  for(const i of items) if(i.scopeType==='INCLUDED') rows.push(i.title+'\n'+i.text)
  const matching=(pattern:RegExp)=>payment ? rows.filter(row=>pattern.test(row)).join('\n\n') : ''
  const clauseSources = { IP_TRANSFER:code, IP_LICENSE:code, DEFECT:string(terms.defectSupportClause ?? ''),
    PRIVACY:matching(/개인정보|개인 정보|개인식별|연락처|전화번호|이메일|회원정보/),
    CONFIDENTIALITY:matching(/기밀|영업비밀|비밀|비공개|외부 공개|외부 유출|NDA/),
    DAMAGES:matching(/손해배상|손해 배상|배상책임|배상 책임|위약금|손해를 배상/),
    DISPUTE:matching(/분쟁|관할법원|관할 법원|합의관할|중재|소송/),
    WORK_SCOPE:items.map(i=>'['+labels[i.scopeType]+'] '+i.title+' · '+i.text).join('\n'),
    WORK_DATES:payment ? (agreedStart?'착수일 별도 합의':'착수일 '+schedule.startDate+' · 납품 예정일 '+schedule.deliveryDueDate)+' · 개발 기간 '+facts.durationDays+'일' : '',
    AMENDMENT:string(terms.additionalCosts ?? ''), EXIT_TERMS:string(terms.cancellationClause ?? ''),
    ACCEPTANCE:inspection ? inspection.criteria.map(c => c.method+' → '+c.expectedResult).join('\n') : '' }
  return { payment, inspection, clauseSources, basisDigest: preview.basisDigest, snapshot: legal.snapshotSha256, guard: { ...expected }, amountWon: facts.amountWon, durationDays: facts.durationDays,
    baseAmountWon:facts.baseAmountWon, baseDurationDays:facts.baseDurationDays,agreedStart,
    items, unresolved, agreementState, asOfKst: legal.asOfKst, topics }
}

export function unresolvedLabel(key: string, items: ScopeItem[]): string {
  const labels: Record<string,string> = { schedule: '개발·검수 일정', acceptanceCriteria: '검수 기준', paymentTerms: '지급 조건',
    paymentClause: '지급 조항', additionalCosts: '추가 비용', sourceCodeClause: '소스코드·권리', defectSupportClause: '하자보수', cancellationClause: '계약 해제·해지' }
  if (key.startsWith('requirement:')) return items.find(i => i.requirementId === key.slice('requirement:'.length))?.title ?? '미정 요구사항'
  return Object.hasOwn(labels,key) ? labels[key] : '확인 필요 조건'
}

/** Number only what the official excerpt labels, never the storage sequence. */
export function excerptLabel(kind: string, label: string): string {
  const value = label.trim()
  if (kind === 'PARAGRAPH') {
    const circled = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳'
    const n = value.length === 1 ? circled.indexOf(value) + 1 : 0
    if (n) return ' 제' + n + '항'
    if (/^[1-9][0-9]*$/.test(value)) return ' 제' + value + '항'
  }
  if (kind === 'ITEM' && /^[1-9][0-9]*[.]?$/.test(value)) return ' 제' + value.replace('.', '') + '호'
  if (kind === 'SUBITEM' && /^[가-힣][.]?$/.test(value)) return ' ' + value.replace('.', '') + '목'
  return ''
}

export type PaymentReview = {
  status: 'RUNNING' | 'HELD' | 'REVIEW_REQUIRED'
  question: string | null
  application: string | null
  excerpts: { law: Citation; locator: string; label: string; text: string }[]
  crossReference?: { law: Citation; text: string } | null
}

// This is a separate statutory cross-reference, never an extra model citation.
function paymentContext(source: Citation, before?: EvidenceTopic, after?: EvidenceTopic) {
  const find = (topic?: EvidenceTopic) => topic?.candidates.find(c => c.citation_id === '001706:665' &&
    c.article_no === 665 && c.article_branch === 0 && c.law_name === '민법' &&
    c.mst === source.mst && c.effective_on === source.effective_on && c.source_url === source.source_url)
  const law = find(before)
  const current = find(after)
  if (!law || !current || law.article_effective_on !== current.article_effective_on) return null
  const paragraph = (c: Citation) => c.fragments.filter(f => f.locator === 'A0665.00/P0002')
  const [ref] = paragraph(law)
  const [next] = paragraph(current)
  if (paragraph(law).length !== 1 || paragraph(current).length !== 1 ||
      ref.node_kind !== 'PARAGRAPH' || ref.official_label !== '②' ||
      next.node_kind !== ref.node_kind || next.official_label !== ref.official_label ||
      ref.fragment_sha256 !== next.fragment_sha256 || ref.original_text !== next.original_text ||
      !ref.original_text.replace(/\s/g,'').includes('제656조제2항의규정을준용한다')) return null
  return { law, text:ref.original_text }
}

export function readPaymentReview(value: unknown, previous: ContractPreviewView): PaymentReview {
  const view = readEnvelope(value, previous.guard, true)
  const root = record(value)
  const review = record(root.paymentReview)
  const status = review.status
  const timing = record(review.timing)
  if (!view.payment || JSON.stringify(view.items)!==JSON.stringify(previous.items) ||
      JSON.stringify(view.inspection)!==JSON.stringify(previous.inspection) ||
      view.basisDigest !== previous.basisDigest || view.snapshot !== previous.snapshot ||
      view.asOfKst !== previous.asOfKst || view.payment.clause !== previous.payment?.clause ||
      view.payment.dueDate !== previous.payment?.dueDate || view.amountWon !== previous.amountWon ||
      view.durationDays !== previous.durationDays || timing.dueDate !== view.payment.dueDate ||
      review.basisDigest !== view.basisDigest || review.snapshotSha256 !== view.snapshot ||
      review.topic !== 'PAYMENT' || review.allowCommit !== false || review.legalValidity !== 'NOT_DETERMINED' ||
      !['RUNNING','HELD','REVIEW_REQUIRED'].includes(string(status)) || root.modelCalled !== (status !== 'RUNNING')) {
    throw new Error('Invalid payment review')
  }
  const refs = list(review.citations)
  if (status === 'HELD' || status === 'RUNNING') {
    if (refs.length || review.question !== null || review.applicationCheck !== null) throw new Error('Premature output')
    return { status, question:null, application:null, excerpts:[] }
  }
  const question = string(review.question)
  const application = string(review.applicationCheck)
  if (!refs.length || ![question,application].every(q => q.length <= 250 && /.+[?？]$/u.test(q.trim()))) throw new Error('Missing review detail')
  const payment = previous.topics.find(t => t.topic === 'PAYMENT')
  const seen = new Set<string>()
  const excerpts = refs.map(entry => {
    const ref = record(entry)
    const law = payment?.candidates.find(c => c.citation_id === ref.citationId)
    const fragment = law?.fragments.find(f => f.locator === ref.locator && f.fragment_sha256 === ref.fragmentSha256)
    const currentLaw = view.topics.find(t => t.topic === 'PAYMENT')?.candidates.find(c => c.citation_id === ref.citationId)
    const current = currentLaw?.fragments.find(f => f.locator === ref.locator)
    if (!law || !fragment || !current || !currentLaw || currentLaw.law_name !== law.law_name ||
        currentLaw.article_no !== law.article_no || currentLaw.article_branch !== law.article_branch ||
        currentLaw.source_url !== law.source_url || currentLaw.article_effective_on !== law.article_effective_on ||
        current.fragment_sha256 !== fragment.fragment_sha256 || current.original_text !== fragment.original_text ||
        current.official_label !== fragment.official_label || current.node_kind !== fragment.node_kind || seen.has(fragment.fragment_sha256)) throw new Error('Unbound payment citation')
    seen.add(fragment.fragment_sha256)
    return { law, locator:fragment.locator, label:excerptLabel(fragment.node_kind, fragment.official_label), text:fragment.original_text }
  })
  const linked = excerpts.find(e => e.law.citation_id === '001706:656' && e.law.law_name === '민법' &&
    e.law.article_no === 656 && e.law.article_branch === 0 && e.locator === 'A0656.00/P0002' && e.label === ' 제2항')
  const crossReference = linked ? paymentContext(linked.law, payment, view.topics.find(t => t.topic === 'PAYMENT')) : undefined
  return { status:'REVIEW_REQUIRED', question, application, excerpts, crossReference }
}

export const clauseLabels = {
  PRIVACY:'개인정보', CONFIDENTIALITY:'비밀유지', DAMAGES:'손해배상', DISPUTE:'분쟁 해결',
  WORK_SCOPE:'개발 범위', WORK_DATES:'개발 일정', AMENDMENT:'변경 합의', EXIT_TERMS:'계약 종료',
  IP_TRANSFER:'저작재산권 양도', IP_LICENSE:'소스코드 이용허락', DEFECT:'하자보수', ACCEPTANCE:'검수 기준',
} as const
export type ClauseTask = keyof typeof clauseLabels
export const clauseTasks = Object.keys(clauseLabels) as ClauseTask[]
const checks: Record<ClauseTask, {topic:Topic; citation:string; locator:string; reason:string; questions:Record<string,string>}> = {
  PRIVACY:{topic:'PRIVACY',citation:'011357:29',locator:'A0029.00',
    reason:'어떤 개인정보를 누가 실제로 처리하는지 확인한 뒤 보호조치의 적용 여부를 검토해 주세요.',
    questions:{DATA_ACCESS:'누가 개인정보를 볼 수 있나요? 개인정보를 보호할 책임은 누가 맡나요?',
      DATA_DISPOSAL:'개인정보를 언제까지 보관하고, 작업이 끝난 뒤 누가 어떤 방법으로 삭제하나요?'}},
  CONFIDENTIALITY:{topic:'CONFIDENTIALITY',citation:'',locator:'',
    reason:'비밀유지 대상과 자료를 다룰 수 있는 사람을 구분해 주세요. 법률 적용 판단은 보류했어요.',
    questions:{SECRET_RANGE:'어떤 정보를 비밀로 관리해야 하나요? 누구까지 이 정보를 볼 수 있나요?',
      SECRET_RETURN:'작업이 끝나면 원본과 사본을 어떻게 돌려주거나 폐기하고 그 결과를 확인하나요?'}},
  DAMAGES:{topic:'DAMAGES',citation:'001706:390',locator:'A0390.00',
    reason:'어떤 의무와 손해에 관한 문구인지 먼저 확인해 주세요. 실제 책임이나 배상액은 결정하지 않아요.',
    questions:{LOSS_SCOPE:'어떤 손해까지 배상 대상에 포함할지 양측이 합의했나요?',
      LOSS_PROOF:'손해가 발생하면 어떤 자료로 확인하고 상대방에게 어떻게 알리나요?'}},
  DISPUTE:{topic:'DISPUTE',citation:'001700:29',locator:'A0029.00/P0001',
    reason:'관할에 관한 합의가 있는지, 어떤 계약에 관한 것인지 확인해 주세요. 특정 법원이 관할한다고 판단하지 않아요.',
    questions:{COURT_RECORD:'분쟁이 생겼을 때 어느 법원에서 다룰지 정했다면, 두 분이 확인할 수 있도록 문서에 남겼나요?',
      COURT_SCOPE:'합의한 법원에서 어떤 거래와 분쟁을 다루기로 했나요?',
      DISPUTE_PROCESS:'이견이 생기면 누구에게 알리고 어떤 순서로 협의하거나 조정을 요청하나요?'}},
  WORK_SCOPE:{topic:'SCOPE',citation:'',locator:'',
    reason:'미정 항목과 제외 항목이 납품 대상에 섞이지 않도록 구분해 주세요. 법률 적용 판단은 보류했어요.',
    questions:{SCOPE_OUTPUT:'포함된 기능별로 어떤 결과물을 전달하면 작업이 완료되나요?',
      SCOPE_PENDING:'미정인 요구사항은 언제, 어떤 기준으로 포함 여부를 결정하나요?',
      SCOPE_BOUNDARY:'이번에 받을 작업과 제외하기로 한 작업을 두 분이 같은 내용으로 정리했나요?'}},
  WORK_DATES:{topic:'SCHEDULE',citation:'',locator:'',
    reason:'일정은 저장된 개발 기간과 착수 조건을 기준으로 확인해 주세요. 지연이나 책임에 대한 법률 적용 판단은 보류했어요.',
    questions:{CONFIRM_START:'어떤 준비가 끝나면 착수일을 확정하고, 합의한 날짜는 어디에 기록하나요?',
      DELAY_NOTICE:'납품 일정이 달라질 경우 언제 상대방에게 알리고 새 일정을 어떻게 합의하나요?'}},
  AMENDMENT:{topic:'CHANGE',citation:'',locator:'',
    reason:'초안에 반영된 추가 금액과 앞으로 요청할 작업의 비용을 구분해 주세요. 법률 적용 판단은 보류했어요.',
    questions:{EXTRA_COST:'작업 범위가 달라지면 추가 비용과 필요한 기간을 어떤 기준으로 정하나요?',
      CHANGE_RECORD:'작업을 변경하기 전에 양측의 동의와 변경 조건을 어디에 기록하나요?'}},
  EXIT_TERMS:{topic:'TERMINATION',citation:'',locator:'',
    reason:'중도 종료에 대비해 정산과 자료 인계 기준을 확인해 주세요. 해제·해지에 대한 법률 적용 판단은 보류했어요.',
    questions:{EXIT_HANDOVER:'작업이 중간에 끝나면 진행 중인 결과물과 자료는 어떻게 인계하나요?',
      EXIT_SETTLEMENT:'중도 종료 시 완료한 작업은 어떻게 확인하고 대금은 어떤 기준으로 정산하나요?'}},
  IP_TRANSFER:{topic:'IP',citation:'000798:45',locator:'A0045.00/P0001',
    reason:'소스코드 전달과 권리 양도는 따로 확인해 주세요. 직접 작성한 코드와 외부 라이선스가 있는 코드를 구분해 주세요.',
    questions:{TRANSFER_INTENT:'소스코드를 전달할 때 저작재산권도 양도하기로 합의했나요?',
      TRANSFER_EXTENT:'저작재산권을 양도한다면 어떤 코드와 권리까지 포함하나요?'}},
  IP_LICENSE:{topic:'IP',citation:'000798:46',locator:'A0046.00/P0001',
    reason:'코드를 전달받은 사람이 어떤 용도로 사용할 수 있는지 권리자와 확인해 주세요.',
    questions:{LICENSE_INTENT:'의뢰인이 전달받은 소스코드를 어디에 사용할 수 있는지 합의했나요?',
      LICENSE_EXTENT:'외부 유지보수 업체에 코드를 전달하거나 재배포해도 되나요?'}},
  DEFECT:{topic:'DEFECT',citation:'001706:667',locator:'A0667.00/P0001',
    reason:'계약 유형과 검수 상태를 확인하고, 합의한 기능의 오류 수정과 새 기능 추가를 구분해 주세요.',
    questions:{FIX_SCOPE:'납품 후 어떤 오류까지 개발자가 고쳐 주기로 했나요?',FIX_PROCESS:'오류를 신고할 때 어떤 자료를 함께 보내면 될까요?'}},
  ACCEPTANCE:{topic:'ACCEPTANCE',citation:'',locator:'',
    reason:'계약에 적힌 검수 방법과 기대 결과만 확인해요. 하도급 거래 여부가 확인되지 않아 법률 적용 판단은 보류했어요.',
    questions:{CHECK_METHOD:'검수에 사용할 환경과 테스트 자료를 양측이 정했나요?',CHECK_RESULT:'어떤 결과가 나오면 검수 기준을 충족한 것으로 볼지 합의했나요?'}},
}
export type ClauseResult = {status:'RUNNING'|'HELD'|'NO_MATCH'|'FACT_ONLY'|'REVIEW_REQUIRED'; question?:string; reason?:string; law?:Citation; text?:string; label?:string}
const citableChecks=new Set(['DATA_ACCESS','LOSS_SCOPE','COURT_RECORD','COURT_SCOPE',
  'TRANSFER_INTENT','TRANSFER_EXTENT','LICENSE_INTENT','LICENSE_EXTENT','FIX_SCOPE'])
const processNotes:Record<string,string>={
  DATA_DISPOSAL:'작업이 끝난 뒤에도 백업에 개인정보가 남는지 함께 확인해 주세요.',
  LOSS_PROOF:'증빙 자료와 통지 절차를 계약에서 따로 확인해 주세요.',
  FIX_PROCESS:'하자 접수에 필요한 자료와 담당자를 계약에서 확인해 주세요.',
}
export function readClauseReview(value:unknown, previous:ContractPreviewView, task:ClauseTask):ClauseResult {
  const view=readEnvelope(value,previous.guard,'clause')
  const root=record(value), review=record(root.clauseReview), status=review.status
  if (JSON.stringify(view.items)!==JSON.stringify(previous.items) ||
      JSON.stringify(view.inspection)!==JSON.stringify(previous.inspection) ||
      !Object.hasOwn(checks,task) || review.topic!==task || (!previous.clauseSources[task]?.trim() && status!=='NO_MATCH') ||
      previous.clauseSources[task]!==view.clauseSources[task] || previous.amountWon!==view.amountWon ||
      previous.durationDays!==view.durationDays || previous.basisDigest!==view.basisDigest ||
      previous.snapshot!==view.snapshot || previous.asOfKst!==view.asOfKst || review.basisDigest!==view.basisDigest ||
      review.snapshotSha256!==view.snapshot || review.legalValidity!=='NOT_DETERMINED' || review.allowCommit!==false ||
      root.modelCalled!==(status!=='RUNNING'&&status!=='NO_MATCH') || Object.keys(review).length!==8) throw new Error('Invalid clause binding')
  const refs=list(review.citations)
  if (status==='RUNNING'||status==='HELD'||status==='NO_MATCH') {
    if (review.check!==null || refs.length) throw new Error('Premature clause result')
    return {status}
  }
  const config=checks[task], code=string(review.check)
  if (!Object.hasOwn(config.questions,code) ||
      (code==='TRANSFER_EXTENT' && !/양도|이전/.test(view.clauseSources[task])) ||
      (code==='LICENSE_EXTENT' && !/허락|허용|라이선스|사용권|이용권|(?:의뢰인|발주자|발주사|고객사|구매자|갑)(?:은|는|이|가)\s*[^.?!\n]{0,100}?(?:이용|사용)\s*할\s*수\s*있(?:다|습니다|음)(?=[.\s,]|$)/.test(view.clauseSources[task]))) throw new Error('Wrong question')
  const sourceText=view.clauseSources[task]
  const knownUse=/(?:의뢰인|발주자|발주사|고객사|구매자|갑)(?:은|는|이|가)\s*[^.?!\n]{0,100}?(?:이용|사용)\s*할\s*수\s*있(?:다|습니다|음)(?=[.\s,]|$)/.test(sourceText) && !/미정|불가|금지|[?？]|별도\s*협의|할\s*수\s*없/.test(sourceText)
  const question=code==='LICENSE_INTENT' && knownUse
    ? checks.IP_LICENSE.questions.LICENSE_EXTENT : config.questions[code]
  const reason=config.reason
  if ((task==='WORK_SCOPE' && (code==='SCOPE_PENDING')!==view.items.some(i=>i.scopeType==='DEFERRED')) ||
      (code==='SCOPE_BOUNDARY'&&!view.items.some(i=>i.scopeType==='EXCLUDED')) ||
      (code==='SCOPE_OUTPUT'&&!view.items.some(i=>i.scopeType==='INCLUDED')) ||
      (code==='CONFIRM_START'&&!view.agreedStart)) throw new Error('Inapplicable question')
  const source=view.clauseSources[task]
  const cite=task==='DISPUTE'? /관할법원|관할 법원|합의관할/.test(source) :
    task==='DAMAGES'? /불이행|이행하지/.test(source) :
    task==='PRIVACY'? /보호조치|보호 조치|접근|안전조치|접속기록/.test(source) : !!config.citation
  if(task==='DISPUTE' && (code==='DISPUTE_PROCESS')===cite) throw new Error('Wrong forum check')
  if(task==='PRIVACY' && !cite && /보관|보유|삭제|파기|폐기/.test(source) && code!=='DATA_DISPOSAL')
    throw new Error('Wrong retention check')
  if (!cite || !citableChecks.has(code)) {
    if(status!=='FACT_ONLY'||refs.length) throw new Error('Unverified applicability')
    if(processNotes[code]) return {status,question,reason:processNotes[code]+' 이 질문과 직접 연결되는 조문을 찾지 못해 계약 내용만 검토했어요. 법률 적용 판단은 보류했어요.'}
    return {status,question,reason:config.citation?'계약 문구만 확인해요. 관련 조문을 연결할 근거가 부족해 법률 적용 판단은 보류했어요.':reason}
  }
  const locators=task==='DISPUTE'?[config.locator,'A0029.00/P0002']:[config.locator]
  if(status!=='REVIEW_REQUIRED'||refs.length!==locators.length) throw new Error('Wrong citation')
  const lookup=(v:ContractPreviewView)=>v.topics.find(t=>t.topic===config.topic)?.candidates.find(c=>c.citation_id===config.citation)
  const law=lookup(previous)
  if(!law || JSON.stringify(law)!==JSON.stringify(lookup(view))) throw new Error('Unbound law')
  const whole=!config.locator.includes('/P')
  const text=locators.map((loc,n)=>{
    const ref=record(refs[n])
    const fragment=law.fragments.find(f=>f.locator===loc)
    if(ref.citationId!==config.citation || ref.locator!==loc || !fragment || fragment.fragment_sha256!==ref.fragmentSha256 ||
        fragment.node_kind!==(whole?'ARTICLE':'PARAGRAPH') ||
        fragment.official_label!==(whole?String(law.article_no):['①','②'][n])) throw new Error('Unbound excerpt')
    return fragment.original_text
  }).join('\n')
  return {status,question,reason,law,text,label:whole?'':locators.length===2?' 제1항·제2항':' 제1항'}
}
