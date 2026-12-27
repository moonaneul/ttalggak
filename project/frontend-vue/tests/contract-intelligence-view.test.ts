import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { excerptLabel, readPaymentReview, readContractPreview, validGuard, officialSource, unresolvedLabel, topicLabels } from '../src/team/contract-intelligence-view.ts'
import type { Guard } from '../src/team/contract-intelligence-view.ts'
import { clauseTasks, readClauseReview, conditionGuide, matchesDailyProof } from '../src/team/contract-intelligence-view.ts'

test('daily proof binds the day and every reviewed version', {skip:!process.env.CONTRACT_DAILY_FIXTURE},async()=>{
  const active=JSON.parse(readFileSync(process.env.CONTRACT_DAILY_FIXTURE!,'utf8'))
  const proof=JSON.stringify(active.proof)
  assert.equal(await matchesDailyProof(active.asOfKst,active.snapshot,proof),true)
  const next='2aa5baa001fceee7f9e1b1c7131f3f016f017551dc9f6b46d7250f53694fb396'
  assert.equal(await matchesDailyProof('2026-12-24',next,proof),true)
  assert.equal(await matchesDailyProof('2026-12-25',next,proof),false)
  active.proof.current[0].content_sha256='0'.repeat(64)
  assert.equal(await matchesDailyProof('2026-12-24',next,JSON.stringify(active.proof)),false)
})

const guard: Guard = { workspaceId: '1', revisionId: '2', rowVersion: 7, stateEpoch: 9, snapshotHash: 'a'.repeat(64) }
const fixture = () => ({ schemaVersion: 'contract-intelligence-handoff-v1', task: 'CONTRACT_INTELLIGENCE',
  status: 'PREVIEW_ONLY_MODEL_NOT_CONFIGURED', modelCalled: false, allowCommit: false,
  preview: { schemaVersion: 'contract-intelligence-preview-v1', status: 'DRAFT_ONLY_REQUIRES_USER_REVIEW', guard: { ...guard },
    basisDigest: 'b'.repeat(64), agreementState: 'DRAFT_TERMS_INCOMPLETE', legalReviewStatus: 'NOT_EXECUTED', externalTransfer: 'PROHIBITED',
    facts: { amountWon: 1000000, durationDays: 14, baseAmountWon:1000000, baseDurationDays:14,
      schedule:null, criteria:[], payments:[], savedTerms:{},
      items: [{ requirementId: '9007199254740993', title: '합성 요구사항', text: '원문\n보존', scopeType: 'DEFERRED',additionalAmountWon:0,additionalDays:0,
        origin:{postingItemId:'91',draftItemId:null,originalAnswerText:'확인 중',sourceItem:{sourceId:'91',title:'합성 요구사항',text:'원문\n보존',scopeState:'DEFERRED'}} }] },
    unresolved: ['requirement:9007199254740993','schedule','acceptanceCriteria','paymentTerms','additionalCosts',
      'cancellationClause','defectSupportClause','paymentClause','sourceCodeClause'] },
  legalEvidence: { schemaVersion: 'contract-intelligence-legal-evidence-v1', status: 'TOPIC_CANDIDATES_ONLY', guard: { ...guard },
    basisDigest: 'b'.repeat(64), snapshotSha256: 'c'.repeat(64), asOfKst: '2026-12-21', legalDecision: 'NOT_EXECUTED', externalTransfer: 'PROHIBITED',
    topics: Object.keys(topicLabels).map(topic => ({ topic, applicability: 'UNVERIFIED', retrievalStatus: 'NEEDS_REVIEW', candidates: [] })) },
})

