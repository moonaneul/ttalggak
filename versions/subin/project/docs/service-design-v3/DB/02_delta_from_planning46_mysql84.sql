-- V3 ADDITIVE DELTA against the 46-table planning target, not the 41-table local runtime.
-- Apply to an empty disposable validation DB first. No existing DB was migrated.
SET NAMES utf8mb4;
SET time_zone = '+00:00';

ALTER TABLE posting_revisions ADD deadline_mode VARCHAR(16) NOT NULL DEFAULT 'NEGOTIABLE', ADD desired_completion_date DATE, ADD CONSTRAINT ck_v3_deadline CHECK ((deadline_mode='NEGOTIABLE' AND desired_completion_date IS NULL) OR (deadline_mode='DATE' AND desired_completion_date IS NOT NULL));

ALTER TABLE application_revisions ADD UNIQUE uq_v3_application_context(posting_id,posting_revision_id,id);

ALTER TABLE invitations DROP INDEX kind, ADD active_support_posting_id BIGINT GENERATED ALWAYS AS (CASE WHEN kind='SUPPORT' AND status='PENDING' THEN posting_id ELSE NULL END) STORED, ADD UNIQUE uq_v3_pending_support(active_support_posting_id,recipient_id);

ALTER TABLE deliveries ADD evidence_epoch BIGINT NOT NULL DEFAULT 0, ADD basis_hash CHAR(64);

ALTER TABLE ai_runs ADD delivery_id BIGINT, ADD application_revision_id BIGINT, ADD guard_epoch BIGINT, ADD evidence_epoch BIGINT, ADD schema_version VARCHAR(64), ADD request_id VARCHAR(120), ADD context_json JSON, ADD UNIQUE uq_v3_ai_request(request_id);

ALTER TABLE inspections ADD row_version BIGINT NOT NULL DEFAULT 0;

ALTER TABLE inspection_results ADD command_id VARCHAR(120), ADD UNIQUE uq_v3_observation_command(inspection_id,command_id);

ALTER TABLE application_revisions MODIFY available_start DATE NULL;

ALTER TABLE agreement_revisions ADD duration_days INT NULL, ADD start_mode VARCHAR(24) NOT NULL DEFAULT 'AGREED_START', DROP CHECK ck_agreement_revisions_8, ADD CONSTRAINT ck_v3_agreement_duration CHECK (duration_days IS NULL OR duration_days>0), ADD CONSTRAINT ck_v3_start_mode CHECK (start_mode IN ('AGREED_START','FIXED_DATE')), ADD CONSTRAINT ck_v3_frozen_terms CHECK (status='DRAFT' OR (total_amount IS NOT NULL AND duration_days IS NOT NULL AND snapshot_hash IS NOT NULL AND (start_mode='AGREED_START' OR (start_date IS NOT NULL AND delivery_due_date IS NOT NULL))));

