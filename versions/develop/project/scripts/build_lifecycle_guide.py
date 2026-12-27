from pathlib import Path
import json
P=Path(__file__).resolve().parents[1];O=P/'docs/implementation/11_recruitment';T=P.parent/'tmp/java-lifecycle-guide';T.mkdir(parents=True,exist_ok=True)
r=json.loads((P/'docs/implementation/공고_지원변경_검증결과.json').read_text());assert r['status']=='PASS';passed=sum(int(s['tests'])-int(s['skipped']) for s in r['suites'])
css=(P/'scripts/build_draft_guide.py').read_text().split("css='''",1)[1].split("'''",1)[0]+'section{height:260mm;break-inside:avoid;display:flow-root}'
def table(rows):return '<table><tr><th>누가</th><th>동작과 결과</th></tr>'+''.join('<tr><td>'+a+'</td><td>'+b+'</td></tr>' for a,b in rows)+'</table>'
def page(title,body,n):return '<section><div class="eyebrow">딸깍 · Java11 /2026.12.08</div><h1>'+title+'</h1>'+body+'<footer>'+str(n)+' /2</footer></section>'
a='<p>모집 조건이나 지원 내용이 바뀌면 새 버전으로 저장합니다. 이전 AI 결과·초대를 그대로 쓰지 않고, 개발자가 최신 공고를 확인해 다시 제출한 지원서로 선정합니다.</p><div class="notice"><b>공고 변경 → 지원 재확인 → 새 지원서 제출</b><p>옛 조건·견적·답변은 이력으로 남습니다.<br>선정 응답·계약 협의가 시작된 건은 해당 절차를 먼저 정리합니다.</p></div>'
a+=table([('사장님 · 공고 수정','제목·설명·기능/조건·예산·희망일을 새 조건본으로 저장.<br>기존 지원은 RECONFIRM. 만료·중지·취소 상태는 유지합니다.'),('사장님 · 모집 취소','공고 CANCELED, 활성 지원 CLOSED.<br>대기 초대와 이전 추천/분석은 무효화하고 원문은 보존합니다.'),('사장님 · 재모집','새 미래 마감일을 확인하고 새 공고 버전으로 OPEN.<br>취소로 닫힌 지원은 RECONFIRM, 철회한 지원은 유지합니다.'),('개발자 · 수정/재확인','최신 공고·지원 버전과 전체 견적·기간·답변을 제출.<br>새 지원서 버전 SUBMITTED. 누락 조건은 미답변으로 남습니다.'),('개발자 · 철회','본인 지원 버전·사유를 기록해 WITHDRAWN.<br>선정 응답 중에는 선정 거절 절차를 이용합니다.')])
a+='<p class="small">이력: GET /postings/{id}/revisions(공고주), GET /applications/{id}/revisions(당사자). 각 경로 앞에 /api/v1을 붙입니다.</p>'
b='<div class="notice"><b>이전 AI 결과가 다시 살아나지 않게 합니다.</b><p>공고 변경은 이전 추천·분석을 STALE 처리합니다.<br>지원 변경은 해당 분석과 공고 추천을 무효화합니다.<br>늦게 도착한 응답도 현재 상태·버전을 다시 검사합니다.</p></div>'
b+=table([('3경로 유지','직접 지원 / AI 추천 후 요청 / 직접 요청의 원출처·초대 ID를 보존합니다. 공고 수정으로 출처를 바꾸지 않습니다.'),('선정 보호','현재 조건을 재확인하지 않은 지원자는 선정 불가.<br>선정 대기·계약/작업 공간이 있으면 공고 변경을 차단합니다.'),('중복·충돌 보호','세션·역할·CSRF·Idempotency-Key·버전 검사.<br>동시 수정은 하나만 반영하고 과거 스냅샷은 고정합니다.'),('검증','Java '+str(passed)+'개 통과 · 신규24개.<br>실제 격리 MySQL·HTTP, 늦은 AI 응답·3경로 출처·원문 보존·재모집·재확인을 확인했습니다.')])
b+='<h2>신수빈 AI·화면 연결</h2><p>공유 java-ai-handoff-v3.0.0 유지. 변경 전후 RECOMMEND/COMPARE 요청·응답5쌍을 공유 Python 모델로 확인했습니다. 성공 응답은 합성 검증 서버입니다.</p><p class="small">맥 서버에서도 공고1→2→3, 지원 수정·재확인·철회와 원문 해시를 확인했습니다. 기존41테이블 DB 보존·62테이블 유지·추가 DDL 없음.<br>사용법: docs/implementation/11_recruitment/API_사용법.txt<br>서버: python3 scripts/dev.py java-v3<br>실제 모델 연결·프런트의 수정/재확인 화면 연결은 페어와 함께 확인합니다.</p>'
(T/'report.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>공고 지원 변경 구현 결과</title><style>'+css+'</style><body>'+page('바뀐 공고를 다시 확인하고 지원',a,1)+page('옛 결과·원문·선정 단계를 보호',b,2)+'</body></html>');print(T/'report.html')
