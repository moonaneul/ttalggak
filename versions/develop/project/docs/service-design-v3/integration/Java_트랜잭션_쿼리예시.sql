-- 실행용 완성 서비스가 아닌 MyBatis 구현 참고 패턴입니다.
-- :parameter는 MyBatis #{parameter}로 바인딩하고 문자열로 이어 붙이지 않습니다.
-- 모든 작업은 로그인 사용자와 workspace 당사자 권한을 먼저 검사합니다.

-- A. 계약/현재 납품의 상태를 직렬화할 공통 잠금. AI HTTP 호출 중에는 유지하지 않습니다.
SELECT id, phase, current_revision_id, current_delivery_id, state_epoch
FROM workspaces WHERE id = :workspace_id FOR UPDATE;

-- B. 지급 기록과 수령 확인은 같은 부모 정산 행을 먼저 잠급니다.
SELECT id, workspace_id, revision_id, agreed_total, basis_hash, status, row_version
FROM settlements WHERE id = :settlement_id FOR UPDATE;
SELECT COALESCE(SUM(CASE WHEN status='CONFIRMED' THEN amount ELSE 0 END),0) AS received_total,
       SUM(CASE WHEN status='PENDING' THEN 1 ELSE 0 END) AS pending_count
FROM payment_records WHERE settlement_id = :settlement_id;
-- Java guard: amount > 0 AND amount <= agreed_total-received_total;
-- 새 지급 기록: pending_count=0, 계약 hash와 expectedVersion 일치, recorded_by=로그인 의뢰인.
-- 수령 확인: 해당 payment PENDING, 개발자 본인, expectedVersion 일치.
-- 같은 TX에서 payment_receipt_events INSERT + payment_records 상태 UPDATE.
-- 거절/재확인 원기록은 남기고 새 지급 기록에 supersedes_record_id로 연결.

-- C. 검수 최신 관찰. UNCHECKED는 관찰 없음 또는 명시적 초기화 관찰을 포함합니다.
SELECT r.criterion_id, r.sequence_no, r.result, r.actual_result
FROM inspection_results r
JOIN (SELECT criterion_id, MAX(sequence_no) AS seq FROM inspection_results
      WHERE inspection_id=:inspection_id GROUP BY criterion_id) latest
 ON latest.criterion_id=r.criterion_id AND latest.seq=r.sequence_no
WHERE r.inspection_id=:inspection_id;
-- Java guard: 현재 workspace/revision/delivery/inspection 동일,
-- 필수 criterion 전부 최신 PASS, 열린 수정·도움 요청 없음.
-- 관찰의 expectedSequence 일치 검사 후 nextSequence를 INSERT. 기존 관찰 덮어쓰기 금지.

-- D. AI 응답 저장 전 현재 문맥 재조회 (새 트랜잭션).
SELECT w.current_revision_id, w.current_delivery_id, w.state_epoch,
       a.snapshot_hash, d.evidence_epoch
FROM workspaces w
LEFT JOIN agreement_revisions a ON a.id=w.current_revision_id AND a.workspace_id=w.id
LEFT JOIN deliveries d ON d.id=w.current_delivery_id AND d.workspace_id=w.id
WHERE w.id=:workspace_id;
-- Java guard: 요청 snapshot과 동일 + 자료 권한/추천 동의/계정 상태 유효.
-- 불일치 시 ai_runs.status=STALE; 사용자에게 재생성 안내, 업무 상태 변경 없음.
