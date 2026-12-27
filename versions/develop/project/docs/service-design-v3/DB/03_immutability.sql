-- Import AFTER schema_mysql8.sql. MySQL CLI DELIMITER statements.
-- Guards complement Java service authorization; they are not authorization.
DELIMITER $$

CREATE TRIGGER tr_revision_immutable BEFORE UPDATE ON agreement_revisions
FOR EACH ROW
BEGIN
  IF OLD.status IN ('FROZEN','CONFIRMED') AND (NOT (NEW.id <=> OLD.id) OR NOT (NEW.created_at <=> OLD.created_at) OR NOT (NEW.workspace_id <=> OLD.workspace_id) OR NOT (NEW.revision_no <=> OLD.revision_no) OR NOT (NEW.base_revision_id <=> OLD.base_revision_id) OR NOT (NEW.total_amount <=> OLD.total_amount) OR NOT (NEW.tax_type <=> OLD.tax_type) OR NOT (NEW.start_date <=> OLD.start_date) OR NOT (NEW.delivery_due_date <=> OLD.delivery_due_date) OR NOT (NEW.review_days <=> OLD.review_days) OR NOT (NEW.recheck_days <=> OLD.recheck_days) OR NOT (NEW.review_start_rule <=> OLD.review_start_rule) OR NOT (NEW.explicit_review_date <=> OLD.explicit_review_date) OR NOT (NEW.terms_json <=> OLD.terms_json) OR NOT (NEW.snapshot_hash <=> OLD.snapshot_hash) OR NOT (NEW.row_version <=> OLD.row_version)) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION'; END IF;
  IF OLD.status='CONFIRMED' AND (NOT (NEW.status <=> OLD.status) OR NOT (NEW.version_no <=> OLD.version_no) OR NOT (NEW.confirmed_at <=> OLD.confirmed_at)) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_CONFIRMED_VERSION'; END IF;
  IF OLD.status='FROZEN' AND NEW.status NOT IN ('FROZEN','CONFIRMED') THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FROZEN_CANNOT_REOPEN'; END IF;
END$$

CREATE TRIGGER tr_revision_no_delete BEFORE DELETE ON agreement_revisions
FOR EACH ROW
BEGIN
  IF OLD.status<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION'; END IF;
END$$

