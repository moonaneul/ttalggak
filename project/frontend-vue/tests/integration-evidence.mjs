import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'

async function load(file) {
  const source = await readFile(new URL('../src/team/' + file + '.ts',import.meta.url),'utf8')
  const result = ts.transpileModule(source,{ compilerOptions:{ module:ts.ModuleKind.ESNext, target:ts.ScriptTarget.ES2022 } })
  return import('data:text/javascript;base64,' + Buffer.from(result.outputText).toString('base64'))
}
const { visibleCandidates } = await load('recommendations/evidence')
const ai = {memberId:'1',recommendationSource:'AI'}
const fallback = {memberId:'2',recommendationSource:'PROFILE',matchedKeywords:['예약']}
const unsupported = {memberId:'3',recommendationSource:'PROFILE',matchedKeywords:[]}
const run = (status, developers) => visibleCandidates({job:{status},developers})
assert.deepEqual(run('SUCCEEDED',[ai,ai,fallback,unsupported]),[ai])
assert.deepEqual(run('SUCCEEDED',[fallback]),[])
assert.deepEqual(run('FAILED',[ai,unsupported,fallback]),[fallback])
assert.deepEqual(run('STALE',[ai,fallback]),[])
assert.equal(run('SUCCEEDED',[1,2,3,4].map(memberId=>({...ai,memberId}))).length,3)
const { requestParts, linkedParts } = await load('change-parts')
const text = '예약 버튼 오류를 수정하고 카카오 알림을 추가해 주세요.'
const contract = {items:[{requirementId:'1',title:'예약 버튼'},{requirementId:'2',title:'카카오 알림'}]}
assert.equal(requestParts(text).join(' '),text)
const parts = linkedParts(text,{contract},['1'])
assert.deepEqual(parts.map(p=>p.items.length),[1,0])
assert.deepEqual(linkedParts('예약 버튼 오류',{contract},['1']),[])
console.log('PASS evidence, fallback, mixed request grouping')
