import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import ts from 'typescript'
const source = await readFile(new URL('../src/team/intake-status.ts', import.meta.url), 'utf8')
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const { recruitmentStatus, answerSource, receiptFor, storeReceipt, readReceipt, proposalDiff } =
  await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'))
const item = { title: '예약', text: '날짜 선택', kind: 'FEATURE', state: 'KNOWN', itemId: 'draft-1' }
const condition = { ...item, kind: 'CONDITION', itemId: 'draft-2' }
for (const [items, direct, canPublish] of [
  [[],false,false], [[condition],true,false], [[item],true,true],
  [[{...item,state:'EXCLUDED'}],true,false], [[{...item,text:'',state:'UNDECIDED'}],true,true],
  [[condition,{...item,title:' '}],false,false], [[{...item,text:' '}],false,false],
]) {
  const r = recruitmentStatus(items)
  assert.equal(r.direct,direct)
  assert.equal(r.canPublish,canPublish)
}
const ref = await answerSource('15','q-budget')
assert.equal(ref,'answer-'+createHash('sha256').update('15:q-budget').digest('hex'))
assert.notEqual(ref,await answerSource('16','q-budget'))
const draft = {draftId:'11',scopeHash:'scope1', items:[item,condition]}
const saved = {draft,appliedItems:[{sourceItemId:'b',draftItemId:'draft-2'}]}
const suggestions = [{item_id:'a',source_ids:['answer-unused']},{item_id:'b',source_ids:['draft-11-brief',ref]}]
const rows = [{index:1,refs:[ref]}]
assert.deepEqual(receiptFor(saved,suggestions),rows)
assert.deepEqual(receiptFor(saved,[]),[])
assert.deepEqual(storeReceipt(saved,suggestions),rows)
const data = new Map()
globalThis.sessionStorage = { setItem:(k,v)=>data.set(k,v), getItem:k=>data.get(k) }
storeReceipt(saved,suggestions)
assert.deepEqual(readReceipt(draft),rows)
assert.deepEqual(readReceipt({...draft,scopeHash:'scope2'}),[])
assert.deepEqual(readReceipt({...draft,draftId:'12'}),[])
assert.equal([...data.values()].join('').includes('예약'),false)
const server = {...draft,rowVersion:4,items:[condition,item],appliedSources:[{draftItemId:'draft-2',draftVersion:3,answerRefs:[ref]}]}
assert.deepEqual(readReceipt(server), [{index:0,refs:[ref]}])
assert.deepEqual(readReceipt({...server,appliedSources:[]}), [])
assert.deepEqual(readReceipt({...server,rowVersion:2}), [])
assert.deepEqual(readReceipt({...server,items:[item]}), [])
delete globalThis.sessionStorage
assert.deepEqual(readReceipt(server), [{index:0,refs:[ref]}])
const old = {...item,audience:'COMMON'}
const proposed = {...item,item_id:item.itemId,text:'날짜 및 시간 선택'}
assert.deepEqual(proposalDiff({items:[old]}, proposed,'OWNER'), [['내용','날짜 선택','날짜 및 시간 선택'],['이용 대상','공통','운영자']])
assert.equal(proposalDiff({items:[]}, proposed,'OWNER'),null)
console.log('PASS recruitment rules, exact answer source, selected server mapping, stale and cross-draft receipt checks')
