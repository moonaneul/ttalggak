// Real Vue editor + review panel + response validators, synthetic HTTP boundary only.
import { build } from 'vite'
import vue from '@vitejs/plugin-vue'
import { createRequire } from 'node:module'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'
const { chromium } = createRequire(import.meta.url)('playwright')
const entry = resolve('batch-test.ts')
const out = await build({configFile:false,envFile:false,logLevel:'error',
  define:{"process.env.NODE_ENV":JSON.stringify("production"),...Object.fromEntries(['INTELLIGENCE_ENABLED','PAYMENT_REVIEW','CLAUSES_ENABLED'].map(k=>['import.meta.env.VITE_CONTRACT_'+k,'"true"']))},
  plugins:[{name:'batch-test',enforce:'pre',resolveId(id,importer){
    if(id===entry) return entry
    const parent=importer?.split('?')[0]
    if(parent?.endsWith('/InitialContract.vue') && ['./DocumentPanel.vue','./NegotiationClose.vue','./ContractPreview.vue'].includes(id)) return '\0empty'
    if(parent?.endsWith('/InitialContract.vue') && id==='./intake-api')return '\0intake'
    if((parent?.endsWith('/InitialContract.vue')||parent?.endsWith('/ContractIntelligencePanel.vue')) && id==='./change-api')return '\0change'
  },load(id){
    if(id==='\0empty')return 'export default {render:()=>null}'
    if(id==='\0change')return `
      export class ApiError extends Error{constructor(status){super();this.status=status}}
      export const currentMember=()=>({memberId:window.member}), currentProject=()=>({phase:'NEGOTIATING',stateEpoch:9})
      export const api=()=>{throw Error('unexpected API')},post=async(path,body)=>{
        const response=await window.request(path,body)
        if(response.error)throw new ApiError(response.error)
        return response
      }`
    if(id==='\0intake')return `
      export const getInvitation=()=>window.invitation,latestInitial=()=>window.draft,proposals=()=>({items:window.prepared?[window.prepared]:[]})
      export const supplementDraft=async(w,d,t)=>{ window.saved.push(t); return d }
      export function unused(){throw Error('unexpected write')}
      export {unused as copyInitialDraft,unused as decideProposal,unused as getProposal,unused as prepareProposal,unused as saveDirectDraft,unused as submitProposal}`
    if(id===entry)return `
      import {createApp} from 'vue'
      import {createRouter,createMemoryHistory} from 'vue-router'
      import App from './src/team/InitialContract.vue'
      import {topicLabels} from './src/team/contract-intelligence-view'
      window.topics=Object.keys(topicLabels)
      const router=createRouter({history:createMemoryHistory(),routes:[{name:'direct',path:'/:id',component:App}]})
      router.push('/1').then(()=>createApp(App).use(router).mount('#app'))`
  }},vue()],build:{write:false,lib:{entry,name:'Batch',formats:['iife']}}})
const output=(Array.isArray(out)?out[0]:out).output
const guard={workspaceId:'1',revisionId:'2',rowVersion:7,stateEpoch:9,snapshotHash:'a'.repeat(64)}
const savedTerms={paymentClause:'검수 후 지급',additionalCosts:'별도 협의',sourceCodeClause:'소스 인도',
  defectSupportClause:'오류 보수',cancellationClause:'정산 협의'}
const item={title:'예약',text:'개인정보 비밀 손해배상 분쟁',itemId:'91',state:'KNOWN'}
const items=[{...item,requirementId:'9',scopeType:'INCLUDED',draftItemId:'91',additionalAmountWon:0,additionalDays:0,
  origin:{postingItemId:null,draftItemId:'91',originalAnswerText:null,sourceItem:{...item,sourceId:'91',scopeState:null}}}]
const facts={amountWon:1000000,durationDays:14,baseAmountWon:1000000,baseDurationDays:14,items,savedTerms,
  schedule:{taxType:'EXCLUDED',startMode:'AGREED_START',startDate:null,deliveryDueDate:null,
    reviewStartRule:'SUBMISSION',explicitReviewDate:null,reviewDays:5,recheckDays:2},
  criteria:[{criterionId:'3',requirementId:'9',inspectorType:'CLIENT',method:'예약',expectedResult:'성공',required:true,environmentJson:'{"note":"PC"}'}],
  payments:[{sequenceNo:1,amountWon:1000000,conditionText:savedTerms.paymentClause,dueDate:null}]}
