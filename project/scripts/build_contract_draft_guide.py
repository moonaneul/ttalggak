from pathlib import Path
import json
P=Path(__file__).resolve().parents[1];T=P.parent/'tmp/java-contract-draft-guide';T.mkdir(parents=True,exist_ok=True)
r=json.loads((P/'docs/implementation/계약초안_협의반영_검증결과.json').read_text());assert r['status']=='PASS';passed=sum(int(s['tests'])-int(s['skipped']) for s in r['suites'])
s=(P/'scripts/build_draft_guide.py').read_text();css=s.split("css='''",1)[1].split("'''",1)[0]
def table(rows):return '<table><tr><th>단계</th><th>동작</th></tr>'+''.join('<tr><td>'+a+'</td><td>'+b+'</td></tr>' for a,b in rows)+'</table>'
def page(title,body,n):return '<section><div class="eyebrow">딸깍 · Java05B / 2026.12.07</div><h1>'+title+'</h1>'+body+'<footer>'+str(n)+' / 2</footer></section>'
a='<p>사장님이 협의 답변을 선택하면, 개발자가 수락한 프로젝트의 계약 초안에 최종 조건과 금액·기간이 저장됩니다.</p><div class="notice"><b>선정 수락 → 최초 계약 초안 → 답변 선택 → 초안 확인</b><p>사장님은 반영할 문장과 포함·제외·미정 범위를 직접 정합니다.<br>원래 지원서와 개발자 답변 이력은 그대로 보존합니다.</p></div>'
a+=table([('개발자 선정','POST /postings/{id}/selection-offers<br>사장님이 현재 지원서·응답 기한을 지정합니다.<br>개발자 POST /selection-offers/{id}/accept → workspaceId'),('계약 초안 생성','POST /workspaces/{id}/revisions → revisionId<br>원견적·기간·공고 항목과 지원서 답변 상태를 연결합니다.<br>미답변·미정 항목은 DEFERRED입니다.'),('협의 답변 선택','POST /workspaces/{id}/clarification-applications<br>선택한 답변 전체와 최종 문장·범위를 보냅니다.<br>각 공고 항목에는 최신 답변 하나만 반영합니다.'),('결과 확인','GET /workspaces/{id}/revisions/{revisionId}<br>총액·기간·현재 기준 여부·반영한 답변 출처를 확인합니다.'),('선택 해제','selections: [] → 원래 견적·기간·조건으로 복구.<br>일부만 해제하려면 유지할 답변만 다시 선택합니다.')])
a+='<p class="small">각 경로 앞에 /api/v1을 붙입니다. 사장님만 초안 생성·반영, 해당 개발자만 선정 수락·거절, 두 당사자만 조회할 수 있습니다. 선정 수락과 초안 반영은 계약 확정 동의와 별도입니다.</p>'
b='<div class="notice"><b>이전 총액에 다시 더하지 않습니다.</b><p>계약 초안 총액 = 원지원서 금액 + 현재 선택한 답변의 추가 금액 합<br>기간도 원기간 + 현재 선택한 추가 일수 합으로 다시 계산합니다.</p></div>'
b+=table([('첫 선택','300만원 +1만원 →301만원 /21일 +2일 →23일'),('같은 답변 재반영','301만원·23일 유지. 재전송도 한 번만 저장합니다.'),('최신 답변으로 교체','추가5천원·1일 →300만5천원·22일'),('전체 선택 해제','300만원·21일 복구. 이전 선택을 누적하지 않습니다.')])
b+='<h2>이전 버전을 섞지 않는 검사</h2><p>공고·지원서 버전, 지원서 검토 버전, 질문 버전·최신 답변 ID, 초안 rowVersion과 작업 공간 stateEpoch를 검사합니다. 새 답변이 오면 기존 초안을 자동 수정하지 않고 <b>basisCurrent=false</b>로 표시합니다.</p><p>취소·과거 답변, 다른 지원자의 답변, 같은 항목 중복 선택, 종료된 협의, 동결·확정 초안은 차단합니다. 공고나 지원서가 개정되면 예전 선정 기준에 섞지 않습니다.</p>'
b+='<h2>검증과 공유 규격</h2><p><b>Java '+str(passed)+'개 통과.</b> 실제 MySQL을 격리해 중복·동시 반영, 최신 답변 교체, 선택 해제, 권한과 버전 충돌을 확인했습니다. 맥 서버에서도 위 금액·기간 흐름을 DB에 저장해 검증했습니다.</p><p class="small">기존62테이블 사용·새 DDL 없음. 선택한 답변 ID·최종 문장·변경 전후 감사 이력 보존.<br>java-ai-handoff-v3.0.0 유지. 실제 모델은 신수빈 연결 필요. 검증 자료는 합성으로 구분합니다.<br>상세: docs/implementation/05_contract_draft/API_사용법.txt<br>다음06: 계약 조건 보완·전체안 제출·동일 계약본에 양측 동의.</p>'
(T/'report.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>계약 초안 구현 결과</title><style>'+css+'</style><body>'+page('선택한 협의 조건을 계약 초안으로',a,1)+page('금액 중복 없이 최신 조건 반영',b,2)+'</body></html>');print(T/'report.html')
