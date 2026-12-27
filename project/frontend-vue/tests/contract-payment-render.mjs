/** Compile and mount the shipping SFC with Vue's custom renderer and recorded HTTP responses.
 * The transport replays only verified synthetic fixtures. No browser, real session or server. */
import { build } from 'vite'
import vue from '@vitejs/plugin-vue'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'
const fixture=JSON.parse(readFileSync(process.env.CONTRACT_PAYMENT_FIXTURE,'utf8'))
const source=resolve('src/team/ContractIntelligencePanel.vue').replaceAll('\\','/')
const output=await build({configFile:false,envFile:false,logLevel:'error',
  define:{'import.meta.env.VITE_CONTRACT_PAYMENT_REVIEW':'"true"','import.meta.env.VITE_CONTRACT_CLAUSES_ENABLED':'"true"'},
  plugins:[{name:'isolated-payment-render',enforce:'pre',
    resolveId(id,importer){
      if(id.endsWith('virtual:payment-panel')) return '\0panel'
      if(id==='./change-api' && importer?.split("?")[0].endsWith('/ContractIntelligencePanel.vue')) return '\0recorded'
    },
    load(id){
      if(id==='\0panel')return "export {default as Panel} from "+JSON.stringify(source)+";export {createRenderer,h,reactive,nextTick} from 'vue'"
      if(id==='\0recorded')return 'export class ApiError extends Error{}; export const post=(...args)=>globalThis.contractReplay(...args)'
    }
  },vue()],
  build:{write:false,minify:false,rollupOptions:{input:'virtual:payment-panel',preserveEntrySignatures:'strict'}}})