test('read-only UI projection preserves long string IDs and unresolved items', () => {
  const view = readContractPreview(fixture(), guard)
  assert.equal(view.items[0].requirementId, '9007199254740993')
  assert.equal(view.items[0].text, '원문\n보존')
  assert.equal(unresolvedLabel(view.unresolved[0], view.items), '합성 요구사항')
  assert.equal(view.topics.length, 12)
})
test('stale or foreign contract and unsafe number cannot be shown', () => {
  assert.throws(() => readContractPreview(fixture(), { ...guard, rowVersion: 8 }))
  assert.throws(() => readContractPreview(fixture(), { ...guard, workspaceId: '3' }))
  assert.equal(validGuard({ ...guard, rowVersion: Number.MAX_SAFE_INTEGER + 1 }), false)
})
test('scope remains available before saving dates and mismatched adjustments fail closed',()=>{
  const f=fixture()
  const view=readContractPreview(f,guard)
  assert.match(view.clauseSources.WORK_SCOPE,/미정/)
  assert.equal(view.clauseSources.WORK_DATES,'')
  f.preview.facts.items[0].additionalAmountWon=1
  assert.throws(()=>readContractPreview(f,guard))
  f.preview.facts.items[0].additionalAmountWon=0
  f.preview.facts.items[0].additionalDays=1
  assert.throws(()=>readContractPreview(f,guard))
})
test('source comparison preserves original request, detects scope changes and rejects wrong item IDs',()=>{
  const f=fixture(), item=f.preview.facts.items[0]
  assert.equal(readContractPreview(f,guard).items[0].changed,false)
  item.scopeType='INCLUDED'
  f.preview.unresolved.shift()
  const compared=readContractPreview(f,guard).items[0]
  assert.equal(compared.changed,true)
  assert.equal(compared.source.answer,'확인 중')
  assert.equal(compared.source.text,'원문\n보존')
  item.origin.sourceItem.sourceId='92'
  assert.throws(()=>readContractPreview(f,guard))
})
function savedFixture() {
  const f=fixture(), item=f.preview.facts.items[0]
  item.scopeType='INCLUDED'
  const terms={paymentClause:'납품 후 지급',additionalCosts:'별도 협의',sourceCodeClause:'협의',
    defectSupportClause:'보수 조건',cancellationClause:'해지 조건'}
  const criteria=[{criterionId:'9007199254740995',requirementId:item.requirementId,inspectorType:'EXTERNAL_REPORT',
    method:'보고서\n원문',expectedResult:'승인 대기',required:false,environmentJson:'{"note":"테스트 PC"}'}]
  const schedule={taxType:'INCLUDED',startMode:'FIXED_DATE',startDate:'2028-02-20',deliveryDueDate:'2028-03-05',
    reviewStartRule:'EXPLICIT_DATE',explicitReviewDate:'2028-03-07' as string|null,reviewDays:5,recheckDays:2}
  return {...f,preview:{...f.preview,agreementState:'SAVED_DRAFT_TERMS',unresolved:[] as string[],
    facts:{...f.preview.facts,savedTerms:terms,schedule,criteria,
      payments:[{sequenceNo:1,amountWon:1000000,conditionText:terms.paymentClause,dueDate:null}]}}}
}
test('inspection preserves source, dates, optional external reports and multiple checks per item',()=>{
  const f=savedFixture(), criteria=f.preview.facts.criteria
  criteria.push({...criteria[0],criterionId:'9007199254740996',required:true,inspectorType:'DEVELOPER'})
  const result=readContractPreview(f,guard).inspection!
  assert.equal(result.start,'2028-03-07')
  assert.equal(result.reviewDays,5)
  assert.equal(result.recheckDays,2)
  assert.equal(result.criteria[0].title,'합성 요구사항')
  assert.equal(result.criteria[0].method,'보고서\n원문')
  assert.equal(result.criteria[0].environmentJson,criteria[0].environmentJson)
  assert.deepEqual(result.criteria.map(c=>[c.inspector,c.required]),[['외부 검수 자료',false],['개발자',true]])
  const schedule=f.preview.facts.schedule
  schedule.reviewStartRule='ACCESS_CONFIRMED'
  schedule.explicitReviewDate=null
  assert.equal(readContractPreview(f,guard).inspection?.start,'접근 확인일')
})
test('missing, foreign, excluded or duplicated inspection criteria fail closed',()=>{
  for(const mutate of [
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.criteria.pop(),
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.criteria[0].requirementId='97',
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.items[0].scopeType='EXCLUDED',
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.criteria.push({...f.preview.facts.criteria[0]}),
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.criteria[0].inspectorType='ADMIN',
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.criteria[0].expectedResult=' ',
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.schedule.reviewDays=0,
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.schedule.recheckDays=3651,
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.schedule.explicitReviewDate='2028-02-30',
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.schedule.deliveryDueDate='2028-03-06',
    (f:ReturnType<typeof savedFixture>)=>f.preview.facts.schedule.reviewStartRule='SUBMISSION',
    (f:ReturnType<typeof savedFixture>)=>f.preview.unresolved.push('acceptanceCriteria'),
  ]) {
    const f=savedFixture()
    mutate(f)
    assert.throws(()=>readContractPreview(f,guard))
  }
})
test('incomplete draft cannot hide missing criteria or insert an inspection',()=>{
  const f=fixture()
  assert.equal(readContractPreview(f,guard).inspection,null)
  f.preview.unresolved=f.preview.unresolved.filter(k=>k!=='acceptanceCriteria')
  assert.throws(()=>readContractPreview(f,guard))
  const g=fixture()
  Object.assign(g.preview.facts,{criteria:savedFixture().preview.facts.criteria})
  assert.throws(()=>readContractPreview(g,guard))
})
test('model or approval claim is rejected rather than rendered as verified', () => {
  for (const flag of ['modelCalled','allowCommit'] as const) { const f = fixture(); f[flag] = true; assert.throws(() => readContractPreview(f, guard)) }
  const f = fixture(); f.legalEvidence.legalDecision = 'VALID'; assert.throws(() => readContractPreview(f, guard))
})
test('missing legal topic, distorted amount, missing digest are rejected', () => {
  const a = fixture(); a.legalEvidence.topics.pop(); assert.throws(() => readContractPreview(a, guard))
  const b = fixture(); b.preview.facts.amountWon = -1; assert.throws(() => readContractPreview(b, guard))
  const c = fixture(); c.legalEvidence.basisDigest = 'd'.repeat(64); assert.throws(() => readContractPreview(c, guard))
})
test('link is limited to the exact official source URL and version', () => {
  const source = 'https://www.law.go.kr/DRF/lawService.do?target=eflaw&type=XML&MST=12345&efYd=20261221'
  assert.equal(officialSource(source, '12345','2026-12-21'), source)
  assert.equal(officialSource(`${source}&OC=secret`,'12345','2026-12-21'), undefined)
  assert.equal(officialSource('javascript:alert(1)','12345','2026-12-21'), undefined)
  assert.equal(officialSource(source,'12345','2025-01-01'), undefined)
})
test('real verified snapshot fixture optionally exercises browser projection', { skip: !process.env.CONTRACT_UI_WIRE_FIXTURE }, () => {
  const fixture = JSON.parse(readFileSync(process.env.CONTRACT_UI_WIRE_FIXTURE!, 'utf8'))
  const view = readContractPreview(fixture.response, fixture.request.basis.guard)
  assert.equal(view.topics.length, 12)
  assert.equal(view.topics.reduce((sum, topic) => sum + topic.candidates.length, 0), 60)
  assert.equal(view.amountWon, fixture.request.basis.amountWon)
  assert.equal(view.items[0].text, fixture.request.basis.items[0].text)
})

