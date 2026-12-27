// Synthetic accounts in an isolated Spring fixture. All mutations go through the team UI.
import { preview } from 'vite'
import { createRequire } from 'node:module'
import { join } from 'node:path'
import assert from 'node:assert/strict'
const env=process.env
const require=createRequire(import.meta.url)
const {chromium}=require(env.CONTRACT_PLAYWRIGHT_CORE || '../../contract-intelligence/data/reply-browser-13/node_modules/playwright-core')
let data=''
for await(const chunk of process.stdin) data+=chunk
const {port,app,posting,owner,developer,variant,output}=JSON.parse(data)
assert([owner,developer].every(x=>/^m_[a-f0-9]{12}$/.test(x)) && owner!==developer)
assert(Number.isInteger(port) && [app,posting].every(x=>/^\d+$/.test(x)))
const host='127.0.0.1',uiPort=Number(env.CONTRACT_BROWSER_PORT),origin='http://'+host+':'+uiPort
const server=await preview({configFile:false,logLevel:'error',build:{outDir:env.CONTRACT_BROWSER_DIST},
  preview:{host,port:uiPort,strictPort:true,cors:false,open:false,proxy:{'/api':{target:'http://'+host+':'+port,changeOrigin:false}}}})
const cases=variant===2?[
  ['메뉴 소개','검수 기기를 논의합니다.','어떤 걸로?','계절별 메뉴 표시',5000,1],
  ['예약 간격','검수 통과 기준을 정합니다.','몇 건까지?','예약 취소 안내',15000,2],
  ['예약 간격','계약 해지 정산 일정을 정합니다.','언제?','선택하지 않은 정산 항목',15000,2]
]:variant?[
  ['메뉴 소개','검수 오차 기준은 어떻게 정할까요?','그럼 몇 건까지?','알레르기 정보 표시',12000,1],
  ['예약 간격','중도 종료 정산 시점을 정합니다.','언제?','예약을 20분 간격으로 접수',8000,2],
  ['예약 간격','계약 종료 자료 인계를 검토합니다.','그럼 누가?','별도 인계 작업',8000,2]
]:[
  ['메뉴 소개','검수 장비를 정합니다.','그럼 어떤 걸로?','메뉴 가격과 사진 표시',6000,1],
  ['예약 간격','버그 접수 창구를 정합니다.','그럼 어디로?','예약을 30분 간격으로 접수',4000,1]
]
const reviews=variant===2?[['검수 기준','검토를 보류했어요']]:variant?[['검수 기준','어떤 결과가 나오면'],['계약 종료','어떤 기준으로 정산']]:
  [['검수 기준','검수에 사용할 환경'],['하자보수','어떤 자료를 첨부해']]
