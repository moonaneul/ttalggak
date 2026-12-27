import {test} from 'node:test'
import assert from 'node:assert/strict'
import {gapFindings} from '../src/team/contract-gaps.ts'

const cases=[
  ['공방','관리자가 오늘 예약자의 이름과 시간을 확인한다','GAP_PRIVACY'],
  ['병원','보호자 연락처를 입력받는다','GAP_PRIVACY'],
  ['게임','이름 없이 게임 제목과 가격만 표시한다',''],
  ['쇼핑몰','카드 결제 모듈 연동','GAP_COST'],
  ['재고','제품명과 재고 수량 표시',''],
  ['학원','학부모에게 문자 발송','GAP_COST'],
  ['중고 거래','구매자 전화번호를 저장한다','GAP_PRIVACY'],
  ['기업 소개','인사말과 사진을 보여주는 정적 페이지',''],
  ['이전','기존 엑셀 자료를 이관한다','GAP_MIGRATION'],
  ['챗봇','외부 API를 호출해 답변한다','GAP_COST'],
  ['운영','운영 서버에 배포한다','GAP_OPERATIONS'],
]
const terms={paymentClause:'검수 후 지급',sourceCodeClause:'파일 전달',additionalCosts:'별도 협의',defectSupportClause:'오류 수정',cancellationClause:'정산'}
const item=(title,text,scopeType='INCLUDED')=>({title,text,scopeType,changed:false,source:{title,text}})
for(const [title,text,topic] of cases){
  test(title+' 작업의 조건 추천과 제외·미정·부정·재반영 방지',()=>{
    const active=item(title,text)
    const results=gapFindings([active],terms,'')
    assert.deepEqual(results.map(r=>r.topic),topic?[topic]:[])
    for(const state of ['EXCLUDED','DEFERRED'])assert.equal(gapFindings([item(title,text,state)],terms,text).length,0)
    assert.equal(gapFindings([item(title,text+' 제외')],terms,'').length,0)
    if(!topic)return
    const {edit}=results[0]
    assert.equal(edit.selected,false)
    assert.equal(gapFindings([active],{...terms,cancellationClause:edit.addition},'').length,0)
  })
}
test('이전 공고의 제외된 기능을 되살리지 않음',()=>{
  assert.equal(gapFindings([{...item('신청서 작성','제품 수량만 입력'),changed:true}],terms,'신청서 작성 시 이름을 입력한다').length,0)
})
test('원문에만 있는 세부 정보는 동일한 작업의 설명에 한정',()=>{
  assert.equal(gapFindings([item('신청서 작성','폼 제공')],terms,'신청서 작성 시 이름을 입력한다').length,1)
  assert.equal(gapFindings([item('신청서 작성','폼 제공')],terms,'별도 게시판에서 이름을 입력한다').length,0)
})

test('사물 이름과 이용자 이름을 구분하고 상충하는 원문은 무시',()=>{
  assert.equal(gapFindings([item('게임 목록','게임 이름을 표시한다')],terms,'').length,0)
  assert.equal(gapFindings([item('게임 목록','게임 이름과 고객 이름을 표시한다')],terms,'').length,1)
  assert.equal(gapFindings([item('신청서 작성','폼 제공'),item('연락처 수집','연락처를 입력한다','EXCLUDED')],terms,'신청서 작성 시 연락처를 입력한다').length,0)
})
