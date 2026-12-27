from pathlib import Path
import runpy
P=Path(__file__).resolve().parents[1];T=P.parent/'tmp/java-posting-guide';T.mkdir(parents=True,exist_ok=True)
# Share the established printable layout, without changing older guide output.
s=(P/'scripts/build_draft_guide.py').read_text();css=s.split("css='''",1)[1].split("'''",1)[0]
def table(rows):return '<table><tr><th>기능</th><th>동작</th></tr>'+''.join('<tr><td>'+a+'</td><td>'+b+'</td></tr>' for a,b in rows)+'</table>'
def page(title,body,n):return '<section><div class="eyebrow">딸깍 · Java 04A / 2026.12.07</div><h1>'+title+'</h1>'+body+'<footer>'+str(n)+' / 2</footer></section>'
a='<p>작성 중인 의뢰의 기능·조건을 확인한 뒤 공고로 게시합니다. 개발자는 공개 공고를 검색하고 내용을 볼 수 있습니다.</p><div class="notice"><b>화면에서 연결할 순서</b><p>초안 확인 → 공개할 내용 확인 → 모집 마감 선택<br>→ 공고 등록 → 공개 상세 / 검색 / 내 공고 목록</p></div>'
a+=table([('등록','POST /api/v1/postings<br>초안 ID·현재 버전·모집 마감·공개 확인을 보냅니다.<br>201과 공고 상세 주소를 반환합니다.'),('검색','GET /api/v1/postings?q=예약<br>제목·설명·제외하지 않은 기능/조건에서 검색합니다.<br>모집 중인 공개 공고만 최신순으로 봅니다.'),('상세','GET /api/v1/postings/{postingId}<br>고정된 공고 버전·기능/조건·예산·희망일을 봅니다.<br>마감 후에는 상세에 만료 상태를 표시합니다.'),('내 공고','GET /api/v1/members/me/postings<br>로그인한 본인의 공고와 현재 상태를 봅니다.')])
a+='<h2>초안에서 그대로 이어지는 내용</h2><p>상담에서 선택해 반영한 항목의 키·종류·사용 대상·제목·내용과 확정·미정·제외 상태를 유지합니다. 예산 협의와 희망 완료일도 그대로 저장합니다.</p><p>공고 항목 ID는 별도 발급합니다. 원 초안의 버전·해시·항목 대응을 불변 스냅샷에 남겨 이후 제안·계약의 기준으로 사용할 수 있게 했습니다.</p><p class="small">공개할 내용과 닉네임은 본인이 확인합니다. 비공개 초안 ID, 상담 질문·답변과 AI 원문은 공개 응답에 넣지 않습니다. 이번 제작 범위는 신규 웹사이트입니다.</p>'
b='<div class="notice"><b>게시 후에는 같은 초안을 다시 수정·게시하지 않습니다.</b><p>중복 요청은 같은 키로 재전송합니다. 공고·버전·항목을 함께 저장하고, 실패하면 모두 되돌립니다.</p></div>'
b+=table([('이전 상담 차단','공고 등록과 같은 저장 트랜잭션에서 이전 상담을 STALE로 처리합니다.'),('공개 범위','제한 공고·모집 종료·만료 공고는 검색에서 제외합니다.<br>공개 가능한 만료 공고는 상세에서 상태를 확인합니다.'),('매칭 3경로','직접 지원 / AI 추천 후 지원 요청 / 직접 초대.<br>게시만으로 추천·지원서·계약을 만들지 않습니다.'),('수빈 AI 연결','저장된 공고 버전·해시·항목 ID와 근거로 v3 Scope를 준비합니다. 실제 추천 작업·후보 연결은 다음04B입니다.')])
b+='<h2>검증 결과</h2><p><b>Java 64개 통과</b> — 공고10개, 상담 선택→게시 흐름1개와 기존53개. 구형 고정 데이터 검사1개는 제외했습니다.</p><p>공개 조회·검색·페이지 이동, 비공개 답변 제외, 초안 버전/권한, 동시 게시, 저장 실패 시 전체 롤백을 검사했습니다.</p><p><b>저장한 공고 범위를 Python 공유 모델로 검증</b>했습니다. 확정·미정·제외, 예산·희망일 근거와 Unicode 위치를 확인했습니다.</p><h2>다음 · 추천과 실제 지원</h2><p>공고 수정·재개·취소, 실제 추천·지원 요청·개발자 제안 제출은 별도 단계로 이어갑니다. 기존 AI v3와 매칭3경로 설계는 유지했습니다.</p><p class="small">이번 연동 예시는 후보0명의 합성 형식 검증이며 실제 추천 결과나 학습/평가 정답이 아닙니다. DB62테이블 구조 변경 없음.<br>사용법: docs/implementation/04_posting/API_사용법.txt<br>실행: project에서 python3 scripts/dev.py java-v3</p>'
(T/'report.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>공고 등록 조회 구현 결과</title><style>'+css+'</style><body>'+page('초안에서 공고 등록·검색까지',a,1)+page('중복 게시 방지와 다음 연결',b,2)+'</body></html>');print(T/'report.html')
