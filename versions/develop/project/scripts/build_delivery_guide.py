from pathlib import Path
import json
P=Path(__file__).resolve().parents[1];T=P.parent/'tmp/java-delivery-guide';T.mkdir(parents=True,exist_ok=True)
r=json.loads((P/'docs/implementation/납품_수정_재검수_검증결과.json').read_text());assert r['status']=='PASS';passed=sum(int(s['tests'])-int(s['skipped']) for s in r['suites'])
css=(P/'scripts/build_draft_guide.py').read_text().split("css='''",1)[1].split("'''",1)[0]
css += 'section{height:260mm;break-inside:avoid;display:flow-root}'
def table(rows):return '<table><tr><th>누가</th><th>하는 일</th></tr>'+''.join('<tr><td>'+a+'</td><td>'+b+'</td></tr>' for a,b in rows)+'</table>'
def page(title,body,n):return '<section><div class="eyebrow">딸깍 · Java08 /2026.12.08</div><h1>'+title+'</h1>'+body+'<footer>'+str(n)+' /2</footer></section>'
a='<p>개발자가 납품하면 사장님이 최종 계약의 확인 방법과 예상 결과를 보고 검수합니다. 문제가 있으면 수정 요청을 남기고 새 납품본으로 다시 확인합니다.</p><div class="notice"><b>최종 계약 → 납품 → 검수 → 수정·재납품 → 재검수</b><p>수정 요청으로 계약 금액이 자동 증가하지 않습니다.<br>새 기능의 비용 변경은 별도 변경 합의로 처리합니다.</p></div>'
a+=table([('개발자 · 납품','검수용 링크·납품 버전·모든 계약 항목의 자체 확인 증빙을 제출합니다. 제출한 본문은 고정됩니다.'),('사장님 · 확인','항목 제목·확인 방법·예상 결과·증빙을 보고<br>미확인 / 정상 / 문제 / 확인 어려움 / 증빙 대기 / 재확인을 기록합니다.'),('AI · 안내','같은 최종 계약과 현재 납품·증빙을 보고 확인 순서를 안내합니다. 실행과 합격 판정은 하지 않습니다.'),('개발자 · 도움','사장님이 확인하기 어려운 항목에 방법·증빙을 답변합니다. 사장님이 다시 확인해 결과를 기록합니다.'),('양측 · 재검수','문제 항목에 수정 요청 → 개발자 수정 내용·증빙 연결 → 새 납품본 제출 → 사장님 재확인. 결과는 새로 기록합니다.')])
a+='<h2>검수 완료</h2><p>필수 항목은 모두 정상이고 문제·재확인 항목이 없어야 사장님이 완료할 수 있습니다. 상태는 REVIEW_ACCEPTED이며 정산·프로젝트 완료는 다음 단계입니다.</p>'
b='<div class="notice"><b>중간에 기준이 바뀌면 이전 안내·작업을 차단합니다.</b><p>최신 확정 계약·납품 해시·검수 버전·증빙 버전·동의를 다시 확인합니다. 이전 납품과 관찰·수정 이력은 보존합니다.</p></div>'
b+=table([('계약 조건 유지','재납품도 같은 최종 항목·예상 결과·금액을 사용합니다. 검수 전 재납품 교체에도 수정 연결·재검수 기간을 유지합니다.'),('기한·권한','계약의 검수/재검수 기간과 시작 조건을 적용합니다.<br>기한 경과 자동 승인 없음. 두 당사자만 조회·역할별 변경.'),('검증','Java '+str(passed)+'개 통과. 납품·검수 신규24개.<br>격리 MySQL의 HTTP 요청·저장·동시 변경·권한·불변 이력을 검사했습니다.'),('AI 연동','java-ai-handoff-v3.0.0 유지. 실제 저장한<br>REVIEW_GUIDE 요청/응답2쌍을 Python 공유 모델로 검증했습니다. 성공 응답은 합성 검증 서버입니다.')])
b+='<h2>실행·자료</h2><p class="small">사용법: docs/implementation/08_delivery/API_사용법.txt<br>서버: python3 scripts/dev.py java-v3<br>DB62테이블 유지.07_delivery_delta.sql 컬럼3개·관찰 연결·AI 검수 연결 추가. 원본41테이블 DB 보존.<br>합성 검증 자료는 실제 수집·학습·정답 자료와 분리합니다.<br>실제 모델 연결은 신수빈 담당입니다.<br>다음09: 외부 지급 기록 → 개발자 수령 확인 → 프로젝트 완료.</p>'
(T/'report.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>납품 검수 구현 결과</title><style>'+css+'</style><body>'+page('사장님이 따라 하는 납품 검수',a,1)+page('같은 계약으로 수정·재검수',b,2)+'</body></html>');print(T/'report.html')