test('six guides require the whole set of verified passages, independently of model answers',
  {skip:!process.env.CONTRACT_GUIDE_FIXTURE}, async()=>{
  const wire=JSON.parse(readFileSync(process.env.CONTRACT_GUIDE_FIXTURE!,'utf8'))
  const response=wire.preview?.response ?? wire.response
  const v=readContractPreview(response,response.preview.guard)
  const groups=await Promise.all(v.topics.map(t=>conditionGuide(t,v.asOfKst,v.snapshot)))
  assert.equal(groups.filter(Boolean).length,6)
  assert.equal(groups.filter(g=>g===undefined).length,6)
  const sources=groups.flatMap(g=>g?.sources??[])
  assert.equal(sources.length,7)
  assert.equal(sources.flatMap(s=>s.passages).length,9)
  const secret=sources.find(s=>s.law.citation_id==='000308:2')!
  assert.equal(secret.passages[0].label.trim(),'제2호')
  assert.match(secret.passages[0].text,/독립된 경제적 가치/)
  const change=v.topics.find(t=>t.topic==='CHANGE')!
  const verify=(group:typeof change)=>conditionGuide(group,v.asOfKst,v.snapshot)
  assert.equal(await conditionGuide(change,'1999-01-01',v.snapshot),null)
  assert.equal(await conditionGuide(change,v.asOfKst,'0'.repeat(64)),null)
  for (const failure of ['missing-law','missing-item','duplicate','hash','text','version','position','article']) {
    const group=structuredClone(change)
    const decree=group.candidates.find(a=>a.citation_id==='003989:30')!
    const item=decree.fragments.find(f=>f.locator==='A0030.00/I0003')!
    if(failure==='missing-law') group.candidates=group.candidates.filter(a=>a.citation_id!=='000751:38')
    if(failure==='missing-item') decree.fragments=decree.fragments.filter(f=>f!==item)
    if(failure==='duplicate') decree.fragments.push({...item})
    if(failure==='hash') item.fragment_sha256='a'.repeat(64)
    if(failure==='text') item.original_text+=' 수정'
    if(failure==='version') decree.effective_on='2026-01-01'
    if(failure==='position') item.official_label='1.'
    if(failure==='article') decree.article_no++
    assert.equal(await verify(group),null,failure)
  }
  assert.equal((await verify(change))?.sources.length,2)
})

