from pathlib import Path
import runpy
P=Path(__file__).resolve().parents[1];T=P.parent/'tmp/java-consultation-guide';T.mkdir(parents=True,exist_ok=True)
# Share the established printable layout, without changing older guide output.
s=(P/'scripts/build_draft_guide.py').read_text();css=s.split("css='''",1)[1].split("'''",1)[0]
def table(rows):return '<table><tr><th>기능</th><th>동작</th></tr>'+''.join('<tr><td>'+a+'</td><td>'+b+'</td></tr>' for a,b in rows)+'</table>'
def page(title,body,n):return '<section><div class="eyebrow">딸깍 · Java 03C / 2026.12.07</div><h1>'+title+'</h1>'+body+'<footer>'+str(n)+' / 2</footer></section>'
a='<p>AI가 제안한 기능을 사장님이 확인하고, 선택한 항목만 작성 중인 의뢰에 넣습니다. 질문에 답한 내용도 다음 상담으로 이어집니다.</p><div class="notice"><b>질문에 답한 뒤에는 새로 상담합니다.</b><p>상담 결과 → 질문 답변 일괄 저장 → 새 버전으로 재상담<br>→ 필요한 제안 선택·사용 대상 지정 → 초안에 반영</p></div>'
a+=table([('질문 답변 저장','POST /api/v1/drafts/{draftId}/consultation-answers<br>실제 질문 ID와 답변을 한 번에 보냅니다. 최대50개, 답변별2000자.'),('저장되는 내용','원 상담·질문 ID·질문 본문·사장님 답변.<br>최신 초안에 현재 답변 목록이 보입니다.'),('재상담 입력','저장 답변을 payload.answers에 넣습니다.<br>질문·답변의 근거와 해시도 함께 전달합니다.'),('선택 항목 반영','POST /api/v1/drafts/{draftId}/consultation-results/apply<br>선택한 항목 ID와 사용 대상만 보냅니다.<br>제목·내용·상태는 서버에 저장된 AI 결과를 사용합니다.')])
a+='<h2>반영할 때 유지되는 것</h2><p>선택하지 않은 기존 항목, 의뢰 설명, 예산, 완료일과 현재 답변을 유지합니다. 선택한 기존 항목은 같은 ID·키로 수정하고, 새 항목은 서버가 ID를 발급합니다.</p><p>미정·제외 상태를 자동으로 확정하지 않습니다. 선택하지 않은 제외 제안을 이유로 기존 항목을 지우지 않습니다.</p><p class="small">직접 초안을 편집하면 기존 맥락의 현재 답변을 비웁니다. 답변·선택 반영 감사 이력은 원 상담과 연결해 보존합니다. 같은 질문 ID 답변은 최신값으로 대체합니다.</p>'
b='<div class="notice"><b>바뀐 초안에는 이전 결과를 반영할 수 없습니다.</b><p>답변 저장과 선택 반영은 각각 버전을1 올리고 원 결과를 STALE로 바꿉니다. 재전송은 같은 요청 키를 사용합니다.</p></div>'
b+=table([('검사 기준','본인 계정·초안·성공 상담·동의·현재 버전·전체 내용 해시를 같은 저장 트랜잭션에서 확인합니다.'),('다른 초안 / 임의 ID','다른 초안의 결과, 임의 질문·항목, 중복 선택과 클라이언트가 보낸 임의 내용을 거절합니다.'),('재전송 / 동시 반영','같은 요청 키는 기존 저장 결과를 반환합니다.<br>동시에 두 번 반영해도 한 번만 저장됩니다.'),('저장 실패','전체 항목 수 초과 등 오류면 초안·반영 이력·요청 키 저장을 모두 되돌립니다.')])
b+='<h2>검증 결과</h2><p><b>Java 53개 통과</b> — 새 답변·선택 반영10개 + 기존43개. 구형 고정 데이터 검사1개는 제외했습니다.</p><p>격리 MySQL에서 실제 HTTP 요청으로 답변·재상담·선택 반영·오래된 결과 차단·동시 반영을 검사했습니다.</p><p><b>저장 요청·응답2쌍을 Python 공유 모델로 검증</b>했습니다. 답변 본문, 질문 근거, 해시와 Unicode 문자 위치를 확인했습니다.</p><h2>수빈과 이어지는 규격</h2><p>기존 java-ai-handoff-v3.0.0 규격은 유지했습니다. 기존 빈 답변 배열에 실제 저장한 답변이 들어갑니다. 실제 모델 연결은 수빈 담당입니다.</p><p class="small">성공 응답은 테스트용 합성 서버로 검증했으며 실제 수집 자료·학습/평가 정답이 아닙니다. DB62테이블 구조 변경 없음.<br>상세: docs/implementation/03_consultation/API_답변과_선택반영.txt<br>실행: project에서 python3 scripts/dev.py java-v3<br>다음04: 공고 게시·매칭·지원 흐름.</p>'
(T/'report.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>AI 상담 구현 결과</title><style>'+css+'</style><body>'+page('상담 답변과 선택 항목 반영',a,1)+page('이전 결과 차단과 검증',b,2)+'</body></html>');print(T/'report.html')