const bundle=Array.isArray(output)?output[0]:output
const code=bundle.output.find(f=>f.type==='chunk').code
const {Panel,createRenderer,h,reactive,nextTick}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'))
const make=(type,text='')=>({type,text,children:[],props:{},style:{},hidePopover(){},parent:null})
function remove(n){if(n.parent)n.parent.children.splice(n.parent.children.indexOf(n),1);n.parent=null}
const renderer=createRenderer({
  createElement:type=>make(type),createText:t=>make('#text',t),createComment:t=>make('#comment',t),
  setText:(el,t)=>{el.text=t},setElementText:(el,t)=>{el.text=t;el.children=[]},
  patchProp:(el,key,_,v)=>{el.props[key]=v},parentNode:n=>n.parent,
  nextSibling:n=>n.parent?.children[n.parent.children.indexOf(n)+1]??null,
  insert(n,parent,anchor){remove(n);n.parent=parent;parent.children.splice(anchor?parent.children.indexOf(anchor):parent.children.length,0,n)},
  remove, setScopeId(){}, insertStaticContent(html,parent,anchor){
    const n=make('static',html);n.parent=parent;parent.children.splice(anchor?parent.children.indexOf(anchor):parent.children.length,0,n);return [n,n]
  }
})
// HelpTip unregisters its listeners when the in-memory tree is unmounted.
globalThis.window = new EventTarget()
globalThis.document = new EventTarget()
const root=make('root')
const all=n=>[n,...n.children.flatMap(all)]
const text=n=>n.type==='#comment'?'':n.text+n.children.map(text).join('')
const button=label=>all(root).find(n=>n.type==='button' && text(n)===label)
const guard=fixture.preview.response.preview.guard
const props=reactive({workspace:guard.workspaceId,memberId:'synthetic',draft:{...guard},disabled:false})
const app=renderer.createApp({render:()=>h(Panel,{...props})})
const responses=[fixture.preview,fixture.started,fixture.final]
let at=0
globalThis.contractReplay=async(path,body)=>{
  const suffix=['preview','payment/start','payment/poll'][at]
  assert.equal(path,'/workspaces/'+guard.workspaceId+'/revisions/'+guard.revisionId+'/contract-intelligence/'+suffix)
  assert.deepEqual(body,{expectedDraftVersion:guard.rowVersion,expectedEpoch:guard.stateEpoch,expectedSnapshotHash:guard.snapshotHash})
  return structuredClone(responses[at++].response)
}
app.config.errorHandler = error => { throw error }
app.mount(root)
await button('검토 자료 확인').props.onClick({})
await new Promise(resolve=>setImmediate(resolve))
await nextTick()
const facts=fixture.preview.response.preview.facts
const legalDate=fixture.preview.response.legalEvidence.asOfKst
assert.match(legalDate,/^\d{4}-\d{2}-\d{2}$/)
assert(text(root).includes(legalDate+' 시행 기준'))
assert(text(root).includes(facts.payments[0].conditionText))
assert(text(root).includes(facts.amountWon.toLocaleString('ko-KR')+'원'))
assert(text(root).includes(facts.durationDays+'일'))
const compare=all(root).find(n=>n.props.class==='detail source-compare')
const inspection=all(root).find(n=>n.props.class==='detail inspection')
assert(inspection)
assert(text(inspection).includes(facts.schedule.reviewDays+'일'))
assert(text(inspection).includes(facts.schedule.recheckDays+'일'))
const checks=all(inspection).filter(n=>n.props.class==='requirement')
assert.equal(checks.length,facts.criteria.length)
for(const [i,c] of facts.criteria.entries()){
  const rendered=text(checks[i])
  const item=facts.items.find(item=>item.requirementId===c.requirementId)
  assert(rendered.includes(item.title))
  assert(rendered.includes(c.required?'필수':'선택'))
  assert(rendered.includes({CLIENT:'의뢰인',DEVELOPER:'개발자',EXTERNAL_REPORT:'외부 검수 자료'}[c.inspectorType]))
  assert(rendered.includes(c.method) && rendered.includes(c.expectedResult))
  assert(rendered.includes(JSON.parse(c.environmentJson).note))
}
assert(compare)
for (const item of facts.items) {
  assert(text(compare).includes(item.origin.sourceItem.title))
  assert(text(compare).includes(item.text))
  if(item.origin.originalAnswerText)assert(text(compare).includes(item.origin.originalAnswerText))
}
for(const row of facts.items) {
  if(row.additionalAmountWon) assert(text(root).includes('+'+row.additionalAmountWon.toLocaleString('ko-KR')+'원'))
  if(row.additionalDays) assert(text(root).includes('+'+row.additionalDays+'일'))
}
assert.match(text(root), /계약서에 적힌 지급 기한은|고정 지급일이 없어요|등록된 지급일/)
const done=button('AI로 지급 조건 검토').props.onClick()
await nextTick()
assert(button('검토 중…').props.disabled)
assert(button('다시 확인').props.disabled)
await done
await nextTick()
const immediate = fixture.started.response.paymentReview.status !== 'RUNNING'
assert.equal(at,immediate ? 2 : 3)
if (immediate) assert.deepEqual(fixture.started.response,fixture.final.response)
if(fixture.privacy) {
  const privacy = button('개인정보 검토')
  assert(privacy && !privacy.props.disabled)
  const original = globalThis.contractReplay
  let calls=0
  globalThis.contractReplay=async(path,body)=>{
    const suffix=calls++ ? 'poll' : 'start'
    assert.equal(path,'/workspaces/'+guard.workspaceId+'/revisions/'+guard.revisionId+'/contract-intelligence/clauses/PRIVACY/'+suffix)
    assert.deepEqual(body,{expectedDraftVersion:guard.rowVersion,expectedEpoch:guard.stateEpoch,expectedSnapshotHash:guard.snapshotHash})
    return structuredClone((suffix==='start'?fixture.privacyStart:fixture.privacy).response)
  }
  await privacy.props.onClick()
  await nextTick()
  globalThis.contractReplay=original
  if(fixture.privacy.response.clauseReview.check==='DATA_DISPOSAL'){
    assert(text(root).includes('개인정보를 언제까지 보관하고'))
    assert(text(root).includes('계약 조건만 확인'))
  }
}
const r=fixture.final.response.paymentReview
if(r.status==='REVIEW_REQUIRED'){
  assert(text(root).includes(r.question))
  if (text(root).includes('AI가 작성한 질문 원문')) {
    const prompt = all(root).find(n=>n.props.class==='payment-prompt')
    assert(prompt && all(root).some(n=>n.type==='h4' && text(n)===text(prompt)))
    assert(!text(root).split('AI가 작성한 질문 원문')[0].includes(r.question))
  }
  assert(text(root).includes(r.applicationCheck))
  const section=all(root).find(n=>n.props.class==='payment-check')
  const payment=fixture.preview.response.legalEvidence.topics.find(t=>t.topic==='PAYMENT')
  for(const ref of r.citations){
    const law=payment.candidates.find(c=>c.citation_id===ref.citationId)
    const f=law.fragments.find(f=>f.fragment_sha256===ref.fragmentSha256)
    assert(text(section).includes(f.original_text))
    assert(text(section).includes(law.effective_on))
    if(f.official_label==='②')assert(text(section).includes('제2항'))
    if(ref.citationId==='001706:656' && ref.locator==='A0656.00/P0002'){
      const related=payment.candidates.find(c=>c.citation_id==='001706:665')
      assert(text(section).includes('함께 확인할 조문 · 민법 제665조 제2항'))
      assert(text(section).includes(related.fragments.find(f=>f.official_label==='②').original_text))
      assert(text(section).includes('AI가 참고한 조문'))
    }
    assert(all(section).some(n=>n.type==='a'&&n.props.href===law.source_url))
  }
}else{assert.equal(r.status,'HELD');assert(text(root).includes('보류했어요'))}
props.draft.rowVersion++
await nextTick()
assert(!all(root).some(n=>n.props.class==='detail inspection'))
assert(!text(root).includes(facts.payments[0].conditionText))
assert(!button('AI로 지급 조건 검토'))
at=0
await button('검토 자료 확인').props.onClick({})
await new Promise(resolve=>setImmediate(resolve))
await nextTick()
assert(!text(root).includes(facts.payments[0].conditionText))
props.draft.rowVersion--
await nextTick()
at=0
await button('검토 자료 확인').props.onClick({})
await new Promise(resolve=>setImmediate(resolve))
await nextTick()
const pending=button('AI로 지급 조건 검토').props.onClick()
props.memberId='another'
await nextTick()
await pending
assert.equal(at,2)
assert(!all(root).some(n=>n.props.class==='detail inspection'))
assert(!text(root).includes(facts.payments[0].conditionText))
props.disabled=true
await nextTick()
assert(button('검토 자료 확인').props.disabled)
app.unmount()
if(process.env.CONTRACT_CLAUSE_FIXTURE){
  const sample=JSON.parse(readFileSync(process.env.CONTRACT_CLAUSE_FIXTURE,'utf8'))
  const g=sample.preview.response.preview.guard
  const context=reactive({workspace:g.workspaceId,memberId:'fixture',draft:{...g},disabled:false})
  const target=make('root')
  const other=renderer.createApp({render:()=>h(Panel,{...context})})
  const findButton=label=>all(target).find(n=>n.type==='button'&&text(n)===label)
  const labels={IP_TRANSFER:'저작재산권 양도',IP_LICENSE:'소스코드 이용허락',DEFECT:'하자보수',ACCEPTANCE:'검수 기준'}
  if(sample.reviews.WORK_SCOPE) Object.assign(labels,{WORK_SCOPE:'개발 범위',WORK_DATES:'개발 일정',AMENDMENT:'변경 합의',EXIT_TERMS:'계약 종료'})
  const extra={PRIVACY:'개인정보',CONFIDENTIALITY:'비밀유지',DAMAGES:'손해배상',DISPUTE:'분쟁 해결'}
  if(sample.reviews.PRIVACY) Object.assign(labels,extra)
  assert.deepEqual(Object.keys(sample.reviews).sort(),Object.keys(labels).sort())
  const queue=[['preview',sample.preview]]
  globalThis.contractReplay=async(path,body)=>{
    const [route,entry]=queue.shift()
    assert.equal(path,'/workspaces/'+g.workspaceId+'/revisions/'+g.revisionId+'/contract-intelligence/'+route)
    assert.deepEqual(body,{expectedDraftVersion:g.rowVersion,expectedEpoch:g.stateEpoch,expectedSnapshotHash:g.snapshotHash})
    return structuredClone(entry.response)
  }
  other.mount(target)
  await findButton('검토 자료 확인').props.onClick({})
  await new Promise(resolve=>setImmediate(resolve))
  await nextTick()
  if(!sample.reviews.PRIVACY) for(const label of Object.values(extra)){
    assert(!findButton(label+' 검토'))
    const card=all(target).find(n=>n.type==='details'&&text(n).startsWith(label))
    assert(card && text(card).includes('관련 문구 미확인'))
  }
  for(const [task,label] of Object.entries(labels)){
    const pair=sample.reviews[task], result=pair.final.response.clauseReview
    queue.push(['clauses/'+task+'/start',pair.started],['clauses/'+task+'/poll',pair.final])
    const pending=findButton(label+' 검토').props.onClick()
    await nextTick()
    assert(findButton('AI로 지급 조건 검토').props.disabled)
    assert(findButton('다시 확인').props.disabled)
    await pending
    await nextTick()
    assert.equal(queue.length,0)
    const card=all(target).find(n=>n.type==='details'&&text(n).startsWith(label))
    assert(card)
    if(result.status==='HELD') assert(text(card).includes('보류했어요'))
    else if(result.status==='FACT_ONLY'){
      assert(text(card).includes('법률 적용 판단은 보류'))
      assert(!all(card).some(n=>n.type==='a'))
    } else {
      assert.equal(result.status,'REVIEW_REQUIRED')
      assert.equal(result.citations.length,task==='DISPUTE'?2:1)
      for(const ref of result.citations){
        const law=sample.preview.response.legalEvidence.topics.flatMap(t=>t.candidates).find(c=>c.citation_id===ref.citationId)
        assert(text(card).includes(law.fragments.find(f=>f.fragment_sha256===ref.fragmentSha256).original_text))
        const suffix=task==='DISPUTE'?' 제1항·제2항':['PRIVACY','DAMAGES'].includes(task)?'':' 제1항'
        assert(text(card).includes('제'+law.article_no+'조'+suffix+' · '+law.effective_on))
      }
    }
    assert.equal(all(card).filter(n=>n.type==='strong'&&text(n).endsWith('?')).length,result.status==='HELD'?0:1)
  }
  context.memberId='changed'
  await nextTick()
  assert(!text(target).includes('조항별 확인 질문'))
  other.unmount()
  console.log('PASS Vue',Object.keys(labels).length,'clause selections, isolated references, fact-only limits, reset after member change')
}
console.log('PASS Vue SFC mounted, recorded request sequence, payment content, citation, version/member changes, disabled state')