test('payment job and recorded model output stay bound to the preview', { skip: !process.env.CONTRACT_PAYMENT_FIXTURE }, () => {
  const fixture = JSON.parse(readFileSync(process.env.CONTRACT_PAYMENT_FIXTURE!, 'utf8'))
  const preview = fixture.preview.response.preview
  const basis = fixture.preview.request?.basis
  const previous = readContractPreview(fixture.preview.response,basis ? basis.guard : preview.guard)
  assert.equal(previous.payment?.dueDate,null)
  assert.equal(previous.payment?.clause,(basis ?? preview.facts).savedTerms.paymentClause)
  const start = readPaymentReview(fixture.started.response,previous)
  if (fixture.started.response.paymentReview.status === 'RUNNING') assert.equal(start.status,'RUNNING')
  else assert.deepEqual(start,readPaymentReview(fixture.final.response,previous))
  if (fixture.privacy) {
    const privacy = readClauseReview(fixture.privacy.response,previous,'PRIVACY')
    assert.equal(privacy.status,fixture.privacy.response.clauseReview.status)
    if (fixture.privacy.response.clauseReview.check === 'DATA_DISPOSAL') assert.match(privacy.question ?? '',/보관.*삭제/)
  }
  const switched=structuredClone(fixture.started.response)
  switched.preview.facts.schedule.reviewDays++
  assert.throws(()=>readPaymentReview(switched,previous))
  const response=fixture.final.response
  const checked=readPaymentReview(response,previous)
  assert.notEqual(checked.status,'RUNNING')
  if (checked.status==='REVIEW_REQUIRED') {
    assert.equal(checked.question,response.paymentReview.question)
    assert.equal(checked.application,response.paymentReview.applicationCheck)
    assert.ok(checked.excerpts.length)
    if (checked.excerpts.some(e=>e.law.citation_id==='001706:656' && e.locator==='A0656.00/P0002')) {
      assert.ok(checked.crossReference?.text.includes('제656조제2항'))
      assert.equal(checked.excerpts.length,response.paymentReview.citations.length)
      for (const field of ['original_text','fragment_sha256','official_label','node_kind','locator']) {
        const changed = structuredClone(response)
        const law = changed.legalEvidence.topics.find((t:any)=>t.topic==='PAYMENT').candidates.find((c:any)=>c.citation_id==='001706:665')
        law.fragments.find((f:any)=>f.locator==='A0665.00/P0002')[field] = field==='fragment_sha256' ? '0'.repeat(64) : '변조'
        assert.equal(readPaymentReview(changed,previous).crossReference,null)
      }
    }
    for(const field of ['original_text','official_label','fragment_sha256']) {
      const other = structuredClone(response)
      const ref = other.paymentReview.citations[0]
      const law = other.legalEvidence.topics.find((t:any)=>t.topic==='PAYMENT').candidates.find((c:any)=>c.citation_id===ref.citationId)
      law.fragments.find((f:any)=>f.locator===ref.locator)[field] = field==='fragment_sha256' ? '0'.repeat(64) : '잘못된 조문'
      assert.throws(()=>readPaymentReview(other,previous))
    }
    const fake=structuredClone(response)
    fake.paymentReview.citations[0].locator='wrong'
    assert.throws(()=>readPaymentReview(fake,previous))
  } else {
    assert.equal(checked.question,null)
    assert.equal(checked.excerpts.length,0)
  }
  for (const key of ['basisDigest','snapshotSha256']) {
    const fake=structuredClone(response)
    fake.paymentReview[key]='0'.repeat(64)
    assert.throws(()=>readPaymentReview(fake,previous))
  }
  const fake=structuredClone(response)
  fake.preview.facts.payments[0].dueDate='2027-05-05'
  assert.throws(()=>readPaymentReview(fake,previous))
})

test('official paragraph and item labels never use the internal storage index', () => {
  assert.equal(excerptLabel('PARAGRAPH','②'),' 제2항')
  assert.equal(excerptLabel('ITEM','3.'),' 제3호')
  assert.equal(excerptLabel('SUBITEM','나.'),' 나목')
  assert.equal(excerptLabel('ARTICLE','656'),'')
  assert.equal(excerptLabel('PARAGRAPH',''),'')
})