CREATE TRIGGER tr_revision_requirements_insert BEFORE INSERT ON revision_requirements
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=NEW.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_revision_requirements_update BEFORE UPDATE ON revision_requirements
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=OLD.revision_id)<>'DRAFT' OR (SELECT status FROM agreement_revisions WHERE id=NEW.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_revision_requirements_delete BEFORE DELETE ON revision_requirements
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=OLD.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_acceptance_criteria_insert BEFORE INSERT ON acceptance_criteria
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=NEW.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_acceptance_criteria_update BEFORE UPDATE ON acceptance_criteria
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=OLD.revision_id)<>'DRAFT' OR (SELECT status FROM agreement_revisions WHERE id=NEW.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_acceptance_criteria_delete BEFORE DELETE ON acceptance_criteria
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=OLD.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_payment_terms_insert BEFORE INSERT ON payment_terms
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=NEW.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_payment_terms_update BEFORE UPDATE ON payment_terms
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=OLD.revision_id)<>'DRAFT' OR (SELECT status FROM agreement_revisions WHERE id=NEW.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_payment_terms_delete BEFORE DELETE ON payment_terms
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=OLD.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_revision_documents_insert BEFORE INSERT ON revision_documents
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=NEW.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_revision_documents_update BEFORE UPDATE ON revision_documents
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=OLD.revision_id)<>'DRAFT' OR (SELECT status FROM agreement_revisions WHERE id=NEW.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_revision_documents_delete BEFORE DELETE ON revision_documents
FOR EACH ROW
BEGIN
  IF (SELECT status FROM agreement_revisions WHERE id=OLD.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_REVISION_CHILD'; END IF;
END$$

CREATE TRIGGER tr_proposal_decisions_update BEFORE UPDATE ON proposal_decisions
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_proposal_decisions_delete BEFORE DELETE ON proposal_decisions
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_inspection_results_update BEFORE UPDATE ON inspection_results
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_inspection_results_delete BEFORE DELETE ON inspection_results
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_audit_events_update BEFORE UPDATE ON audit_events
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_audit_events_delete BEFORE DELETE ON audit_events
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_admin_actions_update BEFORE UPDATE ON admin_actions
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_admin_actions_delete BEFORE DELETE ON admin_actions
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_consent_events_update BEFORE UPDATE ON consent_events
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_consent_events_delete BEFORE DELETE ON consent_events
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_posting_revisions_update BEFORE UPDATE ON posting_revisions
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_posting_revisions_delete BEFORE DELETE ON posting_revisions
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_application_revisions_update BEFORE UPDATE ON application_revisions
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_application_revisions_delete BEFORE DELETE ON application_revisions
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD';
END$$

CREATE TRIGGER tr_proposal_immutable BEFORE UPDATE ON proposals
FOR EACH ROW
BEGIN
  IF OLD.status<>'DRAFT' AND (NOT (NEW.id <=> OLD.id) OR NOT (NEW.created_at <=> OLD.created_at) OR NOT (NEW.workspace_id <=> OLD.workspace_id) OR NOT (NEW.kind <=> OLD.kind) OR NOT (NEW.proposer_id <=> OLD.proposer_id) OR NOT (NEW.responder_id <=> OLD.responder_id) OR NOT (NEW.candidate_revision_id <=> OLD.candidate_revision_id) OR NOT (NEW.base_revision_id <=> OLD.base_revision_id) OR NOT (NEW.work_request_id <=> OLD.work_request_id) OR NOT (NEW.base_delivery_id <=> OLD.base_delivery_id) OR NOT (NEW.guard_epoch <=> OLD.guard_epoch) OR NOT (NEW.closure_snapshot_json <=> OLD.closure_snapshot_json) OR NOT (NEW.snapshot_hash <=> OLD.snapshot_hash) OR NOT (NEW.submitted_at <=> OLD.submitted_at) OR NOT (NEW.expires_at <=> OLD.expires_at)) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_PROPOSAL'; END IF;
END$$

CREATE TRIGGER tr_proposal_no_delete BEFORE DELETE ON proposals
FOR EACH ROW
BEGIN
  IF OLD.status<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_PROPOSAL'; END IF;
END$$

CREATE TRIGGER tr_delivery_artifacts_insert BEFORE INSERT ON delivery_artifacts
FOR EACH ROW
BEGIN
  IF (SELECT status FROM deliveries WHERE id=NEW.delivery_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_DELIVERY_CHILD'; END IF;
END$$

CREATE TRIGGER tr_delivery_artifacts_update BEFORE UPDATE ON delivery_artifacts
FOR EACH ROW
BEGIN
  IF (SELECT status FROM deliveries WHERE id=OLD.delivery_id)<>'DRAFT' OR (SELECT status FROM deliveries WHERE id=NEW.delivery_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_DELIVERY_CHILD'; END IF;
END$$

CREATE TRIGGER tr_delivery_artifacts_delete BEFORE DELETE ON delivery_artifacts
FOR EACH ROW
BEGIN
  IF (SELECT status FROM deliveries WHERE id=OLD.delivery_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_DELIVERY_CHILD'; END IF;
END$$

CREATE TRIGGER tr_developer_checks_insert BEFORE INSERT ON developer_checks
FOR EACH ROW
BEGIN
  IF (SELECT status FROM deliveries WHERE id=NEW.delivery_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_DELIVERY_CHILD'; END IF;
END$$

CREATE TRIGGER tr_developer_checks_update BEFORE UPDATE ON developer_checks
FOR EACH ROW
BEGIN
  IF (SELECT status FROM deliveries WHERE id=OLD.delivery_id)<>'DRAFT' OR (SELECT status FROM deliveries WHERE id=NEW.delivery_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_DELIVERY_CHILD'; END IF;
END$$

CREATE TRIGGER tr_developer_checks_delete BEFORE DELETE ON developer_checks
FOR EACH ROW
BEGIN
  IF (SELECT status FROM deliveries WHERE id=OLD.delivery_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_DELIVERY_CHILD'; END IF;
END$$

CREATE TRIGGER tr_delivery_immutable BEFORE UPDATE ON deliveries
FOR EACH ROW
BEGIN
  IF OLD.status='SUBMITTED' AND (NOT (NEW.id <=> OLD.id) OR NOT (NEW.created_at <=> OLD.created_at) OR NOT (NEW.workspace_id <=> OLD.workspace_id) OR NOT (NEW.revision_id <=> OLD.revision_id) OR NOT (NEW.submitted_by <=> OLD.submitted_by) OR NOT (NEW.delivery_no <=> OLD.delivery_no) OR NOT (NEW.kind <=> OLD.kind) OR NOT (NEW.status <=> OLD.status) OR NOT (NEW.release_ref <=> OLD.release_ref) OR NOT (NEW.notes <=> OLD.notes) OR NOT (NEW.submitted_at <=> OLD.submitted_at) OR NOT (NEW.previous_delivery_id <=> OLD.previous_delivery_id)) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_DELIVERY'; END IF;
END$$

CREATE TRIGGER tr_delivery_no_delete BEFORE DELETE ON deliveries
FOR EACH ROW
BEGIN
  IF OLD.status='SUBMITTED' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_DELIVERY'; END IF;
END$$

DELIMITER ;

DELIMITER $$
CREATE TRIGGER v3_clarification_replies_update BEFORE UPDATE ON clarification_replies FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_clarification_replies_delete BEFORE DELETE ON clarification_replies FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_consultation_turns_update BEFORE UPDATE ON consultation_turns FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_consultation_turns_delete BEFORE DELETE ON consultation_turns FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_inspection_help_responses_update BEFORE UPDATE ON inspection_help_responses FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_inspection_help_responses_delete BEFORE DELETE ON inspection_help_responses FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_payment_receipt_events_update BEFORE UPDATE ON payment_receipt_events FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_payment_receipt_events_delete BEFORE DELETE ON payment_receipt_events FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_completion_snapshots_update BEFORE UPDATE ON completion_snapshots FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_completion_snapshots_delete BEFORE DELETE ON completion_snapshots FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_ai_request_snapshots_update BEFORE UPDATE ON ai_request_snapshots FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_ai_request_snapshots_delete BEFORE DELETE ON ai_request_snapshots FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_RECORD'; END$$
CREATE TRIGGER v3_revision_item_origins_insert BEFORE INSERT ON revision_item_origins FOR EACH ROW BEGIN IF (SELECT status FROM agreement_revisions WHERE id=NEW.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_AGREEMENT_ORIGIN'; END IF; END$$
CREATE TRIGGER v3_revision_item_origins_update BEFORE UPDATE ON revision_item_origins FOR EACH ROW BEGIN IF (SELECT status FROM agreement_revisions WHERE id=OLD.revision_id)<>'DRAFT' OR (SELECT status FROM agreement_revisions WHERE id=NEW.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_AGREEMENT_ORIGIN'; END IF; END$$
CREATE TRIGGER v3_revision_item_origins_delete BEFORE DELETE ON revision_item_origins FOR EACH ROW BEGIN IF (SELECT status FROM agreement_revisions WHERE id=OLD.revision_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_AGREEMENT_ORIGIN'; END IF; END$$
CREATE TRIGGER v3_corrections_insert BEFORE INSERT ON delivery_corrections FOR EACH ROW BEGIN IF (SELECT status FROM deliveries WHERE id=NEW.delivery_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_CORRECTION'; END IF; END$$
CREATE TRIGGER v3_corrections_update BEFORE UPDATE ON delivery_corrections FOR EACH ROW BEGIN IF (SELECT status FROM deliveries WHERE id=OLD.delivery_id)<>'DRAFT' OR (SELECT status FROM deliveries WHERE id=NEW.delivery_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_CORRECTION'; END IF; END$$
CREATE TRIGGER v3_corrections_delete BEFORE DELETE ON delivery_corrections FOR EACH ROW BEGIN IF (SELECT status FROM deliveries WHERE id=OLD.delivery_id)<>'DRAFT' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_CORRECTION'; END IF; END$$
CREATE TRIGGER v3_revision_new_fields BEFORE UPDATE ON agreement_revisions FOR EACH ROW BEGIN IF OLD.status<>'DRAFT' AND (NOT(NEW.duration_days <=> OLD.duration_days) OR NOT(NEW.start_mode <=> OLD.start_mode)) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_AGREEMENT_DURATION'; END IF; END$$
CREATE TRIGGER v3_posting_items_update BEFORE UPDATE ON posting_items FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_SNAPSHOT_ITEM'; END$$
CREATE TRIGGER v3_posting_items_delete BEFORE DELETE ON posting_items FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_SNAPSHOT_ITEM'; END$$
CREATE TRIGGER v3_application_item_answers_update BEFORE UPDATE ON application_item_answers FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_SNAPSHOT_ITEM'; END$$
CREATE TRIGGER v3_application_item_answers_delete BEFORE DELETE ON application_item_answers FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='APPEND_ONLY_SNAPSHOT_ITEM'; END$$
CREATE TRIGGER v3_payment_records_terms BEFORE UPDATE ON payment_records FOR EACH ROW BEGIN IF NOT(NEW.workspace_id <=> OLD.workspace_id) OR NOT(NEW.settlement_id <=> OLD.settlement_id) OR NOT(NEW.recorded_by <=> OLD.recorded_by) OR NOT(NEW.amount <=> OLD.amount) OR NOT(NEW.paid_on <=> OLD.paid_on) OR NOT(NEW.method_memo <=> OLD.method_memo) OR NOT(NEW.supersedes_record_id <=> OLD.supersedes_record_id) OR NOT(NEW.agreement_hash <=> OLD.agreement_hash) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_PAYMENT_BASIS'; END IF; END$$
CREATE TRIGGER v3_payment_records_delete BEFORE DELETE ON payment_records FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='PAYMENT_HISTORY_REQUIRED'; END$$
CREATE TRIGGER v3_settlements_terms BEFORE UPDATE ON settlements FOR EACH ROW BEGIN IF NOT(NEW.workspace_id <=> OLD.workspace_id) OR NOT(NEW.revision_id <=> OLD.revision_id) OR NOT(NEW.delivery_id <=> OLD.delivery_id) OR NOT(NEW.inspection_id <=> OLD.inspection_id) OR NOT(NEW.agreed_total <=> OLD.agreed_total) OR NOT(NEW.basis_hash <=> OLD.basis_hash) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_PAYMENT_BASIS'; END IF; END$$
CREATE TRIGGER v3_settlements_delete BEFORE DELETE ON settlements FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='PAYMENT_HISTORY_REQUIRED'; END$$
CREATE TRIGGER v3_payment_status BEFORE UPDATE ON payment_records FOR EACH ROW BEGIN IF NEW.status<>OLD.status AND (OLD.status<>'PENDING' OR NEW.status NOT IN ('CONFIRMED','DISPUTED')) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='INVALID_RECEIPT_TRANSITION'; END IF; END$$
DELIMITER ;
