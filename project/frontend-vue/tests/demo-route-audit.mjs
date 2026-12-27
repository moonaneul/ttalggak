// Usage from project/frontend-vue: node tests/demo-route-audit.mjs <seed receipt> <local report>
// Use only the isolated demo catalog. A successful check covers navigation, rendering
// and error/overflow signals, not every business action available at that destination.
import {createRequire} from 'node:module'
import {readFileSync, writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const {chromium}=createRequire(import.meta.url)(process.env.DL_PLAYWRIGHT || 'playwright')
const state=JSON.parse(readFileSync(process.argv[2], 'utf8'))
const {baseUrl,market,accounts,projects}=state
assert.equal(state.status,'READY')
assert.match(baseUrl,/^http:\/\/127\.0\.0\.1:\d+$/)
const base=baseUrl+'/team/#'
const browser=await chromium.launch({headless:true,executablePath:process.env.DL_CHROME || undefined})
const sessions=new Map()
async function openAs(role,width=1280){
  if(sessions.has(role)){
    const p=sessions.get(role)
    await p.setViewportSize({width,height:900})
    return p
  }
  const page=await browser.newPage({viewport:{width,height:900},locale:'ko-KR',reducedMotion:'reduce'})
  page.setDefaultTimeout(16000)
  await page.route('**/*', route=>new URL(route.request().url()).origin===baseUrl ? route.continue() : route.abort())
  if(role!=='guest'){
    await page.goto(base+'/login')
    await page.getByLabel('아이디',{exact:true}).fill(accounts[role].loginId)
    await page.getByLabel('비밀번호',{exact:true}).fill(state.password)
    const login=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/sessions') && r.request().method()==='POST')
    await page.getByRole('button',{name:'로그인',exact:true}).click()
    const response=await login
    assert.ok(response.ok(),role+' login '+response.status())
    await page.waitForURL(url=>!url.hash.includes('/login'))
    await page.waitForLoadState('networkidle')
  }
  sessions.set(role,page)
  return page
}
const selectionPage=await openAs('python')
const selection=await selectionPage.request.get(baseUrl+'/api/v1/selection-offers/'+market.pendingSelection)
assert.equal(selection.status(),200)
const {applicationId}= (await selection.json()).data
assert.match(String(applicationId),/^\d+$/)
// Keep the authenticated developer session for both viewport passes.
const posting='/postings/'+market.postings.restaurant.postingId
const application='/applications/'+market.applicationWithReply+'/history'
const work='/projects/'+projects.develop.workspaceId
const cases=[
 ['guest','/'],['guest','/login'],['guest','/signup','/login'],['guest','/register'],['guest','/signup/local'],
 ['guest','/recruitment'],['guest',posting+'?from=recruitment','/login'],['guest','/recruitment?posting='+market.postings.restaurant.postingId],['guest','/reference-projects/1','/recruitment'],
 ['guest','/change','/login'],['guest','/missing-page','/'],
 ...['/','/home','/mypage','/intake?draft=new','/developers','/developers/'+accounts.java.memberId,
 '/dashboard','/my-projects','/postings',posting,posting+'/applications',posting+'/recommendations',
 '/notifications','/account',work+'/history',work+'/contracts/1','/projects','/requests?box=sent'].map(url=>['shop',url]),
 ['shop','/postings/new','/intake'],['shop','/admin/reports','/'],['shop','/admin/restrictions','/'],
 ['java','/applications'],['java',application],['java','/profile'],['web','/requests'],
 ['studio','/invitations/sent'],['vue','/invitations/received'],
 ['academy','/selected-contract/'+applicationId],['python','/selected-contract/'+applicationId],
 ['academy','/initial-contract/'+projects.agreement.invitationId],['python','/initial-contract/'+projects.agreement.invitationId],
 ['studio','/initial-contract/'+projects.invited.invitationId],['vue','/initial-contract/'+projects.invited.invitationId],
]
for(const [name,sections] of Object.entries({
 develop:['contract','change','delivery','closure'],change:['change','contract'],review:['documents','delivery','review'],
 correction:['change','review','delivery'],payment:['settlement','review'],completed:['contract','delivery','review','settlement','feedback']
})){
  const p=projects[name]
  for(const section of sections) for(const actor of [p.client,p.developer]){
    cases.push([actor,'/change?workspace='+p.workspaceId+'&section='+section])
  }
}
const results=[]
const roles=[...new Set(cases.map(([role])=>role))]
async function audit(role,width){
  const page=await openAs(role,width)
  const errors=[],bad=[],requests=[]
  page.on('pageerror',e=>errors.push(e.name))
  page.on('response',r=>{
    const path=new URL(r.url()).pathname
    if(!path.startsWith('/api/'))return
    requests.push(r.status())
    if(r.status()>=400 && !(role==='guest' && path==='/api/v1/members/me' && r.status()===401))bad.push([path,r.status()])
  })
  for(const [,url,expected=url.split('?')[0]] of cases.filter(([a])=>a===role)){
    errors.length=bad.length=requests.length=0
    const row={role,url,expected,width}
    try{
      await page.goto('about:blank')
      await page.goto(base+url)
      await page.waitForFunction(path=>location.hash.split('?')[0]==='#'+path,expected,{timeout:3500})
      await page.waitForTimeout(200)
      await page.waitForLoadState('networkidle')
      await page.evaluate(()=>document.fonts.ready)
      Object.assign(row,await page.evaluate(()=>{
        const main=document.querySelector('main')||document.body
        const visible=q=>[...main.querySelectorAll(q)].filter(x=>x.getClientRects().length)
        return {actual:location.hash.split('?')[0],title:document.title,chars:main.innerText.trim().length,
          heading:visible('h1,h2,h3').map(x=>x.innerText.slice(0,38)).slice(0,5),
          landmarks:document.querySelectorAll("main").length, controls:visible('a,button,input,select,textarea').length,
          alerts:visible('[role=alert],.error-message').map(x=>x.innerText.slice(0,75)).filter(Boolean),
          overflow:Math.max(0,document.documentElement.scrollWidth-window.innerWidth)}
      }))
      row.ok=row.actual==="#"+expected && row.chars>0 && row.landmarks===1 && row.heading.length>0 && row.overflow<=1 && (url==='/signup' ? row.alerts.some(t=>t.includes("가입 요청이 만료")) : !row.alerts.length) && !bad.length && !errors.length
    }catch(e){row.ok=false;row.error=e.message.split("\n")[0].slice(0,90);row.actual=new URL(page.url()).hash.split('?')[0]}
    results.push({...row,errors:[...errors],bad:[...bad],responses:requests.length})
  }
  page.removeAllListeners("response")
  page.removeAllListeners("pageerror")
}
try{
  for(const width of [1280,390]){
    const queue=[...roles]
    await Promise.all(Array.from({length:3},async()=>{
      while(queue.length){
        const role=queue.shift()
        try{await audit(role,width)}catch(e){console.error(role,e.message.split('\n')[0])}
      }
    }))
    const checked=results.filter(r=>r.width===width)
    console.log(width,checked.length,'of',cases.length,'checks',checked.filter(r=>!r.ok).length,'need review')
  }
}finally{
  await browser.close()
  writeFileSync(process.argv[3],JSON.stringify(results,null,2))
}
assert.equal(results.length,2*cases.length)
assert.ok(results.every(r=>r.ok),'Inspect failed routes in the local report')