CREATE TABLE developer_experiences (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 profile_id BIGINT NOT NULL, title VARCHAR(160) NOT NULL, role_name VARCHAR(120) NOT NULL, summary TEXT NOT NULL,
 start_month DATE, end_month DATE, is_ongoing TINYINT NOT NULL DEFAULT 0, portfolio_url VARCHAR(1000), row_version BIGINT NOT NULL DEFAULT 0,
 FOREIGN KEY(profile_id) REFERENCES developer_profiles(id), CHECK(is_ongoing IN (0,1)), CHECK(end_month IS NULL OR start_month IS NULL OR end_month>=start_month), CHECK(is_ongoing=0 OR end_month IS NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE posting_items (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 posting_id BIGINT NOT NULL, posting_revision_id BIGINT NOT NULL, item_key VARCHAR(40) NOT NULL, item_type VARCHAR(16) NOT NULL, audience VARCHAR(16) NOT NULL,
 title VARCHAR(160) NOT NULL, requirement_text TEXT NOT NULL, knowledge_state VARCHAR(16) NOT NULL, scope_state VARCHAR(16) NOT NULL,
 UNIQUE(posting_revision_id,item_key), UNIQUE(posting_id,posting_revision_id,id), FOREIGN KEY(posting_id,posting_revision_id) REFERENCES posting_revisions(posting_id,id), CHECK(item_type IN ('FEATURE','CONDITION')), CHECK(audience IN ('CUSTOMER','OWNER','COMMON')), CHECK(knowledge_state IN ('KNOWN','UNDECIDED')), CHECK(scope_state IN ('INCLUDED','EXCLUDED','DEFERRED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE application_item_answers (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 posting_id BIGINT NOT NULL, posting_revision_id BIGINT NOT NULL, application_revision_id BIGINT NOT NULL, posting_item_id BIGINT NOT NULL,
 answer_state VARCHAR(16) NOT NULL, answer_text TEXT,
 UNIQUE(application_revision_id,posting_item_id), FOREIGN KEY(posting_id,posting_revision_id,application_revision_id) REFERENCES application_revisions(posting_id,posting_revision_id,id), FOREIGN KEY(posting_id,posting_revision_id,posting_item_id) REFERENCES posting_items(posting_id,posting_revision_id,id), CHECK(answer_state IN ('INCLUDED','EXCLUDED','DISCUSS','UNANSWERED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE clarification_threads (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 posting_id BIGINT NOT NULL, posting_revision_id BIGINT NOT NULL, application_id BIGINT NOT NULL, posting_item_id BIGINT NOT NULL,
 asked_by BIGINT NOT NULL, question_text TEXT NOT NULL, status VARCHAR(20) NOT NULL DEFAULT 'OPEN', row_version BIGINT NOT NULL DEFAULT 0,
 UNIQUE(application_id,id), FOREIGN KEY(posting_id,application_id) REFERENCES applications(posting_id,id), FOREIGN KEY(posting_id,posting_revision_id,posting_item_id) REFERENCES posting_items(posting_id,posting_revision_id,id), FOREIGN KEY(asked_by) REFERENCES members(id), CHECK(status IN ('OPEN','ANSWERED','CANCELED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE clarification_replies (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 application_id BIGINT NOT NULL, thread_id BIGINT NOT NULL, reply_no INT NOT NULL, answered_by BIGINT NOT NULL,
 answer_text TEXT NOT NULL, proposed_term TEXT NOT NULL, additional_amount DECIMAL(15,0) NOT NULL DEFAULT 0, additional_days INT NOT NULL DEFAULT 0,
 UNIQUE(thread_id,reply_no), UNIQUE(thread_id,id), FOREIGN KEY(application_id,thread_id) REFERENCES clarification_threads(application_id,id), FOREIGN KEY(answered_by) REFERENCES members(id), CHECK(reply_no>0), CHECK(additional_amount>=0), CHECK(additional_days>=0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE revision_item_origins (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 workspace_id BIGINT NOT NULL, revision_id BIGINT NOT NULL, requirement_id BIGINT NOT NULL, posting_item_id BIGINT,
 thread_id BIGINT, reply_id BIGINT, applied_by BIGINT NOT NULL, final_text TEXT NOT NULL,
 UNIQUE(revision_id,requirement_id), FOREIGN KEY(workspace_id,revision_id,requirement_id) REFERENCES revision_requirements(workspace_id,revision_id,requirement_id), FOREIGN KEY(posting_item_id) REFERENCES posting_items(id), FOREIGN KEY(thread_id,reply_id) REFERENCES clarification_replies(thread_id,id), FOREIGN KEY(applied_by) REFERENCES members(id), CHECK((thread_id IS NULL AND reply_id IS NULL) OR (thread_id IS NOT NULL AND reply_id IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE consultation_turns (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 draft_id BIGINT NOT NULL, ai_run_id BIGINT, actor_id BIGINT NOT NULL, turn_kind VARCHAR(24) NOT NULL, content_json JSON NOT NULL, draft_version BIGINT NOT NULL,
 FOREIGN KEY(draft_id) REFERENCES project_drafts(id), FOREIGN KEY(ai_run_id) REFERENCES ai_runs(id), FOREIGN KEY(actor_id) REFERENCES members(id), CHECK(turn_kind IN ('OWNER_INPUT','AI_SUGGESTION','OWNER_ANSWER','OWNER_APPLY'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE inspection_help_requests (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 workspace_id BIGINT NOT NULL, revision_id BIGINT NOT NULL, delivery_id BIGINT NOT NULL, inspection_id BIGINT NOT NULL,
 requested_by BIGINT NOT NULL, status VARCHAR(16) NOT NULL DEFAULT 'OPEN', row_version BIGINT NOT NULL DEFAULT 0,
 UNIQUE(workspace_id,id), FOREIGN KEY(workspace_id,revision_id,delivery_id) REFERENCES deliveries(workspace_id,revision_id,id), FOREIGN KEY(workspace_id,revision_id,inspection_id) REFERENCES inspections(workspace_id,revision_id,id), FOREIGN KEY(requested_by) REFERENCES members(id), CHECK(status IN ('OPEN','ANSWERED','CLOSED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE inspection_help_items (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 workspace_id BIGINT NOT NULL, revision_id BIGINT NOT NULL, help_request_id BIGINT NOT NULL, criterion_id BIGINT NOT NULL, observed_sequence INT NOT NULL,
 UNIQUE(help_request_id,criterion_id), FOREIGN KEY(workspace_id,help_request_id) REFERENCES inspection_help_requests(workspace_id,id), FOREIGN KEY(workspace_id,revision_id,criterion_id) REFERENCES acceptance_criteria(workspace_id,revision_id,id), CHECK(observed_sequence>0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE inspection_help_responses (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 workspace_id BIGINT NOT NULL, help_request_id BIGINT NOT NULL, responded_by BIGINT NOT NULL,
 instructions TEXT NOT NULL, evidence_text TEXT NOT NULL, document_id BIGINT,
 FOREIGN KEY(workspace_id,help_request_id) REFERENCES inspection_help_requests(workspace_id,id), FOREIGN KEY(responded_by) REFERENCES members(id), FOREIGN KEY(document_id) REFERENCES documents(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE delivery_corrections (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 workspace_id BIGINT NOT NULL, revision_id BIGINT NOT NULL, delivery_id BIGINT NOT NULL, previous_delivery_id BIGINT NOT NULL,
 origin_inspection_id BIGINT NOT NULL, criterion_id BIGINT NOT NULL, work_request_id BIGINT NOT NULL,
 correction_text TEXT NOT NULL, verification_text TEXT NOT NULL, artifact_id BIGINT,
 UNIQUE(delivery_id,criterion_id), FOREIGN KEY(workspace_id,revision_id,delivery_id) REFERENCES deliveries(workspace_id,revision_id,id), FOREIGN KEY(workspace_id,revision_id,previous_delivery_id) REFERENCES deliveries(workspace_id,revision_id,id), FOREIGN KEY(workspace_id,revision_id,origin_inspection_id) REFERENCES inspections(workspace_id,revision_id,id), FOREIGN KEY(workspace_id,revision_id,criterion_id) REFERENCES acceptance_criteria(workspace_id,revision_id,id), FOREIGN KEY(workspace_id,work_request_id) REFERENCES work_requests(workspace_id,id), FOREIGN KEY(workspace_id,artifact_id) REFERENCES delivery_artifacts(workspace_id,id), CHECK(delivery_id<>previous_delivery_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE settlements (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 workspace_id BIGINT NOT NULL, revision_id BIGINT NOT NULL, delivery_id BIGINT NOT NULL, inspection_id BIGINT NOT NULL,
 agreed_total DECIMAL(15,0) NOT NULL, basis_hash CHAR(64) NOT NULL, status VARCHAR(16) NOT NULL DEFAULT 'OPEN', row_version BIGINT NOT NULL DEFAULT 0, completed_at DATETIME(6),
 UNIQUE(workspace_id), UNIQUE(workspace_id,id), FOREIGN KEY(workspace_id,revision_id) REFERENCES agreement_revisions(workspace_id,id), FOREIGN KEY(workspace_id,revision_id,delivery_id) REFERENCES deliveries(workspace_id,revision_id,id), FOREIGN KEY(workspace_id,revision_id,inspection_id) REFERENCES inspections(workspace_id,revision_id,id), CHECK(agreed_total>0), CHECK(status IN ('OPEN','COMPLETE')), CHECK((status='COMPLETE' AND completed_at IS NOT NULL) OR (status='OPEN' AND completed_at IS NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE payment_records (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 workspace_id BIGINT NOT NULL, settlement_id BIGINT NOT NULL, recorded_by BIGINT NOT NULL, amount DECIMAL(15,0) NOT NULL,
 paid_on DATE NOT NULL, method_memo VARCHAR(500) NOT NULL, status VARCHAR(16) NOT NULL DEFAULT 'PENDING', row_version BIGINT NOT NULL DEFAULT 0,
 supersedes_record_id BIGINT, agreement_hash CHAR(64) NOT NULL,
 pending_settlement_id BIGINT GENERATED ALWAYS AS (CASE WHEN status='PENDING' THEN settlement_id ELSE NULL END) STORED,
 UNIQUE(workspace_id,id), UNIQUE(pending_settlement_id), UNIQUE(supersedes_record_id), FOREIGN KEY(workspace_id,settlement_id) REFERENCES settlements(workspace_id,id), FOREIGN KEY(recorded_by) REFERENCES members(id), FOREIGN KEY(workspace_id,supersedes_record_id) REFERENCES payment_records(workspace_id,id), CHECK(amount>0), CHECK(status IN ('PENDING','CONFIRMED','DISPUTED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE payment_receipt_events (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 workspace_id BIGINT NOT NULL, payment_record_id BIGINT NOT NULL, actor_id BIGINT NOT NULL, decision VARCHAR(16) NOT NULL, reason VARCHAR(900),
 UNIQUE(payment_record_id), FOREIGN KEY(workspace_id,payment_record_id) REFERENCES payment_records(workspace_id,id), FOREIGN KEY(actor_id) REFERENCES members(id), CHECK(decision IN ('CONFIRM','DISPUTE')), CHECK(decision<>'DISPUTE' OR (reason IS NOT NULL AND CHAR_LENGTH(TRIM(reason))>0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE completion_snapshots (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 workspace_id BIGINT NOT NULL, revision_id BIGINT NOT NULL, delivery_id BIGINT NOT NULL, inspection_id BIGINT NOT NULL,
 settlement_id BIGINT NOT NULL, snapshot_hash CHAR(64) NOT NULL, summary_json JSON NOT NULL, created_by BIGINT NOT NULL,
 UNIQUE(workspace_id), FOREIGN KEY(workspace_id,revision_id) REFERENCES agreement_revisions(workspace_id,id), FOREIGN KEY(workspace_id,revision_id,delivery_id) REFERENCES deliveries(workspace_id,revision_id,id), FOREIGN KEY(workspace_id,revision_id,inspection_id) REFERENCES inspections(workspace_id,revision_id,id), FOREIGN KEY(workspace_id,settlement_id) REFERENCES settlements(workspace_id,id), FOREIGN KEY(created_by) REFERENCES members(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE ai_request_snapshots (
 id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 ai_run_id BIGINT NOT NULL, request_id VARCHAR(120) NOT NULL, schema_version VARCHAR(64) NOT NULL, task VARCHAR(24) NOT NULL,
 request_hash CHAR(64) NOT NULL, context_json JSON NOT NULL, evidence_manifest JSON NOT NULL, request_object_key VARCHAR(500) NOT NULL,
 UNIQUE(ai_run_id), UNIQUE(request_id), FOREIGN KEY(ai_run_id) REFERENCES ai_runs(id), CHECK(task IN ('CONSULT','RECOMMEND','COMPARE','CHANGE','REVIEW_GUIDE','EXTRACT'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE ai_runs ADD CONSTRAINT fk_v3_ai_delivery FOREIGN KEY(workspace_id,base_revision_id,delivery_id) REFERENCES deliveries(workspace_id,revision_id,id);
