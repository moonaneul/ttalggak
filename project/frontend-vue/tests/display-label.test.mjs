import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'
const source = await readFile(new URL('../src/team/display-label.ts', import.meta.url), 'utf8')
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } }).outputText
const { displayText, displayName } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'))
assert.equal(displayText('[시연 7b3552] 공방 수업 예약'), '공방 수업 예약')
assert.equal(displayText('[실행 검증] 공방 홈페이지'), '공방 홈페이지')
assert.equal(displayText('[합성 시연 · 3년차] 예약 화면을 만듭니다.'), '3년차 · 예약 화면을 만듭니다.')
assert.equal(displayText('합성 시연용 PC와 모바일'), 'PC와 모바일')
assert.equal(displayText('합성 시연 자체 확인'), '자체 확인')
assert.equal(displayName('새봄 개발자 7b3552'), '새봄 개발자')
assert.equal(displayName('한끼상점 운영자 7b3552'), '한끼상점 운영자')
assert.equal(displayName('열람 검증 계정 7b3552'), '열람 계정')
assert.equal(displayName('홍길동 abc123'), '홍길동 abc123')
assert.equal(displayText('고객은 테스트 환경에서 예약을 확인합니다.'), '고객은 테스트 환경에서 예약을 확인합니다.')
assert.equal(displayText('합성 납품본과 기능 확인 기록입니다.'), '납품본과 기능 확인 기록입니다.')
assert.equal(displayText('demo-7b3552-first'), '납품 확인 자료')
assert.equal(displayText(123), 123)
const original = Object.freeze({ title: '[시연 7b3552] 원본', snapshotHash: 'original-hash' })
assert.equal(displayText(original), original)
assert.equal(original.title, '[시연 7b3552] 원본')
console.log('PASS fixture labels, names, career, normal content and source-data preservation')
