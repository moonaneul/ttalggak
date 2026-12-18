-- Existing demonstration feedback reports only; run once during an upgrade before allowing concurrent writes.
-- Rerunning preserves already linked report records and never changes project_feedback.
INSERT INTO reports(created_at,reporter_id,target_kind,target_id,reason_code,description,minimal_evidence_json)
SELECT f.reported_at,f.reported_by,'REVIEW',f.id,f.report_reason,'',
       JSON_OBJECT('reviewAuthorId',CAST(f.author_id AS CHAR),'reviewText',f.body)
FROM project_feedback f
WHERE f.reported_at IS NOT NULL
  AND NOT EXISTS(SELECT 1 FROM reports r WHERE r.target_kind='REVIEW' AND r.target_id=f.id);