test('clause review rejects switched sources, attribution, topic, check and premature citations',
     {skip:!process.env.CONTRACT_CLAUSE_FIXTURE},()=>{
  const f=JSON.parse(readFileSync(process.env.CONTRACT_CLAUSE_FIXTURE!,'utf8'))
  const view=readContractPreview(f.preview.response,f.preview.response.preview.guard)
  for(const task of clauseTasks){
    const states=f.reviews[task]
    const raw=states.final.response
    const result=readClauseReview(raw,view,task)
    assert.equal(result.status,raw.clauseReview.status)
    assert.equal(readClauseReview(states.started.response,view,task).status,'RUNNING')
    const changed=structuredClone(raw)
    const check=changed.preview.facts.criteria[0]
    check.inspectorType=check.inspectorType==='CLIENT'?'DEVELOPER':'CLIENT'
    assert.throws(()=>readClauseReview(changed,view,task))
    if(['ACCEPTANCE','WORK_SCOPE','WORK_DATES','AMENDMENT','EXIT_TERMS','CONFIDENTIALITY'].includes(task)) {
      assert.equal(result.law,undefined)
      const wrong=structuredClone(raw)
      wrong.clauseReview.status='REVIEW_REQUIRED'
      assert.throws(()=>readClauseReview(wrong,view,task))
    } else if(result.status==='REVIEW_REQUIRED') {
      assert.ok(result.text)
      const wrong=structuredClone(raw)
      wrong.clauseReview.citations[0].fragmentSha256='0'.repeat(64)
      assert.throws(()=>readClauseReview(wrong,view,task))
      if(task==='PRIVACY'||task==='DAMAGES') assert.equal(result.label,'')
      if(task==='PRIVACY'||task==='DAMAGES'||task==='DEFECT'){
        const procedure=structuredClone(raw)
        procedure.clauseReview.check={PRIVACY:'DATA_DISPOSAL',DAMAGES:'LOSS_PROOF',DEFECT:'FIX_PROCESS'}[task]
        assert.throws(()=>readClauseReview(procedure,view,task))
        procedure.clauseReview.status='FACT_ONLY'
        assert.throws(()=>readClauseReview(procedure,view,task))
        procedure.clauseReview.citations=[]
        const facts=readClauseReview(procedure,view,task)
        assert.equal(facts.law,undefined)
        assert.ok(facts.question?.endsWith('?') && facts.reason?.includes('판단은 보류'))
      }
      if(task==='PRIVACY'){
        const retention=structuredClone(raw)
        retention.preview.facts.savedTerms.sourceCodeClause='개인정보를 언제 파기할지 협의한다.'
        const prev=structuredClone(f.preview.response)
        prev.preview.facts.savedTerms.sourceCodeClause=retention.preview.facts.savedTerms.sourceCodeClause
        const before=readContractPreview(prev,view.guard)
        Object.assign(retention.clauseReview,{status:'FACT_ONLY',check:'DATA_ACCESS',citations:[]})
        assert.throws(()=>readClauseReview(retention,before,task))
        retention.clauseReview.check='DATA_DISPOSAL'
        assert.equal(readClauseReview(retention,before,task).law,undefined)
      }
      if(task==='DISPUTE'){
        assert.equal(result.label,' 제1항·제2항')
        const reversed=structuredClone(raw)
        reversed.clauseReview.citations.reverse()
        assert.throws(()=>readClauseReview(reversed,view,task))
        reversed.clauseReview.citations.shift()
        assert.throws(()=>readClauseReview(reversed,view,task))
      }
    }
    for(const key of ['check','topic','snapshotSha256','basisDigest','legalValidity','question']){
      const changed=structuredClone(raw)
      changed.clauseReview[key]='FOREIGN'
      assert.throws(()=>readClauseReview(changed,view,task))
    }
    const swapped=structuredClone(raw)
    if(task==='ACCEPTANCE') swapped.preview.facts.criteria[0].method='다른 계약'
    else if(task==='WORK_SCOPE') swapped.preview.facts.items[0].text='다른 요구사항'
    else if(task==='WORK_DATES') swapped.preview.facts.schedule.startDate='2028-01-01'
    else swapped.preview.facts.savedTerms[task==='DEFECT'||task==='DAMAGES'?'defectSupportClause':task==='AMENDMENT'?'additionalCosts':
        task==='EXIT_TERMS'||task==='DISPUTE'?'cancellationClause':'sourceCodeClause']='다른 계약'
    assert.throws(()=>readClauseReview(swapped,view,task))
    const held=structuredClone(raw)
    Object.assign(held.clauseReview,{status:'NO_MATCH',check:null,citations:[]})
    held.modelCalled=false
    assert.equal(readClauseReview(held,view,task).question,undefined)
    held.clauseReview.check='TRANSFER_INTENT'
    assert.throws(()=>readClauseReview(held,view,task))
  }
})
