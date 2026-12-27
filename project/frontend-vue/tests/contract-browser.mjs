// A fresh headless profile drives the built team app. No API stubs or personal browser state.
import { build, preview } from 'vite'
import { spawn } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { readFile, mkdtemp, rm, access } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { once } from 'node:events'

const env=process.env
const dist=env.CONTRACT_BROWSER_DIST
const browser=env.CONTRACT_BROWSER_EXE
const flags=['VITE_CONTRACT_INTELLIGENCE_ENABLED','VITE_CONTRACT_PAYMENT_REVIEW','VITE_CONTRACT_CLAUSES_ENABLED']

// This function is sent only to the temporary test page, never included in the app bundle.
async function exercise({login,owner,finish}) {
  let stage='LOGIN'
  const get=(selector,root=document)=>root.querySelector(selector)
  const check=ok=>{if(!ok) throw new Error(stage)}
  // Expected values from the pinned synthetic replay, independent of the UI projection.
  const expectedLaws={
    '지급':['민법 제656조 제2항','2026-03-17','284415'],
    '준용':['민법 제665조 제2항','2026-03-17','284415'],
    '개인정보':['개인정보 보호법 제29조','2026-09-11','283839'],
    '손해배상':['민법 제390조','2026-03-17','284415'],
    '분쟁 해결':['민사소송법 제29조 제1항·제2항','2026-10-02','290113'],
    '저작재산권 양도':['저작권법 제45조 제1항','2026-10-29','285693'],
    '소스코드 이용허락':['저작권법 제46조 제1항','2026-10-29','285693'],
    '하자보수':['민법 제667조 제1항','2026-03-17','284415'],
  }
  const checkLaw=(law,name)=>{
    const [label,date,mst]=expectedLaws[name]
    const title=get('summary',law).innerText
    check(title.includes(label) && title.includes(date+' 시행'))
    check(get('p.article-text',law).innerText.trim())
    check(get('a',law).href==='https://www.law.go.kr/DRF/lawService.do?target=eflaw&type=XML&MST='+mst+'&efYd='+date.replaceAll('-',''))
  }
  const wait=async(read,ms=25000)=>{
    const end=Date.now()+ms
    do {
      const result=read()
      if(result) return result
      if(get('.contract-ai [role=alert]')) throw new Error(stage)
      await new Promise(resolve=>setTimeout(resolve,100))
    } while(Date.now()<end)
    throw new Error(stage)
  }
  const fill=(el,value)=>{
    el.value=value
    el.dispatchEvent(new Event('input',{bubbles:true}))
  }
  const click=el=>{
    check(el && !el.disabled && el.getClientRects().length)
    el.scrollIntoView({block:'center',behavior:'instant'})
    el.click()
  }
  let outcome='FAIL'
  try {
    const user=await wait(()=>get('input[autocomplete=username]'))
    fill(user,login)
    fill(get('input[autocomplete=current-password]',user.form),'Synthetic-matching-password!')
    await new Promise(resolve=>setTimeout(resolve,50))
    user.form.requestSubmit()
    stage='CONTRACT_ROUTE'
    const panel=await wait(()=>get('section.contract-ai'))
    check(location.hash.startsWith('#/selected-contract/'))
    const prepare=get('.ai-heading button',panel)
    await wait(()=>!prepare.disabled)
    stage='PREVIEW'
    click(prepare)
    const facts=await wait(()=>get('.facts-grid',panel))
    check(facts.innerText.includes('3,010,000원') && facts.innerText.includes('23일'))
    const comparison=get('.source-compare',panel)
    click(get('summary',comparison))
    check(get('.source-pair',comparison).innerText.includes('공고 원문'))
    check(get('.source-pair',comparison).innerText.includes('계약 초안'))
    stage='INSPECTION'
    const inspection=get('.inspection',panel)
    click(get('summary',inspection))
    const period=get('.inspection-period',inspection).innerText
    check(period.includes('납품 제출일') && period.includes('3일') && period.includes('2일'))
    const criteria=[...inspection.querySelectorAll('.requirement')]
    check(criteria.length===2 && criteria.every(c=>c.innerText.includes('의뢰인') &&
      c.innerText.includes('PC와 휴대폰의 테스트 사이트') && c.scrollWidth<=c.clientWidth+2))
    check(criteria.some(c=>c.innerText.includes('메뉴와 가격 표시')))
    check(criteria.some(c=>c.innerText.includes('예약 간격30분·사장님 승인 😀')))
    check(panel.scrollWidth<=panel.clientWidth+2)
    click(get('summary',inspection))
    stage='CONDITIONAL_SOURCES'
    const guides=[...panel.querySelectorAll('.condition-guide')]
    check(guides.length===6)
    for (const guide of guides) {
      const topic=guide.closest('details')
      click(get('summary',topic))
      check(get('strong',guide).innerText.endsWith('?'))
      check(get('p',guide).innerText.length>20)
      for (const source of guide.querySelectorAll('details')) {
        click(get('summary',source))
        check(get('summary',source).innerText.includes('시행'))
        check(get('a',source).href.startsWith('https://www.law.go.kr/DRF/lawService.do?'))
        check(get('.article-text',source).innerText.trim().length>0)
        check(panel.scrollWidth<=panel.clientWidth+2)
      }
      click(get('summary',topic))
    }
    check(panel.querySelectorAll('.condition-guide .citation').length===7)
    check(panel.querySelectorAll('.condition-guide p.article-text').length===9)
    stage='CLAUSE_CARDS'
    const cards=Array.from(panel.querySelectorAll('.clause-checks > details'))
    check(cards.length===12)
    // Reloaded drafts show saved terms read-only until proposal preview.
    // The owner can still change an applied clarification without saving it.
    const edit=get('#initial-scope .selection-applied select')
    check(Boolean(edit)===owner)
    if(owner) {
      stage='PAYMENT'
      const payment=get('.payment-check',panel)
      click(get('button',payment))
      await wait(()=>get('details',payment),250000)
      check(payment.innerText.includes('지급 기한') && payment.innerText.includes('AI가 제안한 확인 질문'))
      for(const name of ['지급','준용']){
        stage=name==='지급'?'PAYMENT_ARTICLE':'PAYMENT_CONTEXT'
        const matches=Array.from(payment.querySelectorAll('details')).filter(node=>
          get('summary',node).textContent.includes(expectedLaws[name][0]))
        check(matches.length===1)
        click(get('summary',matches[0]))
        checkLaw(matches[0],name)
        check(get('p.article-text',matches[0]).innerText.trim().startsWith('②'))
      }
      let count=0
      for(const [i,card] of cards.entries()) {
        stage='CLAUSE_'+i
        const summary=get('summary',card)
        const name=summary.firstChild.textContent.trim()
        click(summary)
        check(get('.clause-original',card).innerText.trim())
        click(get('button',card))
        const question=await wait(()=>get('strong[role=status]',card),250000)
        check(question.innerText.endsWith('?'))
        const law=get('details',card)
        const expected=Object.hasOwn(expectedLaws,name)
        check(Boolean(law)===expected)
        if(law) {
          count++
          click(get('summary',law))
          checkLaw(law,name)
        } else check(card.innerText.includes('법률 적용 판단은 보류') && !get('a',card))
        click(summary)
      }
      check(count===6)
      stage='UNSAVED_EDIT'
      check(edit.value && !edit.disabled)
      edit.value=''
      edit.dispatchEvent(new Event('change',{bubbles:true}))
      await wait(()=>!get('.facts-grid',panel) && prepare.disabled)
      check(!get('.payment-check',panel) && !get('.clause-checks',panel))
    } else {
      stage='DEVELOPER_READ'
      check(!get('.clause-checks strong[role=status]',panel))
      check(!get('.payment-check details',panel))
      check(panel.scrollWidth<=panel.clientWidth+2)
      for(const name of ['개인정보','검수 기준']){
        stage=name==='개인정보'?'DEVELOPER_PRIVACY':'DEVELOPER_ACCEPTANCE'
        const card=cards.find(c=>get('summary',c).firstChild.textContent.trim()===name)
        check(card)
        click(get('summary',card))
        click(get('button',card))
        const question=await wait(()=>get('strong[role=status]',card),90000)
        check(question.innerText.endsWith('?'))
        if(name==='개인정보'){
          const law=get('details',card)
          check(law && question.innerText.includes('접근'))
          click(get('summary',law))
          checkLaw(law,name)
        } else check(card.innerText.includes('법률 적용 판단은 보류') && !get('a',card))
        check(!get('#initial-scope select, #initial-terms textarea') && panel.scrollWidth<=panel.clientWidth+2)
      }
      check(panel.querySelectorAll('.clause-checks strong[role=status]').length===2)
      check(!get('.payment-check details',panel))
      stage='DEVELOPER_TWO_REVIEWS'
    }
    outcome='PASS'
  } finally {
    await fetch(finish,{method:'POST',body:outcome+' '+stage,credentials:'omit'})
  }
}