const amount=variant?'3,020,000':'3,010,000',days=variant?'24일':'23일'
let browser,stage='boot'
const pages=[],blocked=[],errors=[]
const step=s=>{stage=s;console.log('STEP',s)}
const btn=(p,name)=>p.getByRole('button',{name,exact:true})
const seen=async(p,text)=>p.getByText(text,{exact:false}).first().waitFor()
const snap=async(p,name)=>p.screenshot({path:join(output,variant+'-'+name+'.png')})
async function signIn(login,path,width){
  const context=await browser.newContext({viewport:{width,height:940},locale:'ko-KR',timezoneId:'Asia/Seoul',serviceWorkers:'block'})
  const p=await context.newPage()
  pages.push(p)
  p.setDefaultTimeout(12000)
  await context.route('**/*',route=>{
    const req=route.request(),url=new URL(req.url()),path=url.pathname
    if(/^https:\/\/example\.com\/synthetic-review\/build-[012]-[12]$/.test(url.href))
      return route.fulfill({contentType:'text/plain',body:'Synthetic evidence '+url.pathname.split('/').pop()})
    if(url.origin!==origin) return route.abort()
    if(path.startsWith('/api/') && !['GET','HEAD'].includes(req.method()) &&
       !/^\/api\/v1\/(sessions|applications\/\d+\/clarifications|clarifications\/\d+\/replies|postings\/\d+\/selection-offers|selection-offers\/\d+\/accept|proposals\/\d+\/(submit|reject|accept)|deliveries\/\d+\/(submit|request-review|access-confirmation)|inspections\/\d+\/(observations|changes-request|accept)|settlements\/\d+\/(payments|complete)|payment-records\/\d+\/receipt|developer-profiles\/\d+\/feedback\/\d+\/report|workspaces\/\d+\/(feedback(\/report)?|settlement|completion|deliveries|proposals|revisions\/\d+\/copy|clarification-applications|revisions(\/\d+(\/contract-intelligence\/(preview|clauses\/(DEFECT|ACCEPTANCE|EXIT_TERMS)\/(start|poll)))?)?))$/.test(path)){
      blocked.push(path);console.log('BLOCKED',path);return route.abort()
    }
    return route.continue()
  })
  p.on('pageerror',e=>errors.push(e.name))
  p.on('response',r=>{if(r.status()>=400) console.log(r.status(),new URL(r.url()).pathname)})
  await p.goto(origin+'/team/#/login?next='+encodeURIComponent(path))
  await p.locator('input[autocomplete=username]').fill(login)
  await p.locator('#signin-password').fill('Synthetic-matching-password!')
  await p.locator('#signin-password').press('Enter')
  await p.waitForURL(url=>url.hash.startsWith('#'+path.split('?')[0]))
  return p
}
async function submit(p,button,part){
  const [resp]=await Promise.all([p.waitForResponse(r=>r.request().method()!=='GET'&&r.url().includes(part)),button.click()])
  assert(resp.ok(),part+' '+resp.status())
  return (await resp.json()).data
}
try{
  browser=await chromium.launch({executablePath:env.CONTRACT_BROWSER_EXE,headless:true,args:['--disable-background-networking','--disable-sync']})
  step('owner login')
  const o=await signIn(owner,'/postings/'+posting+'/applications?application='+app,variant===2?390:1280)
  const form=o.locator('details.question-form')
  await form.locator('summary').click()
  for(const [title,q] of cases){
    step('ask '+title)
    await form.locator('select').selectOption({label:title})
    await form.locator('textarea').fill(q)
    await submit(o,btn(form,'질문 보내기'),'/clarifications')
    await seen(o.locator('.clarification').filter({hasText:q}),q)
  }
  step('developer login')
  const d=await signIn(developer,'/applications?application='+app,variant===2?1280:390)
  const ids=new Map()
  for(const [,q,a,term,fee,n] of [...cases].reverse()){
    step('reply '+term)
    const row=d.locator('.clarification').filter({hasText:q})
    await btn(row,'답변 작성').click()
    await row.locator('textarea').first().fill(a)
    await row.locator('textarea').last().fill(term)
    await row.locator('input').first().fill(String(fee))
    await row.locator('input').last().fill(String(n))
    const result=await submit(d,btn(row,'답변 제출'),'/replies')
    ids.set(q,result.thread.latestReply.replyId)
    await seen(row,term)
  }
  step('select')
  await o.reload()
  for(const [,q,,term] of cases) await seen(o.locator('.clarification').filter({hasText:q}),term)
  await submit(o,btn(o,'선정 요청 보내기'),'/selection-offers')
  await d.reload()
  step('accept')
  await submit(d,btn(d,'선정 수락하고 계약 협의 시작'),'/accept')
  await d.getByRole('link',{name:'계약 협의 열기'}).click()
  await o.reload()
  await o.getByRole('link',{name:'계약 협의 열기'}).click()
  step('draft')
  await submit(o,btn(o,'지원서로 계약 초안 만들기'),'/revisions')
  for(const [title,q,,term] of cases.slice(0,2)){
    const row=o.locator('.scope-row').filter({hasText:title})
    const option=row.locator('option').filter({hasText:q})
    assert.equal(await option.count(),1)
    await row.locator('select').selectOption({label:(await option.innerText()).trim()})
    assert.equal(await row.locator('select').inputValue(),ids.get(q))
    await seen(row.locator('.reply-preview'),q)
    assert(await row.evaluate(el=>el.scrollWidth<=el.clientWidth+2))
    await seen(row,term)
  }
  await seen(o,'반영 후 예상 합계 '+amount+'원 / '+days)
  await snap(o,'selected')
  step('apply')
  const draft=await submit(o,btn(o,'선택한 답변 반영'),'/clarification-applications')
  for(const [title,q,,term] of cases.slice(0,2)) assert(draft.items.some(i=>i.title===title&&i.replyId===ids.get(q)&&i.text===term))
  await seen(o,'저장된 계약 범위 '+amount+'원 / '+days)
  step('terms')
  const terms=o.locator('form').filter({has:o.locator('#term-paymentClause')})
  for(const [idx,val] of ['INCLUDED','AGREED_START','SUBMISSION'].entries()) await terms.locator('select').nth(idx).selectOption(val)
  for(const [idx,val] of ['3','2'].entries()) await terms.locator('input[type=number]').nth(idx).fill(val)
  const words={paymentClause:'검수 완료 후 계약 금액을 지급합니다.',additionalCosts:'추가 비용은 별도 협의합니다.',sourceCodeClause:'소스코드를 전달합니다.',defectSupportClause:'납품 기능 오류를 30일간 수정합니다.',cancellationClause:'계약 중도 종료 시 정산 조건은 협의합니다.'}
  for(const [key,text] of Object.entries(words)) await o.locator('#term-'+key).fill(text)
  for(const field of await terms.locator('fieldset[id^=criterion-]').all()){
    for(const [idx,val] of ['화면을 열어 확인','합의한 기능이 보임','휴대폰과 PC'].entries()) await field.locator('textarea').nth(idx).fill(val)
  }
  const saved=await submit(o,btn(o,'검수와 지급 조건 저장'),'/revisions/')
  for(const [p,role] of [[o,'owner'],[d,'developer']]){
    step(role+' preview')
    await p.reload()
    const panel=p.locator('section.contract-ai')
    const res=await submit(p,panel.locator('.ai-heading button'),'/contract-intelligence/preview')
    assert.equal(res.preview.guard.snapshotHash,saved.snapshotHash)
    await seen(panel.locator('.facts-grid'),amount+'원')
    await seen(panel.locator('.facts-grid'),days)
    assert.equal(await p.locator('#term-paymentClause').count(),p===o?1:0)
    await panel.locator('.source-compare summary').first().click()
    for(const row of cases.slice(0,2)) await seen(panel.locator('.source-compare'),row[3])
    assert(!variant||!(await panel.innerText()).includes(cases[2][3]))
    await panel.locator('.source-compare summary').first().click()
    for(const [name,needle] of reviews){
      step(role+' review '+name)
      const card=panel.locator('.clause-checks > details').filter({hasText:name}).filter({has:p.locator('summary').filter({hasText:name})}).first()
      await card.locator('summary').first().click()
      await card.locator('button').first().click()
      if(name==='검수 기준') for(const [title] of cases.slice(0,2)) await seen(card.locator('.clause-original'),title)
      const result=card.locator(variant===2?'p[role=status]':'strong[role=status]')
      await result.waitFor({timeout:90000})
      assert((await result.innerText()).includes(needle))
      if(variant===2) assert.equal(await card.locator('strong[role=status],a').count(),0)
      assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+2))
      await result.scrollIntoViewIfNeeded()
      await snap(p,role+'-'+name)
      await card.locator('summary').first().click()
    }
  }
  step('unsaved edit')
  await o.locator('#term-paymentClause').fill('수정 중인 조건')
  await o.locator('.contract-ai .facts-grid').waitFor({state:'detached'})
  assert(await o.locator('.contract-ai .ai-heading button').isDisabled())
  assert.equal(await o.locator('.contract-ai .clause-checks').count(),0)
  await o.reload()
  const summary=p=>p.locator('.initial-page .contract-summary')
  const decision=p=>p.locator('.initial-page .account-check input')
  async function propose(current,term){
    const prepared=await submit(o,btn(o,'저장된 계약안 미리보기'),'/proposals')
    assert.equal(prepared.snapshotHash,current.snapshotHash)
    await seen(summary(o),'제출 전')
    await seen(o,term)
    assert(await btn(o,'계약안 제출').isDisabled())
    assert(!await decision(o).isChecked())
    await o.locator('.initial-page input[type=datetime-local]').fill(new Date(Date.now()+48*3600000).toISOString().slice(0,16))
    await decision(o).check()
    const pending=await submit(o,btn(o,'계약안 제출'),'/submit')
    assert.equal(pending.status,'PENDING')
    assert.equal(pending.snapshotHash,current.snapshotHash)
    await seen(summary(o),'상대 확인 대기')
    await d.reload()
    await btn(d,'계약안 거절').waitFor()
    await seen(d,term)
    assert(await btn(d,'이 계약안에 동의').isDisabled())
    assert(!await decision(d).isChecked())
    assert.equal(await btn(o,'계약안 거절').count(),0)
    return pending
  }
  step('first submission')
  const original=await propose(saved,words.paymentClause)
  // Simulate a developer who still has the original proposal open in another tab.
  let staleTab
  if(variant===1){
    staleTab=await d.context().newPage()
    staleTab.setDefaultTimeout(12000)
    await staleTab.goto(d.url())
    await btn(staleTab,'계약안 거절').waitFor()
    await decision(staleTab).check()
  }
  step('reject')
  const rejected=await submit(d,btn(d,'계약안 거절'),'/reject')
  assert.equal(rejected.status,'REJECTED')
  assert.equal(rejected.snapshotHash,saved.snapshotHash)
  await seen(summary(d),'거절됨')
  await o.reload()
  await seen(summary(o),'거절됨')
  assert.equal(await btn(d,'이 계약안에서 새 초안 작성').count(),0)
  await summary(d).scrollIntoViewIfNeeded()
  await snap(d,'rejected')
  step('copy rejected version')
  const copy=await submit(o,btn(o,'이 계약안에서 새 초안 작성'),'/copy')
  assert.notEqual(copy.revisionId,saved.revisionId)
  await o.locator('#term-paymentClause').waitFor()
  await o.locator('#term-paymentClause').scrollIntoViewIfNeeded()
  await snap(o,'copy')
  assert(await o.locator('.contract-ai .ai-heading button').isDisabled())
  assert.equal(await btn(o,'저장된 계약안 미리보기').count(),0)
  for(const [key,text] of Object.entries(words)) assert.equal(await o.locator('#term-'+key).inputValue(),text,key)
  for(const field of await terms.locator('fieldset[id^=criterion-]').all())
    assert.deepEqual(await field.locator('textarea').evaluateAll(nodes=>nodes.map(x=>x.value)),['화면을 열어 확인','합의한 기능이 보임','휴대폰과 PC'])
  step('revise and save')
  const changed=['검수 완료 후 7일 이내 지급합니다.','검수 완료 후 5일 안에 계좌 이체합니다.','최종 검수 후 10일 안에 지급합니다.'][variant]
  await o.locator('#term-paymentClause').fill(changed)
  if(variant===1) await terms.locator('input[type=number]').first().fill('6')
  if(variant===2) await terms.locator('fieldset[id^=criterion-]').first().locator('textarea').first().fill('목록과 상세 화면을 대조')
  const revised=await submit(o,btn(o,'검수와 지급 조건 저장'),'/revisions/')
  assert.notEqual(revised.snapshotHash,original.snapshotHash)
  assert.equal(revised.revisionId,copy.revisionId)
  assert.equal(revised.totalAmountWon,saved.totalAmountWon)
  assert.equal(revised.durationDays,saved.durationDays)
  step('resubmit')
  const next=await propose(revised,changed)
  assert.notEqual(next.proposalId,original.proposalId)
  if(variant===1) assert.equal(next.contract.scheduleAndReview.reviewDays,6)
  if(variant===2) await seen(d,'목록과 상세 화면을 대조')
  if(staleTab){
    step('reject stale confirmation')
    const [conflict]=await Promise.all([
      staleTab.waitForResponse(r=>r.url().endsWith('/proposals/'+original.proposalId+'/accept')),
      btn(staleTab,'이 계약안에 동의').click()
    ])
    assert.equal(conflict.status(),409)
    assert.equal((await conflict.json()).error.code,'STALE_REVISION')
    await seen(staleTab,'계약 기준이 바뀌었어요')
    assert.equal(await btn(staleTab,'이 계약안에 동의').count(),0)
    await snap(staleTab,'stale')
    await btn(staleTab,'최신 계약 상태 확인').click()
    await seen(staleTab,changed)
    await btn(staleTab,'계약안 거절').waitFor()
    assert(!await decision(staleTab).isChecked())
    assert(await btn(staleTab,'이 계약안에 동의').isDisabled())
    await staleTab.close()
  }
  await decision(d).check()
  step('accept revised version')
  const approved=await submit(d,btn(d,'이 계약안에 동의'),'/accept')
  assert.equal(approved.status,'APPROVED')
  assert.equal(approved.snapshotHash,revised.snapshotHash)
  assert.deepEqual(approved.decisions.map(x=>x.action),['SUBMIT','ACCEPT'])
  await seen(summary(d),'양측 확인 완료')
  for(const [p,role] of [[o,'owner'],[d,'developer']]){
    step(role+' confirmed reload')
    await p.reload()
    await seen(summary(p),'양측 확인 완료')
    await seen(summary(p),amount+'원')
    await seen(summary(p),days)
    await seen(p,changed)
    await p.getByText('계약안 식별 정보와 응답 기록',{exact:true}).click()
    await seen(p,revised.snapshotHash)
    await seen(p,'수락 · 개발자')
    assert.equal(await p.locator('.contract-ai, #term-paymentClause, .initial-page .account-check').count(),0)
    await p.getByText(revised.snapshotHash,{exact:true}).scrollIntoViewIfNeeded()
    assert(await p.locator('.initial-page').evaluate(el=>el.scrollWidth<=el.clientWidth+2))
    await snap(p,role+'-confirmed')
    await summary(p).scrollIntoViewIfNeeded()
    await snap(p,role+'-summary')
    const url=new URL(p.url())
    url.hash+='&proposal='+original.proposalId
    await p.goto(url.href)
    await p.reload()
    await seen(summary(p),'거절됨')
    await seen(p,words.paymentClause)
    await p.getByText('계약안 식별 정보와 응답 기록',{exact:true}).click()
    await seen(p,saved.snapshotHash)
    await seen(p,'거절 · 개발자')
    assert(!(await p.locator('.initial-page').innerText()).includes(changed))
    assert.equal(await btn(p,'이 계약안에 동의').count(),0)
  }
  step('open delivery workspace')
  for(const p of [o,d]){
    await p.goBack()
    await p.getByRole('link',{name:'확정 계약과 납품 화면 열기'}).first().click()
    await p.locator('#work-delivery').waitFor()
  }
  const panel=d.locator('#work-delivery'), manual=o.locator('.manual')
  const defects=[['가격 누락','예약 간격 오류'],['알레르기 표시 누락','20분 단위 선택 불가'],['계절 메뉴 누락','예약 취소 안내 누락']][variant]
  const needs=i=>variant===2||variant===i
  const inspections=[]
  async function inspect(p,id,status){
    const select=p.locator('#review-delivery')
    await select.locator('option[value="'+id+'"]').waitFor({state:'attached'})
    await select.selectOption(String(id))
    await seen(p.locator('.manual h3'),status)
  }
  for(const round of [1,2]){
    step('draft delivery '+round)
    const release='build-'+variant+'-'+round
    async function saveDraft(release){
      const form=panel.locator('form')
      await form.getByLabel('릴리스 또는 빌드 식별자').fill(release)
      await form.getByLabel('제출 안내').fill('메뉴와 예약 화면을 확인해 주세요.')
      await form.getByLabel('증빙 이름').fill('시험 기록 '+release)
      const proof='https://example.com/synthetic-review/'+release
      await form.getByLabel('증빙 주소').fill(proof)
      for(const i of [0,1]){
        const group=form.locator(':scope > fieldset > fieldset').filter({hasText:'자체 확인 결과'}).nth(i)
        await group.locator('select').selectOption('PASS')
        await group.getByLabel('시험 환경').fill('Chrome 테스트')
        await group.getByLabel('시험 입력').fill(cases[i][3])
        await group.getByLabel('관찰 결과').fill('개발 환경에서 표시 확인 '+i)
        await group.getByRole('checkbox').check()
      }
      if(round===2){
        const fixes=form.locator(':scope > fieldset > fieldset').filter({hasText:'수정 후 확인 결과'})
        assert.equal(await fixes.count(),variant===2?2:1)
        for(const i of [0,1]) if(needs(i)){
          const fix=fixes.filter({hasText:cases[i][0]})
          await seen(fix,defects[i])
          await fix.getByLabel('수정 내용').fill(defects[i]+' 해결')
          await fix.getByLabel('수정 후 확인 결과').fill(cases[i][3]+' 확인')
          await fix.locator('select').selectOption({index:1})
        }
      }
      return submit(d,btn(form,'제출 전 초안 저장'),'/deliveries')
    }
    let prior
    if(round===1 && variant===0){
      step('prepare older tab')
      await btn(panel,'첫 납품 작성').click()
      await saveDraft('preview-0')
      await btn(panel,'납품본 제출').waitFor()
      prior=await d.context().newPage()
      prior.setDefaultTimeout(12000)
      await prior.goto(d.url())
      await prior.locator('#work-delivery').getByLabel(/이 초안의 내용/).check()
      assert(await btn(prior,'납품본 제출').isEnabled())
    }
    await btn(panel,prior?'새 초안 작성':round===1?'첫 납품 작성':'재납품 작성').click()
    const draftDelivery=await saveDraft(release)
    if(prior){
      step('refresh after another draft')
      const older=prior.locator('#work-delivery')
      await btn(older,'새로고침').click()
      await seen(older,'릴리스 '+release)
      await btn(older,'새로고침').waitFor()
      assert(!await older.getByLabel(/이 초안의 내용/).isChecked())
      assert(await btn(older,'납품본 제출').isDisabled(),'New delivery needs fresh confirmation')
      await btn(older,'납품본 제출').scrollIntoViewIfNeeded()
      await snap(prior,'fresh-confirmation')
      await prior.close()
    }
    const proof='https://example.com/synthetic-review/'+release
    assert.equal(draftDelivery.status,'DRAFT')
    step('submit delivery '+round)
    const send=btn(panel,'납품본 제출')
    await send.waitFor()
    assert(await send.isDisabled())
    await panel.getByLabel(/이 초안의 내용/).check()
    await send.scrollIntoViewIfNeeded()
    await snap(d,'submit-'+round)
    await submit(d,send,'/submit')
    const review=await submit(d,btn(panel,'의뢰인에게 검수 요청'),'/request-review')
    assert.equal(review.status,'OPEN')
    inspections.push(review.inspectionId)
    step('confirm access '+round)
    await o.reload()
    const client=o.locator('#work-delivery')
    await seen(client,'현재 납품본 '+draftDelivery.deliveryNo+'차')
    assert.equal(await btn(client,'재납품 작성').count(),0)
    const link=client.locator('ul.delivery-links a').first()
    assert.equal(await link.getAttribute('href'),proof)
    const [popup]=await Promise.all([o.waitForEvent('popup'),link.click()])
    await seen(popup,release)
    await popup.close()
    await submit(o,btn(client,'납품본 접근 확인 기록'),'/access-confirmation')
    await o.reload()
    step('manual inspection '+round)
    await inspect(o,review.inspectionId,'검수 중')
    const acceptInspection=btn(manual,'검수 합격 처리')
    assert.equal(await acceptInspection.count(),0)
    for(const i of [0,1]){
      const item=manual.locator('article').filter({hasText:cases[i][0]}).first()
      if(round===2 && needs(i)) await seen(item,defects[i]+' 해결')
      await btn(item,'결과 기록').click()
      const failed=round===1 && needs(i)
      await item.locator('select').selectOption(failed?(variant===1?'RECHECK':'FAIL'):'PASS')
      await item.getByLabel('직접 확인한 내용').fill(failed?defects[i]:cases[i][3]+' 정상')
      await item.getByRole('checkbox').check()
      await submit(o,btn(item,'검수 결과 저장'),'/observations')
      await btn(item,'결과 기록').waitFor()
    }
    if(round===1){
      step('request corrections')
      assert.equal(await acceptInspection.count(),0)
      await manual.getByLabel('수정 요청 내용').fill('표시된 문제를 수정한 뒤 다시 납품해 주세요.')
      const result=await submit(o,btn(manual,'수정 요청 보내기'),'/changes-request')
      assert.equal(result.status,'CHANGES_REQUESTED')
      await d.reload()
      await inspect(d,review.inspectionId,'수정 요청됨')
      assert.equal(await btn(d,'결과 기록').count(),0)
      await d.locator('.manual h3').scrollIntoViewIfNeeded()
      await snap(d,'changes')
    }else{
      step('accept inspection')
      await acceptInspection.waitFor()
      assert(await acceptInspection.isDisabled())
      await acceptInspection.scrollIntoViewIfNeeded()
      await snap(o,'recheck')
      await manual.getByLabel(/계약의 필수 항목/).check()
      const result=await submit(o,acceptInspection,'/accept')
      assert.equal(result.status,'ACCEPTED')
    }
  }
  for(const [p,role] of [[o,'owner'],[d,'developer']]){
    step(role+' verify inspection history')
    await p.reload()
    await inspect(p,inspections[1],'검수 합격')
    assert.equal(await btn(p,'결과 기록').count(),0)
    assert.equal(await btn(p,'재납품 작성').count(),0)
    await p.locator('.manual h3').scrollIntoViewIfNeeded()
    await snap(p,role+'-accepted')
    await inspect(p,inspections[0],'수정 요청됨')
    await seen(p.locator('.manual'),defects[variant===1?1:0])
    assert.equal(await btn(p,'검수 합격 처리').count(),0)
  }
  step('start settlement')
  const money=p=>p.locator('#work-settlement')
  const clientMoney=money(o),devMoney=money(d)
  const total=Number(amount.replaceAll(',',''))
  const statusOf=async(p,text)=>seen(money(p).locator('.settlement-heading .badge'),text)
  const refreshMoney=async p=>btn(money(p),'정산 상태 새로고침').click()
  const startMoney='검수 완료 건 정산 시작',savePay='외부 지급 기록 저장',receive='수령 확인 기록'
  const settle='정산 완료 기록',close='프로젝트 완료 기록'
  const noActions=async(p,names)=>{
    for(const name of names) assert.equal(await btn(money(p),name).count(),0,name)
  }
  const balance=async(p,received,pending)=>{
    const values=await money(p).locator('.balance dd').allTextContents()
    assert.deepEqual(values,[total,received,pending,total-received].map(n=>n.toLocaleString('ko-KR')+'원'))
  }
  await statusOf(d,'검수 합격')
  await noActions(d,[startMoney,savePay,settle,close])
  const opened=await submit(o,btn(clientMoney,startMoney),'/settlement')
  assert.equal(opened.agreedTotalWon,total)
  await statusOf(o,'정산 진행 중')
  await balance(o,0,0)
  const enterPay=async(p,n,note)=>{
    const area=money(p)
    await area.getByLabel('지급 금액').fill(String(n))
    const date=area.getByLabel('실제 지급일')
    await date.fill(await date.getAttribute('max'))
    await area.getByLabel('지급 설명').fill(note)
    await area.getByLabel('지급 증빙 링크').fill('https://example.com/synthetic-payment/'+variant+'/'+n)
  }
  const parts=variant===0?[1000000,total-1000000]:variant===1?[total]:[1200000,total]
  let received=0,disputed,other
  if(variant===0){
    other=await o.context().newPage()
    other.setDefaultTimeout(12000)
    await other.goto(o.url())
    await enterPay(other,parts[0],'첫 분할 지급 임시 입력')
    const same=other.waitForResponse(r=>r.url().endsWith('/settlement'))
    await refreshMoney(other)
    await same
    await statusOf(other,'정산 진행 중')
    assert.equal(await money(other).getByLabel('지급 설명').inputValue(),'첫 분할 지급 임시 입력')
  }
  for(const [index,value] of parts.entries()){
    step('record payment '+index)
    const disputedNow=variant===2&&index===0
    const note='합성 지급 기록 '+variant+'-'+index
    await enterPay(o,total-received+1,note)
    assert(await clientMoney.getByLabel('지급 금액').evaluate(el=>el.validity.rangeOverflow))
    await enterPay(o,value,note)
    if(disputed){
      await seen(clientMoney,'금액이 일치하지 않아요')
      await clientMoney.getByLabel('보완할 지급 기록').selectOption(disputed)
    }
    const paid=await submit(o,btn(clientMoney,savePay),'/payments')
    const entry=paid.payments.find(r=>r.status==='PENDING')
    assert.equal(entry.amountWon,value)
    if(disputed) assert.equal(entry.supersedesRecordId,disputed)
    await statusOf(o,'수령 확인 대기')
    await balance(o,received,value)
    await noActions(o,[receive,savePay,settle,close])
    await refreshMoney(d)
    await statusOf(d,'수령 확인 대기')
    await balance(d,received,value)
    await noActions(d,[savePay,settle,close])
    const article=devMoney.locator('#settlement-payment-'+entry.paymentRecordId)
    await seen(article,note)
    assert.equal(await article.getByRole('link').getAttribute('href'),'https://example.com/synthetic-payment/'+variant+'/'+value)
    assert(await btn(devMoney,receive).isDisabled())
    await btn(devMoney,receive).scrollIntoViewIfNeeded()
    await snap(d,'receipt-'+index)
    if(disputedNow){
      step('dispute payment')
      await devMoney.getByLabel('재확인 사유').fill('금액이 일치하지 않아요')
      const check=await submit(d,btn(devMoney,'재확인 요청'),'/receipt')
      assert.equal(check.unresolvedDisputes,1)
      disputed=entry.paymentRecordId
    }else{
      step('confirm receipt '+index)
      await devMoney.getByLabel(/실제로 수령했어요/).check()
      const check=await submit(d,btn(devMoney,receive),'/receipt')
      received+=value
      assert.equal(check.receivedTotalWon,received)
      assert.equal(check.unresolvedDisputes,0)
    }
    const nextStage=disputedNow?'지급 재확인 필요':received===total?'전액 수령 확인':'정산 진행 중'
    await statusOf(d,nextStage)
    await refreshMoney(o)
    await statusOf(o,nextStage)
    for(const p of [o,d]) await balance(p,received,0)
    if(received!==total) await noActions(o,[settle,close])
    if(other){
      step('refresh stale payment draft')
      const area=money(other)
      const updated=other.waitForResponse(r=>r.url().endsWith('/settlement'))
      await refreshMoney(other)
      await updated
      await statusOf(other,nextStage)
      await balance(other,received,0)
      await btn(area,savePay).scrollIntoViewIfNeeded()
      await snap(other,'payment-refresh')
      await seen(area,'정산 내역이 바뀌어')
      for(const label of ['지급 금액','실제 지급일','지급 설명','지급 증빙 링크'])
        assert.equal(await area.getByLabel(label).inputValue(),'')
      assert(await btn(area,savePay).isDisabled())
      await other.close()
      other=null
    }
  }
  step('complete settlement')
  await noActions(d,[settle,close,receive])
  await noActions(o,[close,savePay])
  assert(await btn(clientMoney,settle).isDisabled())
  await clientMoney.getByLabel(/계약 총액의 수령/).check()
  const finished=await submit(o,btn(clientMoney,settle),'/complete')
  assert.equal(finished.status,'COMPLETE')
  await statusOf(o,'정산 완료')
  await refreshMoney(d)
  await statusOf(d,'정산 완료')
  await noActions(d,[settle,close,receive])
  await clientMoney.locator('.balance').scrollIntoViewIfNeeded()
  await snap(o,'settled')
  for(const p of [o,d]) assert.equal(await money(p).locator('.feedback').count(),0)
  step('close project')
  assert(await btn(clientMoney,close).isDisabled())
  await clientMoney.getByLabel(/현재 계약, 검수 결과/).check()
  const completion=await submit(o,btn(clientMoney,close),'/completion')
  assert.equal(completion.summary.acceptedInspectionId,inspections[1])
  assert.equal(completion.summary.finalAgreement.snapshotHash,revised.snapshotHash)
  assert.equal(completion.summary.settlement.receivedTotalWon,total)
  await statusOf(o,'프로젝트 종료')
  for(const [p,role] of [[o,'owner'],[d,'developer']]){
    step(role+' verify completion')
    await p.reload()
    await statusOf(p,'프로젝트 종료')
    await balance(p,total,0)
    await noActions(p,[startMoney,savePay,receive,settle,close])
    const area=money(p)
    await seen(area,'프로젝트 완료 이력')
    await seen(area,'확정 계약 v1')
    await seen(area,'검수 2차 결과')
    await area.getByText('완료 기록 식별 정보',{exact:true}).click()
    await seen(area,completion.snapshotHash)
    assert.equal(await area.locator('article[id^=settlement-payment-]').count(),parts.length)
    if(disputed) await seen(area,'기존 지급 기록 #'+disputed+' 보완')
    await area.locator('.settlement-heading').evaluate(el=>el.scrollIntoView())
    await snap(p,role+'-closed')
  }
  step('open feedback')
  const feedback=p=>money(p).locator('.feedback')
  const openFeedback=async p=>{
    const [res]=await Promise.all([
      p.waitForResponse(r=>r.url().endsWith('/feedback')&&r.request().method()==='GET'),
      btn(feedback(p),'거래 후기 작성 및 확인').click()
    ])
    assert.equal(res.status(),200)
    return (await res.json()).data
  }
  const names=['설명이 명확해요','답변이 빨라요','일정을 잘 지켜요','꼼꼼해요','서로 존중해요']
  const entries=[
    ['메뉴 가격 누락을 바로 수정하고 화면을 다시 확인해 주셨어요.','수정할 위치를 정확히 알려 주셔서 빠르게 반영했습니다.'],
    ['예약 간격을 고친 뒤 시험 과정을 설명해 주셨어요.','검수 일정을 미리 공유해 주셔서 좋았습니다.'],
    ['계절 메뉴와 예약 취소 안내를 각각 수정해 주셨습니다.\n'+('목록과 상세 화면을 함께 비교한 기록도 남겨 주셨어요. ').repeat(12),'확인 기준을 정리해 주셨어요.\n재검수 답변도 빨랐습니다.']
  ][variant].map(t=>t.slice(0,300).trim())
  const chosen=[[[0,2,3],[1]], [[],[2,4]], [[3],[0,1,4]]][variant]
  const roles=[o,d],first=variant===1?1:0,second=1-first
  async function compose(p,i,text){
    const box=feedback(p),send=btn(box,'후기 제출')
    await send.waitFor()
    assert(await send.isDisabled())
    await box.locator('textarea').fill('   ')
    await box.getByLabel(/공개 개발자 프로필/).check()
    assert(await send.isDisabled())
    await box.getByLabel(/공개 개발자 프로필/).uncheck()
    await box.locator('textarea').fill(text)
    for(const tag of chosen[i]) await box.getByLabel(names[tag]).check()
    if(chosen[i].length===3) assert.equal(await box.locator('.tags input:disabled').count(),2)
    assert(await send.isDisabled())
    await box.getByLabel(/공개 개발자 프로필/).check()
    return send
  }
  async function expectEntry(p,i,both){
    const box=feedback(p)
    await seen(box,'내가 남긴 후기')
    if(both) await seen(box,'받은 후기')
    else await seen(box,'상대방이 후기를 제출하면')
    const order=both?[i,1-i]:[i]
    assert.deepEqual(await box.locator('.review-body').allTextContents(),order.map(k=>entries[k]))
    for(const [n,k] of order.entries())
      assert.deepEqual(await box.locator('.tags').nth(n).locator('.badge').allTextContents(),chosen[k].map(t=>names[t]))
    assert.equal(await btn(box,'후기 제출').count(),0)
  }
  const writer=roles[first],peer=roles[second]
  await openFeedback(writer)
  let duplicate
  if(variant===0){
    duplicate=await writer.context().newPage()
    duplicate.setDefaultTimeout(12000)
    await duplicate.goto(writer.url())
    await openFeedback(duplicate)
    await compose(duplicate,first,'이전 탭에서 입력한 다른 내용입니다.')
  }
  step('first feedback')
  const sendFirst=await compose(writer,first,entries[first])
  const own=await submit(writer,sendFirst,'/feedback')
  assert.equal(own.mine.body,entries[first])
  assert(!own.received)
  await expectEntry(writer,first,false)
  if(duplicate){
    step('duplicate feedback')
    const [res]=await Promise.all([duplicate.waitForResponse(r=>r.url().endsWith('/feedback')&&r.request().method()==='POST'),
      btn(feedback(duplicate),'후기 제출').click()])
    assert.equal(res.status(),409)
    assert.equal((await res.json()).error.code,'STATE_CONFLICT')
    await seen(feedback(duplicate),'이미 제출한 후기를 불러왔어요')
    await expectEntry(duplicate,first,false)
    await feedback(duplicate).scrollIntoViewIfNeeded()
    await snap(duplicate,'duplicate')
    assert.equal(await feedback(duplicate).locator('textarea').count(),0)
    await duplicate.close()
  }
  const publicBox=p=>p.locator('.profile-feedback')
  async function profileTab(p,self){
    const page=await p.context().newPage()
    page.setDefaultTimeout(12000)
    await page.goto(origin+'/team/#/'+(self?'profile':'my-projects'))
    if(!self) await page.getByText('이력과 관리',{exact:true}).click()
    return page
  }
  async function profileCheck(page,author,visible,initial=false){
    const box=publicBox(page)
    const [res]=await Promise.all([
      page.waitForResponse(r=>r.url().includes('/developer-profiles/')&&r.url().includes('/feedback?')),
      (initial?box.locator('button[aria-expanded]'):btn(box,'프로필 새로고침')).click()
    ])
    assert.equal(res.status(),200)
    const data=(await res.json()).data
    assert.equal(data.items.length,visible?1:0)
    await seen(box,'완료한 거래에서 받은 후기')
    if(visible){
      const item=data.items[0]
      assert.deepEqual(Object.keys(item).sort(),['body','feedbackId','tags'])
      assert.equal(item.body,entries[author])
      await box.locator('article > p').waitFor()
      assert.equal(await box.locator('article > p').textContent(),entries[author])
      assert.deepEqual(await box.locator('.badge').allTextContents(),chosen[author].map(t=>names[t]))
    }else{
      await seen(box,'공개된 후기가 없어요.')
      assert.equal(await box.locator('article,.badge').count(),0)
    }
  }
  step('profile before reciprocal submission')
  const ownProfiles=[],counterparts=[]
  for(const p of roles){
    const page=await profileTab(p,true)
    ownProfiles.push(page)
    await profileCheck(page,0,false,true)
  }
  step('verify hidden feedback')
  const hidden=await openFeedback(peer)
  assert(!hidden.mine&&!hidden.received)
  await feedback(peer).locator('textarea').waitFor()
  assert.equal(await feedback(peer).locator('.review-body').count(),0)
  await feedback(peer).scrollIntoViewIfNeeded()
  await snap(peer,'blind')
  step('second feedback')
  const sendSecond=await compose(peer,second,entries[second])
  if(variant===1){
    step('reject feedback link and retry')
    const field=feedback(peer).locator('textarea')
    await field.fill('테스트 링크 https://example.com/synthetic')
    const [rejected]=await Promise.all([
      peer.waitForResponse(r=>r.url().endsWith('/feedback')&&r.request().method()==='POST'),
      sendSecond.click()
    ])
    assert.equal(rejected.status(),400)
    assert.equal((await rejected.json()).error.code,'VALIDATION_FAILED')
    await feedback(peer).locator('[role=alert]').waitFor()
    assert.equal(await feedback(peer).locator('.review-body').count(),0)
    await field.fill(entries[second])
  }
  const both=await submit(peer,sendSecond,'/feedback')
  assert.equal(both.received.body,entries[first])
  await expectEntry(peer,second,true)
  await btn(feedback(writer),'후기 새로고침').click()
  await expectEntry(writer,first,true)
  for(const [i,p] of roles.entries()){
    step('reread feedback and completion '+i)
    await p.reload()
    await statusOf(p,'프로젝트 종료')
    await balance(p,total,0)
    await money(p).getByText('완료 기록 식별 정보',{exact:true}).click()
    await seen(money(p),completion.snapshotHash)
    await seen(money(p),'확정 계약 v1')
    await seen(money(p),'검수 2차 결과')
    await openFeedback(p)
    await expectEntry(p,i,true)
    await feedback(p).evaluate(el=>el.scrollIntoView({block:'center'}))
    await snap(p,(i?'developer':'owner')+'-feedback')
  }
  for(const [i,p] of roles.entries()){
    step('published feedback '+i)
    const page=await profileTab(p,false)
    counterparts.push(page)
    await profileCheck(page,i,true,true)
    await profileCheck(ownProfiles[i],1-i,true)
    await publicBox(page).scrollIntoViewIfNeeded()
    await snap(page,(i?'developer':'owner')+'-counterpart')
  }
  const hiddenFor=new Set()
  for(const recipient of (variant===2?[0,1]:[variant])){
    const fromProfile=variant===1||variant===2&&recipient===0
    step('report '+recipient+(fromProfile?' profile':' workspace'))
    const reporter=roles[recipient],self=ownProfiles[recipient]
    const reason=['SPAM','ABUSE','OTHER'][variant]
    const action='신고하고 숨기기'
    async function prepare(box){
      await box.getByText('후기 신고',{exact:true}).click()
      assert(await btn(box,action).isDisabled())
      await box.getByLabel('신고 사유').selectOption(reason)
      if(variant!==1) await box.getByLabel('증빙 링크').fill('https://example.com/synthetic-report/'+recipient)
    }
    if(variant===0) await prepare(publicBox(self))
    if(variant===1) await prepare(feedback(reporter))
    const box=fromProfile?publicBox(self):feedback(reporter)
    await prepare(box)
    const result=await submit(fromProfile?self:reporter,btn(box,action),'/report')
    if(fromProfile){
      assert.equal(result,true)
      await seen(box,'신고를 기록하고 후기를 숨겼어요.')
      await seen(box,'공개된 후기가 없어요.')
    }else{
      assert(result.reported&&!result.received)
      await seen(box,'신고된 후기는')
    }
    hiddenFor.add(recipient)
    if(variant===0){
      step('report stale public review')
      const [conflict]=await Promise.all([
        self.waitForResponse(r=>r.url().endsWith('/report')&&r.request().method()==='POST'),
        btn(publicBox(self),action).click()
      ])
      assert.equal(conflict.status(),404)
      await btn(publicBox(self),'프로필 새로고침').waitFor()
      await publicBox(self).scrollIntoViewIfNeeded()
      await snap(self,'stale-report')
      await seen(publicBox(self),'최신 공개 목록을 불러왔어요')
      await seen(publicBox(self),'공개된 후기가 없어요.')
      assert.equal(await publicBox(self).locator('h3').count(),1)
    }else if(variant===1){
      step('report stale workspace review')
      const [conflict]=await Promise.all([
        reporter.waitForResponse(r=>r.url().endsWith('/report')&&r.request().method()==='POST'),
        btn(feedback(reporter),action).click()
      ])
      assert.equal(conflict.status(),404)
      await seen(feedback(reporter),'신고된 후기는')
      assert.deepEqual(await feedback(reporter).locator('.review-body').allTextContents(),[entries[recipient]])
    }
    for(const [i,p] of roles.entries()){
      step('recheck profile and original '+i)
      await profileCheck(ownProfiles[i],1-i,!hiddenFor.has(i))
      await profileCheck(counterparts[i],i,!hiddenFor.has(1-i))
      if(i===recipient){
        await publicBox(ownProfiles[i]).evaluate(el=>el.scrollIntoView({block:'center'}))
        await snap(ownProfiles[i],(i?'developer':'owner')+'-hidden')
      }
      await p.reload()
      await statusOf(p,'프로젝트 종료')
      await money(p).getByText('완료 기록 식별 정보',{exact:true}).click()
      await seen(money(p),completion.snapshotHash)
      const current=await openFeedback(p)
      assert.equal(current.mine.body,entries[i])
      assert.equal(current.reported,hiddenFor.has(i))
      if(hiddenFor.has(i)){
        assert(!current.received)
        await seen(feedback(p),'신고된 후기는')
        assert.deepEqual(await feedback(p).locator('.review-body').allTextContents(),[entries[i]])
        assert.deepEqual(await feedback(p).locator('.badge').allTextContents(),chosen[i].map(t=>names[t]))
      }else await expectEntry(p,i,true)
      await feedback(p).scrollIntoViewIfNeeded()
      await snap(p,(i?'developer':'owner')+'-after-report-'+recipient)
    }
  }
  for(const page of [...ownProfiles,...counterparts]) await page.close()
  assert.deepEqual(blocked,[])
  assert.deepEqual(errors,[])
  console.log('PASS',variant)
}catch(e){
  console.error('FAIL',stage,e.message.slice(0,450))
  for(const [i,p] of pages.entries()){
    console.log(i,new URL(p.url()).hash.split('?')[0],await p.locator('[role=alert]').allInnerTexts().catch(()=>[]))
    await snap(p,'error'+i).catch(()=>{})
  }
  process.exitCode=1
}finally{await browser?.close();await server.close()}
