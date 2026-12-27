// Browser rendering regression for real Vue pages with deterministic in-memory HTTP responses.
import { createRequire } from 'node:module'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { mockTeam } from './visual-fixtures.mjs'

const { chromium } = createRequire(import.meta.url)(process.env.DL_PLAYWRIGHT || 'playwright')
const output = resolve(process.env.UI_CAPTURES || 'verification/team-ui')
const baseline = Boolean(process.env.UI_BASELINE)
const server = await createServer({root: resolve(process.env.UI_BASELINE || '.'),server:{host:'127.0.0.1',port:5198,hmr:false}})
await server.listen()
const base = new URL('/team/#', server.resolvedUrls.local[0]).href
const browser = await chromium.launch({ headless:true, executablePath: process.env.DL_CHROME || undefined })
const reports = [], errors = []
const widths = (process.env.UI_WIDTHS || '1440,930,390,360').split(',').map(Number)
const entries = {
  login:'/login', home:baseline ? '/' : '/home', postings:'/postings', recommend:'/postings/24/recommendations',
  ...(baseline ? {} : {publicHome:'/', publicBrowse:'/recruitment', publicDetail:'/postings/24?from=recruitment'}),
  compare:'/postings/24/applications', consult:'/intake', profile:'/profile', change:'/change?workspace=1',
  ...(baseline ? {} : {compound:'/postings/24/recommendations'}), review:'/change?workspace=1', none:'/postings/24/recommendations', register:'/register',
}
const run = async (width, screen, path) => {
  const page = await browser.newPage({ viewport:{width, height: width < 500 ? 844 : 980}, locale:'ko-KR', reducedMotion:'reduce' })
  page.setDefaultTimeout(6500)
  page.on('pageerror', e => errors.push([width,screen,e.message]))
  const guest = ['login','register','publicHome','publicBrowse','publicDetail'].includes(screen)
  const {unexpected} = await mockTeam(page, {guest,changeMode:screen==='change',noMatch:screen==='none',reviewDelay:450})
  if (screen==='compound') {
    await page.route('**/api/v1/postings/24', async route=>{
      const items=['강사 일정을 조회합니다.', '수강료 납부를 확인합니다.'].map((text,i)=>({itemId:String(61+i),title:'의뢰 범위',state:'KNOWN',kind:'FEATURE',text}))
      await route.fulfill({json:{data:{postingId:'24',status:'OPEN',recruitDeadline:'2099-01-01T00:00:00Z',title:'학원 관리',brief:'강사 일정을 조회하고, 수강료를 냈는지도 확인하고 싶습니다.',items}}})
    })
    await page.route('**/api/v1/postings/24/recommendations', route=>route.fulfill({json:{data:{
      job:{aiRunId:'91',status:'SUCCEEDED'},developers:[{nickname:'학원웹',memberId:'5018',headline:'학원 관리 화면 개발',skills:['Vue'],experienceTitles:['수강료 납부 확인'],matchedItemIds:['62'],unverifiedItemIds:['61'],reasons:['수강료 납부 이력을 조회하는 기능을 만들었습니다.']}],
      eligibleCandidateCount:85, consideredCandidateCount:20, coverageLimited:true,
    }}}))
  }
  const role = (type,name) => page.getByRole(type,{name,exact:true})
  const btn = n => role('button',n)
  const ready = n => page.getByText(n,{exact:true}).first().waitFor()
  const label = n => page.getByLabel(n,{exact:true})
  const measure = async(name, region) => {
    await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode().catch(()=>{})))})
    await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
    const size = await page.evaluate(()=>({doc:document.documentElement.scrollWidth,h:document.documentElement.scrollHeight}))
    reports.push({width,name,...size})
    if(!baseline && size.doc>width+1) errors.push([width,screen,'width '+size.doc,await page.evaluate(()=>[...document.querySelectorAll('main *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,5).map(e=>e.tagName+'.'+e.className))])
    if(process.env.UI_NO_SHOTS) return
    const path = resolve(output, name + '-' + width + '.png')
    if (region) await region.first().screenshot({path,animations:'disabled'})
    else {
      await page.evaluate(()=>window.scrollTo(0,0))
      await page.screenshot({path,fullPage:true, animations:'disabled'})
    }
  }
  try {
    await page.goto(base+path)
    await page.locator('h1').first().waitFor()
    if(screen.startsWith('public')) {
      await ready('공방 비품 입출고 관리')
      assert.equal(new URL(page.url()).hash, '#' + path)
      assert.equal(await role('link','마이페이지').count(),0)
      assert.equal(await btn('지원하기').count(),0)
      if (screen==='publicHome') {
        await role('heading','딸깍 이용 안내').waitFor()
        await role('link','의뢰 시작하기').waitFor()
        await role('link','공고 둘러보기').waitFor()
      }
      if (screen==='publicBrowse') await label('공고 제목 검색').waitFor()
      if (screen==='publicDetail') await role('link','로그인하고 지원하기').waitFor()
    }
    if(screen==='home') await ready('공방 장비 대여 사이트')
    if(screen==='postings') await ready('공방 비품 입출고 관리')
    if(screen==='recommend') await ready('창고지기')
    if(screen==='compound') {
      await ready('학원웹')
      assert.match(await page.locator('.verify').innerText(),/강사 일정을 조회합니다/)
      assert.match(await page.locator('.match-line').innerText(),/수강료 납부를 확인합니다/)
      assert.equal(await page.getByRole('button',{name:'강사 일정을 조회합니다.'}).count(),1)
    }
    if(screen==='none') await page.getByText(/일치하는 근거를 찾지 못했어요/).waitFor()
    if(screen==='profile') await btn('프로필 저장').waitFor()
    if(screen==='register') await btn('가입하기').waitFor()
    if(screen==='consult') {
      await btn('공방 비품 입출고 관리 열기').click()
      await ready('추가 질문')
      await measure('consult-panel',page.locator('.consult-panel'))
    }
    if(screen==='compare') {
      await btn('제출 제안 비교 열기').click()
      await page.locator('[data-result=NEEDS_CONFIRMATION]').waitFor()
      const table = page.getByRole('region', { name:'공고 요구사항별 제안 비교표' })
      if (width <= 640) assert.ok(await table.evaluate(el => el.scrollWidth <= el.clientWidth + 1))
      await table.locator('summary').first().click()
      await table.getByText('지원서 답변 · 입출고 이력', {exact:true}).first().waitFor()
      await measure('matrix',page.locator('.comparison'))
    }
    if(screen==='change') {
      await label('요청 내용').fill('대여 당일에도 문자를 한 번 더 보내 주세요.')
      await btn('변경 요청 등록').click()
      const start = btn('AI 분석 요청')
      await start.waitFor()
      assert.equal(await start.isEnabled(),false)
      await page.getByRole('checkbox',{name:/이 요청의 AI 검토/}).check()
      await start.click()
      await ready('계약을 변경해야 할 수 있어요')
      const region=role('list','현행 계약 근거')
      await region.locator('summary').click()
      await region.getByText('agreement-12-requirement-3').waitFor()
      await measure('scope',page.locator('.columns'))
    }
    if(screen==='review') {
      await page.getByLabel('검수 납품본').selectOption('81')
      if (!baseline) {
        const details = page.locator('.manual article .check-details')
        await details.first().waitFor()
        assert.equal(await details.count(), 1)
        assert.equal(await details.locator('dd').nth(0).textContent(), 'Chrome · 합성 기기')
        assert.equal(await details.locator('dd').nth(1).textContent(), '작업대 A, 오후 1시\n예약 번호 ' + 'X'.repeat(54))
        assert.equal(await details.locator('a').getAttribute('href'), 'https://example.invalid/workshop')
        await measure('manual-verification', details)
        const fits = await details.evaluate(el => {
          const article = el.closest('article').getBoundingClientRect()
          return [el, ...el.querySelectorAll('dt, dd, a')].every(item => {
            const rect = item.getBoundingClientRect()
            return rect.left >= article.left - 1 && rect.right <= article.right + 1
          })
        })
        assert.ok(fits, '직접 검수 시험 정보와 연결 증빙이 화면을 벗어납니다. ' + width + 'px')
      }
      const guide=btn('AI 검수 안내 요청')
      await page.locator('[data-review-key="501/1"]').waitFor()
      await page.locator('[data-review-key="501/1"] summary').click()
      assert.equal(await guide.isEnabled(),false)
      await page.getByRole('checkbox',{name:/AI 검수 안내 이용/}).check()
      await guide.click()
      if(!baseline) {
        await ready('새 검수 안내를 요청하고 있어요.')
        assert.equal(await page.locator('[data-review-key="501/1"]').count(),0)
      }
      await page.locator('[data-review-key="502/1"]').waitFor()
      const row=page.locator('[data-review-key="502/1"]')
      await row.locator('summary').click()
      assert.match(await row.locator('small').innerText(),/agreement-12-criterion-1/)
      assert.equal(await page.locator('[data-review-key^="502/"]').count(),3)
      if(!baseline) await measure('guide', page.locator('.guide-result'))
      else await measure('guide', page.locator('.review [aria-live="polite"]'))
    }
    await measure(screen)
    if(screen==='publicHome') {
      let calls = 0
      await page.route(/\/api\/v1\/postings(?:\?|$)/, r => {
        calls++
        return calls === 1
          ? r.fulfill({status:503,json:{error:{code:'TEMPORARY_ERROR'}}})
          : r.fulfill({json:{data:{items:[],nextCursor:null}}})
      })
      await page.reload()
      await ready('공고를 불러오지 못했습니다.')
      await btn('다시 불러오기').click()
      await ready('지금 모집 중인 공고가 없습니다.')
      assert.equal(calls,2)
      assert.equal(await page.getByText('공방 비품 입출고 관리',{exact:true}).count(),0)
      await role('link','의뢰 시작하기').click()
      await page.waitForURL(url => url.hash.startsWith('#/login?') &&
        new URLSearchParams(url.hash.split('?')[1]).get('next') === '/intake')
    }
    if(screen==='review' && !baseline) {
      await page.route('**/api/v1/inspections/81/guides', r=>r.fulfill({status:503,json:{error:{code:'TEMPORARY_ERROR'}}}))
      await btn('AI 검수 안내 요청').click()
      await page.getByText(/이전 검수 안내가 표시됩니다/).waitFor()
      assert.equal(await page.locator('[data-review-key^="502/"]').count(),3)
      await page.unroute('**/api/v1/inspections/81/guides')
      await page.route('**/api/v1/ai-runs/502', r=>r.fulfill({json:{data:{aiRunId:'501',status:'SUCCEEDED',result:null}}}))
      await btn('AI 검수 안내 요청').click()
      await page.getByText(/응답이 일치하지 않아요/).waitFor()
      assert.equal(await page.locator('[data-review-key]').count(),0)
    }
    if(screen==='home' && !baseline) {
      await page.getByLabel('참여 역할').selectOption('DEVELOPER')
      await page.getByText('공방 장비 대여 사이트',{exact:true}).waitFor({state:'hidden'})
      await btn('필터 초기화').click()
      await ready('공방 장비 대여 사이트')
      if(width<1000) { await btn('전체 메뉴 보기').click(); await btn('메뉴 한 줄로 보기').click() }
      assert.equal(await role('navigation','주요 메뉴').getByRole('link').count(),12)
      await role('navigation','주요 메뉴').getByRole('link',{name:'개발자 프로필'}).click()
      await btn('프로필 저장').waitFor()
      const active = page.locator('.destinations a[aria-current=page]')
      assert.equal(await active.count(), 1)
      assert.equal(await active.getAttribute('href'), '#/profile')
      await active.evaluate(link => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
      assert.ok(await active.evaluate(a=>{
        const box = a.parentElement.getBoundingClientRect(), r = a.getBoundingClientRect()
        return r.left >= box.left - 1 && r.right <= box.right + 1
      }), '현재 메뉴가 화면 안에 보여야 합니다')
      const cropped = await page.locator('.service-nav').evaluate(nav => {
        const track = nav.querySelector('.destinations').getBoundingClientRect()
        const truncated = [...nav.querySelectorAll('.destinations a')].filter(link => {
          const rect = link.getBoundingClientRect()
          if (rect.right <= track.left + 1 || rect.left >= track.right - 1) return false
          return rect.left < track.left - 1 || rect.right > track.right + 1 || link.scrollWidth > link.clientWidth + 1
        }).map(link => link.textContent)
        const name = nav.querySelector('.who > span:last-child')
        if (!name || !name.clientWidth || name.scrollWidth > name.clientWidth + 1) truncated.push('계정명')
        return truncated
      })
      assert.deepEqual(cropped, [], '화면에 보이는 메뉴와 계정명은 일부가 잘리면 안 됩니다')
    }
    if(screen==='recommend' && !baseline) {
      await btn('재고 조회').click()
      assert.equal(await page.locator('.candidate').count(),2)
      await label('추천 후보 검색').fill('모아랩')
      await btn('검색 초기화').click()
      assert.equal(await page.locator('.candidate').count(),4)
      await label('추천 후보 검색').fill('창고지기')
      await btn('지원 요청').click()
      await label('지원 요청 메시지').fill('재고 조회 업무에 지원해 주세요.')
      const original = page.viewportSize()
      await page.setViewportSize({width, height:320})
      await page.waitForFunction(() => {
        const field = document.activeElement
        if (!(field instanceof HTMLTextAreaElement)) return false
        const box = field.getBoundingClientRect()
        return box.top >= 0 && box.bottom <= innerHeight
      })
      assert.equal(await label('지원 요청 메시지').inputValue(),'재고 조회 업무에 지원해 주세요.')
      await page.setViewportSize(original)
      await btn('지원 요청 보내기').click()
      await ready('요청 보냄')
    }
    if(screen==='none' && !baseline) {
      await label('개발자 ID로 찾기').fill('5004')
      await btn('공개 프로필 조회').click()
      await role('article','공개 개발자 프로필').waitFor()
      assert.equal(await btn('AI 추천 실행').isEnabled(),false)
      await page.getByRole('checkbox',{name:/개발자 추천을 위한 데이터 이용/}).check()
      assert.equal(await btn('AI 추천 실행').isEnabled(),true)
    }
    if(screen==='profile' && !baseline) {
      await label('한 줄 소개').fill('공방 소프트웨어 개발')
      await label('개발 분야').fill('웹 개발')
      await label('자기소개').fill('공방과 식당 웹사이트를 만들어요.')
      await page.route('**/api/v1/members/me/profile', route=>route.fulfill({status:503,json:{error:{code:'TEMPORARY_ERROR'}}}))
      await btn('프로필 저장').click()
      await page.getByRole('alert').filter({hasText:'처리 결과를 확인하지 못했어요'}).waitFor()
      assert.equal(await label('한 줄 소개').inputValue(),'공방 소프트웨어 개발')
    }
    if(unexpected.length) errors.push([width,screen,unexpected])
  } catch(e) {
    errors.push([width,screen,e.message.slice(0,330)])
    console.error(screen, width, e.message.slice(0,200))
    await page.screenshot({path:resolve(output,screen+'-error-'+width+'.png'),fullPage:true}).catch(()=>{})
  } finally { await page.close() }
}
try {
  await mkdir(output,{recursive:true})
  // Prime the Vite transform cache before concurrent page checks. No UI assertion is skipped.
  const warm = await browser.newPage()
  try {
    await mockTeam(warm, {guest:true})
    await warm.goto(base + '/login')
    await warm.getByRole('heading', { level: 1 }).waitFor()
  } finally { await warm.close() }
  for(const width of widths) {
    const selected=Object.entries(entries).filter(([name])=>!process.env.UI_ONLY || process.env.UI_ONLY.split(',').includes(name))
    for(let i=0;i<selected.length;i+=3) await Promise.all(selected.slice(i,i+3).map(([name,path])=>run(width,name,path)))
    console.log({width,screens:reports.length,issues:errors.length})
  }
  await writeFile(resolve(output,'results.json'),JSON.stringify({reports, errors},null,2))
  assert.deepEqual(errors,[])
} finally { await browser.close(); await server.close() }
