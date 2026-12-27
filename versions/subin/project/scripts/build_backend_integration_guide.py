from pathlib import Path
import json
P=Path(__file__).resolve().parents[1];O=P/'docs/implementation/10_integration';T=P.parent/'tmp/java-backend-integration-guide';T.mkdir(parents=True,exist_ok=True)
load=lambda p:json.loads(p.read_text());reg=load(O/'전체회귀_검증.json');flow=load(O/'전체흐름_검증.json');ai=load(O/'AI_전체연동검증.json');runtime=load(O/'실행확인.json')
assert all(x['status']=='PASS' for x in [reg,flow,ai,runtime]);passed=sum(int(s['tests'])-int(s['skipped']) for s in reg['suites'])
css=(P/'scripts/build_draft_guide.py').read_text().split("css='''",1)[1].split("'''",1)[0]+'section{height:260mm;break-inside:avoid;display:flow-root}'
def table(headers,rows):return '<table><tr>'+''.join('<th>'+h+'</th>' for h in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+c+'</td>' for c in row)+'</tr>' for row in rows)+'</table>'
def page(title,body,n):return '<section><div class="eyebrow">딸깍 · Java10 /2026.12.08</div><h1>'+title+'</h1>'+body+'<footer>'+str(n)+' /2</footer></section>'
a='<p>사장님과 개발자가 실제 Java API로 같은 프로젝트를 진행했습니다. 상담에서 선택한 기능부터 최종 계약·검수·지급·완료 기록까지 연결해 확인했습니다.</p><div class="notice"><b>정상 요청 '+str(flow['http_event_count'])+'건 · 차단 확인 '+str(len(flow['negative_checks']))+'건</b><p>로그인 → 공고·지원 → 협의·계약 → 변경 → 납품·재검수 → 정산·완료<br>검증 자료는 합성이며 실제 고객·모델 평가 자료와 분리했습니다.</p></div>'
a+=table(['구간','확인한 연결'],[('의뢰·매칭','AI 질문 답변 → 재상담 → 선택 기능 반영 → 공고<br>AI 추천 →48시간 지원 요청 → 개발자의 실제 지원'),('제안·계약','AI 확인 필요 항목 → 질문·답변 → 조건 선택/교체<br>동일 전체 계약본의 양측 동의 → 확정 계약'),('변경·검수','추가 요청·AI 현재 계약 비교 → 변경 계약2·3<br>납품·AI 안내 → 수정 요청 → 재납품·새 검수'),('지급·완료','지급 기록 → 개발자 재확인 → 보완 기록·수령 확인<br>정산 → 같은 완료 요약을 양쪽 계정에서 조회')])
a+='<h2>금액과 기준이 끝까지 이어졌습니다.</h2><p>확정 계약300만7천원 → 변경320만7천원 → 최종325만7천원.<br>수정·재납품·재검수와 최종 정산은 <b>325만7천원</b>을 유지했습니다.<br>지급 재확인 기록은 합계에서 제외하고 확인된 보완 기록만 합산했습니다.</p>'
b='<div class="notice"><b>통합 점검에서 확인한 표시 문제2건을 수정했습니다.</b><p>과거 검수의 기한을 당시 납품·계약 기준으로 유지합니다.<br>정상 완료 후에도 최종 납품·검수를 현재 기준으로 조회합니다.</p></div>'
b+=table(['검증','결과'],[('전체 Java·MySQL','<b>'+str(passed)+'개 통과</b> · 구형 고정 검사1개 제외.<br>기존 기능과 신규 이력/완료 조회 회귀를 처음부터 실행했습니다.'),('권한·오래된 결과','비로그인·CSRF·타인 접근·오래된 AI 반영·미수령 완료·잘못된 역할·금액 초과·완료 후 변경 차단'),('AI 공유 규격','CONSULT / RECOMMEND / COMPARE / CHANGE / REVIEW_GUIDE<br>같은 프로젝트의 요청·응답7쌍, 출처 SHA·최종 계약·납품 기준을 Python 공유 모델로 검증했습니다.'),('맥 현재 서버','모델 미연결 실패 표시와 사람의 합의·검수·정산·완료 경로를 확인했습니다. 원본41테이블 행 수를 보존했습니다.')])
b+='<h2>수빈과 합칠 때</h2><p>공유 java-ai-handoff-v3.0.0 파일41개와 내부 호출 규격을 유지했습니다. 실제 모델 연결 후 상담·추천·분석 품질과 화면 연결을 함께 확인하면 됩니다.</p><p class="small">이번 추가 DDL 없음·62테이블 유지. 합성 AI 서버는 규격 성공 경로 확인용입니다.<br>사용법: docs/implementation/10_integration/검증_사용법.txt<br>개선사항·전송 바이트·완료 이력·실행 결과는 같은 폴더에 있습니다.<br>실제 송금은 외부 지급 기록·개발자 수령 확인 방식입니다.</p>'
(T/'report.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>전체 백엔드 통합 검증</title><style>'+css+'</style><body>'+page('로그인부터 프로젝트 완료까지',a,1)+page('이력·권한·AI 연결까지 확인',b,2)+'</body></html>');print(T/'report.html')
