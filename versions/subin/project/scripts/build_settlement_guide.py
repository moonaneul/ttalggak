from pathlib import Path
import json
P=Path(__file__).resolve().parents[1];T=P.parent/'tmp/java-settlement-guide';T.mkdir(parents=True,exist_ok=True)
r=json.loads((P/'docs/implementation/정산_프로젝트완료_검증결과.json').read_text());assert r['status']=='PASS';passed=sum(int(s['tests'])-int(s['skipped']) for s in r['suites'])
css=(P/'scripts/build_draft_guide.py').read_text().split("css='''",1)[1].split("'''",1)[0]+'section{height:260mm;break-inside:avoid;display:flow-root}'
def table(rows):return '<table><tr><th>단계</th><th>처리</th></tr>'+''.join('<tr><td>'+a+'</td><td>'+b+'</td></tr>' for a,b in rows)+'</table>'
def page(title,body,n):return '<section><div class="eyebrow">딸깍 · Java09 /2026.12.08</div><h1>'+title+'</h1>'+body+'<footer>'+str(n)+' /2</footer></section>'
a='<p>검수를 완료한 최신 납품본과 최종 확정 계약 금액으로 정산합니다. 사장님은 외부에서 지급한 내역을 기록하고, 개발자는 실제 수령 여부를 확인합니다.</p><div class="notice"><b>검수 완료 → 지급 기록 → 수령 확인 → 정산 → 프로젝트 완료</b><p>수정·재납품에 비용이 자동으로 붙지 않습니다.<br>계약 총액과 개발자가 확인한 수령 합계가 같아야 완료됩니다.</p></div>'
a+=table([('사장님 · 정산 시작','현재 계약·금액·납품 해시·검수 완료 버전을 고정합니다.<br>서버가 확정 계약에서 금액을 읽습니다.'),('사장님 · 지급 기록','실제 지급일·금액·방법 메모를 기록합니다.<br>계약 잔액 이내, 수령 확인 대기 기록은 한 번에1개입니다.'),('개발자 · 수령 확인','수령 확인 또는 재확인을 선택합니다. 재확인에는 이유를 남깁니다. 대기·재확인 금액은 수령 합계에 넣지 않습니다.'),('사장님 · 보완','재확인된 기존 기록을 연결해 새 기록을 만듭니다.<br>이전 사유·새 금액·확인자를 보존하고 중복 합산하지 않습니다.'),('사장님 · 완료','수령 확인 합계=계약 총액·대기/미해결0이면 정산 완료.<br>프로젝트 완료 버튼으로 전체 이력을 고정합니다.')])
a+='<p class="small">실제 송금은 외부에서 합니다. 딸깍은 지급 기록·당사자 수령 확인을 저장합니다. 단계마다 최신 정산 버전·epoch·계약/납품/검수 기준을 다시 검사합니다.</p>'
b='<div class="notice"><b>두 당사자가 같은 완료 요약을 봅니다.</b><p>최종 계약·정산 요약을 먼저 보여주고, 계약 변경·수정·재검수·지급/수령 이력을 그룹별로 제공합니다.</p></div>'
b+=table([('최종 계약·정산','최종 금액·계약 동의·수령 확인 합계·지급일·확인자·재확인 사유'),('계약 이력','최초·변경 계약 전체본, 버전과 양측 동의 해시'),('납품·검수 이력','납품 증빙·수정 내용, 문제 관찰·수정 요청·재납품·재검수 결과, 확인 어려움과 개발자 설명'),('완료 기록 보호','서버가 전체 이력을 한 스냅샷으로 저장하고 SHA256으로 확인합니다. 완료 후 조회 전용입니다.')])
b+='<h2>검증 결과</h2><p><b>Java '+str(passed)+'개 통과</b> · 이번 정산16개.<br>기존 회귀 검증과 정산 테스트 환경 보완 후 독립 재검증을 합친 결과입니다. 실제 기능 소스는 동일합니다.</p><p>맥 서버에서 변경 계약 버전3·325만7천원으로 수정·재검수 후 지급·수령 확인·완료를 확인했습니다. 사장님과 개발자가 같은 완료 이력을 조회했습니다.</p><h2>연동·실행</h2><p class="small">공유 java-ai-handoff-v3.0.0 유지. AI가 금액·수령을 판단하지 않습니다. 실제 모델 연결은 신수빈 담당입니다.<br>기존62테이블 사용·이번 추가 DDL 없음·원본41테이블 DB 보존.<br>사용법: docs/implementation/09_settlement/API_사용법.txt<br>서버: python3 scripts/dev.py java-v3<br>다음10: 전체 시연·예외 흐름·페어 실제 모델 통합.</p>'
(T/'report.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>정산 프로젝트 완료 구현 결과</title><style>'+css+'</style><body>'+page('받은 금액까지 확인하고 완료',a,1)+page('계약부터 재검수까지 한눈에',b,2)+'</body></html>');print(T/'report.html')