async function run({port,app,workspace,revision,owner,developer}) {
  assert(Number.isInteger(port) && port>1023 && port<=65535)
  for(const id of [app,workspace,revision]) assert(/^[1-9][0-9]{0,18}$/.test(id))
  for(const login of [owner,developer]) assert(/^m_[a-f0-9]{12}$/.test(login))
  assert.notEqual(owner,developer)
  const host='127.0.0.1', uiPort=Number(env.CONTRACT_BROWSER_PORT)
  const origin='http://'+host+':'+uiPort
  const html=await readFile(join(dist,'team/index.html'),'utf8')
  const target='/selected-contract/'+app+'?workspace='+workspace
  const prefix='/api/v1/workspaces/'+workspace+'/revisions/'+revision+'/contract-intelligence/'
  let active=null
  const server=await preview({
    configFile:false,logLevel:'error',build:{outDir:dist},
    preview:{host,port:uiPort,strictPort:true,cors:false,open:false,
      proxy:{'/api':{target:'http://'+host+':'+port,changeOrigin:false}}},
    plugins:[{name:'synthetic-contract-test',configurePreviewServer(s){
      s.middlewares.use((req,res,next)=>{
        if(req.headers.host!==host+':'+uiPort || !active) return res.writeHead(403).end()
        const path=req.url.split('?')[0]
        if(req.method==='GET' && req.url===active.entry) {
          const script='('+exercise.toString()+')('+JSON.stringify(active.params)+')'
          res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store',
            'Content-Security-Policy':"default-src 'self'; script-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; frame-ancestors 'none'"})
          return res.end(html.replace('</body>','<script>'+script+'</script></body>'))
        }
        if(req.method==='POST' && path===active.params.finish && req.headers.origin===origin) {
          const session=active
          let message=''
          req.on('data',data=>{if(message.length<80) message+=data})
          req.on('end',()=>{res.writeHead(204).end();session.done(message)})
          return
        }
        if(path.startsWith('/api/')) {
          const allowed=active.params.owner ? /^(payment|clauses\/[A-Z_]+)\/(start|poll)$/ :
            /^clauses\/(PRIVACY|ACCEPTANCE)\/(start|poll)$/
          const review=path.startsWith(prefix) && (path===prefix+'preview' || allowed.test(path.slice(prefix.length)))
          if(req.method!=='GET' && !(req.method==='POST' && (review || path==='/api/v1/sessions'))) {
            active.blocked=true
            return res.writeHead(403).end()
          }
          if(review || path==='/api/v1/sessions') active.paths.add(path)
        }
        next()
      })
    }}]
  })
  try {
    for(const login of [owner,developer]) {
      const isOwner=login===owner
      const profile=await mkdtemp(join(tmpdir(),'ttalggak-contract-browser-'))
      const result=Promise.withResolvers()
      active={entry:'/team/?probe='+randomUUID(),params:{owner:isOwner,login,finish:'/check-'+randomUUID()},
        done:result.resolve,paths:new Set(),blocked:false}
      const url=origin+active.entry+'#/login?next='+encodeURIComponent(target)
      const child=spawn(browser,['--headless','--no-first-run','--no-default-browser-check','--disable-background-networking',
        '--disable-sync','--disable-extensions','--disable-gpu','--user-data-dir='+profile,
        '--window-size='+(isOwner?'1280,920':'440,900'),url],{windowsHide:true,stdio:'pipe'})
      child.stdin.end()
      child.stdout.resume()
      child.stderr.resume()
      const timer=setTimeout(()=>result.reject(new Error('BROWSER_TIMEOUT')),isOwner?420000:240000)
      child.once('error',()=>result.reject(new Error('BROWSER_START')))
      child.once('exit',()=>result.reject(new Error('BROWSER_EXIT')))
      try {
        const message=await result.promise
        if(message!==(isOwner?'PASS UNSAVED_EDIT':'PASS DEVELOPER_TWO_REVIEWS'))
          throw new Error(/^FAIL [A-Z_0-9]{1,30}$/.test(message)?message:'BAD_RESULT')
        const paths=[...active.paths]
        assert(!active.blocked && paths.includes('/api/v1/sessions'))
        assert(paths.includes(prefix+'preview'))
        assert.equal(paths.filter(p=>p.endsWith('/start')).length,isOwner?13:2)
        if(!isOwner) for(const task of ['PRIVACY','ACCEPTANCE']) assert(paths.includes(prefix+'clauses/'+task+'/poll'))
        console.log(isOwner?'PASS OWNER_LOGIN_13_REVIEWS_EDIT_RESET':'PASS DEVELOPER_LOGIN_2_REVIEWS_NO_EDIT')
      } finally {
        clearTimeout(timer)
        active=null
        if(child.exitCode===null && child.pid) {
          const exited=once(child,'exit')
          child.kill()
          await exited
        }
        await rm(profile,{recursive:true,force:true,maxRetries:8,retryDelay:200})
      }
    }
  } finally {await server.close()}
}

try {
  await access(browser)
  if(process.argv[2]==='--build'){
    assert(flags.every(k=>env[k]==='true'))
    assert((await readFile('src/team/InitialContract.vue','utf8')).includes('<ContractIntelligencePanel'))
    await build({envFile:false,logLevel:'error',build:{outDir:dist,emptyOutDir:false}})
    const html=await readFile(join(dist,'team/index.html'),'utf8')
    assert(html.includes('</body>') && html.includes('/assets/'))
    console.log('BROWSER_TEAM_BUILD_READY')
  } else {
    let input=''
    for await(const data of process.stdin) input+=data
    await run(JSON.parse(input))
  }
} catch(error){
  console.error('CONTRACT_BROWSER_FAILED',/^(FAIL [A-Z_0-9]+|BROWSER_[A-Z]+|BAD_RESULT)$/.test(error.message)?error.message:
    [error.code||error.name,error.syscall?.split(' ')[0]].filter(Boolean).join(' '))
  process.exitCode=1
}