const draft={...guard,totalAmountWon:facts.amountWon,durationDays:14,status:'DRAFT',basisCurrent:true,items,terms:{supplement:savedTerms}}
const invitation={workspaceId:'1',senderId:'4',status:'ACCEPTED',draftSnapshot:{title:'합성 계약',brief:'검토',items:[item]}}
const basisDigest='b'.repeat(64),snapshotSha256='c'.repeat(64)
const chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const browser=await chromium.launch({executablePath:process.env.CHROME_BIN || (existsSync(chrome)?chrome:undefined)})
try {
  for (const mode of ['edit','reader','stale','pause','prepared','optional','gap']) {
    if(mode==='gap') {
      item.text=items[0].text='개인정보 비밀 손해배상 분쟁 · 예약자 이름을 명단에 표시합니다.'
    }
    const page=await browser.newPage({viewport:{width:mode==='edit'?390:1280,height:840}})
    page.setDefaultTimeout(4000)
    const calls=[],errors=[]
    page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)})
    await page.route('**/*',r=>r.abort())
    // Match the secure context required by the editor's crypto.randomUUID().
    await page.route('https://contract.test/',r=>r.fulfill({contentType:'text/html',body:'<!doctype html>'}))
    await page.goto('https://contract.test/')
    await page.setContent('<style>*{box-sizing:border-box}</style><div id="app"></div>')
    const prepared=mode==='prepared'?{...guard,proposalId:'11',candidateRowVersion:guard.rowVersion,basisCurrent:true,status:'DRAFT',
      contract:{terms:draft.terms,scheduleAndReview:facts.schedule,payments:facts.payments,criteria:facts.criteria}}:null
    facts.criteria[0].required=mode!=='optional'
    await page.evaluate(data=>Object.assign(window,data),{draft,invitation,prepared,member:mode==='reader'?'5':'4',saved:[]})
    await page.exposeFunction('request',async(path,body)=>{
      const type=path.endsWith('preview')?'preview':path.includes('/payment/')?'PAYMENT':path.split('/').at(-2)
      calls.push(type)
      if(body.expectedEpoch!==9 || body.expectedDraftVersion!==7 || body.expectedSnapshotHash!==guard.snapshotHash) return {error:409}
      if(type==='WORK_DATES' && mode==='stale')return {error:409}
      if(type==='WORK_DATES' && mode==='edit' && calls.filter(x=>x===type).length===1)return {error:503}
      if(mode==='pause' && type==='PAYMENT')await new Promise(r=>setTimeout(r,500))
      const result={schemaVersion:'contract-intelligence-handoff-v1',task:'CONTRACT_INTELLIGENCE',status:'PREVIEW_ONLY_MODEL_NOT_CONFIGURED',
        allowCommit:false,modelCalled:false,preview:{schemaVersion:'contract-intelligence-preview-v1',status:'DRAFT_ONLY_REQUIRES_USER_REVIEW',guard,
        basisDigest,agreementState:'SAVED_DRAFT_TERMS',legalReviewStatus:'NOT_EXECUTED',externalTransfer:'PROHIBITED',facts,unresolved:[]},
        legalEvidence:{schemaVersion:'contract-intelligence-legal-evidence-v1',status:'TOPIC_CANDIDATES_ONLY',guard,basisDigest,snapshotSha256,
          asOfKst:'2026-12-21',legalDecision:'NOT_EXECUTED',externalTransfer:'PROHIBITED',topics:topics.map(topic=>({topic,applicability:'UNVERIFIED',retrievalStatus:'NEEDS_REVIEW',candidates:[]}))}}
      if(type==='preview')return result
      result.modelCalled=true
      const review={topic:type,allowCommit:false,legalValidity:'NOT_DETERMINED',basisDigest,snapshotSha256,citations:[],status:'HELD'}
      if(type==='PAYMENT')return {...result,status:'PAYMENT_REVIEW_ONLY',paymentReview:{...review,timing:{dueDate:null},question:null,applicationCheck:null}}
      const check=({WORK_SCOPE:'SCOPE_OUTPUT',AMENDMENT:'CHANGE_RECORD',EXIT_TERMS:'EXIT_HANDOVER'})[type]
      if(check)result.editSuggestion={topic:type,field:({WORK_SCOPE:'sourceCodeClause',AMENDMENT:'additionalCosts',EXIT_TERMS:'cancellationClause'})[type],addition:'합성 문구 '+type}
      return {...result,status:'CLAUSE_REVIEW_ONLY',clauseReview:{...review,status:check?'FACT_ONLY':'HELD',check:check??null}}
    })
    await page.addScriptTag({content:output.find(f=>f.type==='chunk').code})
    for(const sheet of output.filter(f=>f.fileName.endsWith('.css')))await page.addStyleTag({content:sheet.source})
    const topics=await page.evaluate(()=>window.topics)
    const click=name=>page.getByRole('button',{name,exact:true}).click()
    try {
      await click('계약서 전체 검토')
      if(mode==='stale'){
        await page.getByText('접근 권한과 계약 버전을 다시 확인해 주세요.').waitFor()
        assert.equal(await page.locator('.choice').count(),0)
      } else {
        if(mode==='pause')await click('잠시 멈추기')
        if(mode==='edit'||mode==='pause'){
          await page.getByText('검토 중단',{exact:true}).waitFor()
          if(mode==='pause')assert.deepEqual(calls,['preview','PAYMENT'])
          await click('남은 항목 이어서 검토')
        }
        await page.getByText('검토 완료',{exact:true}).waitFor()
        assert.equal(new Set(calls).size,14)
        assert.equal(calls.length,mode==='edit'?15:14)
        assert.equal(await page.locator('.choice').count(),['reader','optional'].includes(mode)?0:mode==='gap'?4:3)
        if(mode==='gap'){
          const choice=page.getByRole('checkbox',{name:'개인정보 보호 수정안 선택'})
          assert.equal(await choice.isChecked(),false)
          await choice.check()
          await click('선택한 수정안 1개 반영')
          assert.equal(await page.evaluate(()=>window.saved.length),0)
          await click('검수와 지급 조건 저장')
          await page.waitForFunction(()=>window.saved.length===1)
          const saved=await page.evaluate(()=>window.saved[0])
          assert.match(saved.sourceCodeClause,/^소스 인도\n개발과 테스트에는 가상 데이터/)
          assert.equal(saved.paymentClause,savedTerms.paymentClause)
        }
        if(mode==='edit'||mode==='prepared'){
          await page.locator('.choice input').first().check()
          await page.locator('.choice input').nth(1).check()
          const edit=page.locator('.edit textarea').first()
          await edit.fill('[일수]')
          assert(await page.getByRole('button',{name:'선택한 수정안 2개 반영',exact:true}).isDisabled())
          await edit.fill('원본 인도 목록 첨부')
          assert.equal(await page.locator('.pair').count(),2)
          await click('선택한 수정안 2개 반영')
          await page.locator('form#initial-terms').waitFor()
          assert.equal(await page.evaluate(()=>window.saved.length),0)
          await click('검수와 지급 조건 저장')
          await page.waitForFunction(()=>window.saved.length===1)
          const saved=await page.evaluate(()=>window.saved[0])
          assert.equal(saved.sourceCodeClause,'소스 인도\n원본 인도 목록 첨부')
          assert.equal(saved.additionalCosts,'별도 협의\n합성 문구 AMENDMENT')
          assert.equal(saved.cancellationClause,savedTerms.cancellationClause)
          assert.equal(saved.taxType,'EXCLUDED')
          assert.equal(saved.criteria[0].environmentNote,'PC')
        }
      }
      assert.deepEqual(errors,[])
      console.log('PASS',mode)
    }catch(e){console.error(calls,(await page.locator('body').innerText()).slice(0,650));throw e}
    await page.close()
  }
} finally { await browser.close() }
