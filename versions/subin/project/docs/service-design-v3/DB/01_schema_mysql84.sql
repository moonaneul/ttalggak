-- FINAL V3 empty-schema installation. Does not select a database.
-- Target design only. Existing core v2 follows unchanged. NOT APPLIED.
-- Service design v2. MySQL 8.0.16+ target; EMPTY TEST schema only.
-- UTC DATETIME(6); no DROP/DELETE/TRUNCATE. No migration from synthetic v1.
SET NAMES utf8mb4;
SET time_zone = '+00:00';

CREATE TABLE members (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  login_id VARCHAR(20) NOT NULL,
  nickname VARCHAR(20) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  account_type VARCHAR(32) NOT NULL DEFAULT 'USER',
  status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
  auth_version BIGINT NOT NULL DEFAULT 0,
  withdrawn_at DATETIME(6),
  UNIQUE (login_id),
  UNIQUE (nickname),
  CONSTRAINT ck_members_1 CHECK (account_type IN ('USER','ADMIN')),
  CONSTRAINT ck_members_2 CHECK (status IN ('ACTIVE','RESTRICTED','LOCKED','WITHDRAWN'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE consent_events (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  member_id BIGINT NOT NULL,
  purpose VARCHAR(40) NOT NULL,
  policy_version VARCHAR(40) NOT NULL,
  granted TINYINT NOT NULL DEFAULT 0,
  content_hash VARCHAR(64) NOT NULL,
  CONSTRAINT ck_consent_events_1 CHECK (granted IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE developer_profiles (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  member_id BIGINT NOT NULL,
  headline VARCHAR(120) NOT NULL,
  bio TEXT NOT NULL,
  field VARCHAR(40) NOT NULL,
  experience_json TEXT NOT NULL,
  is_public TINYINT NOT NULL DEFAULT 0,
  matching_opt_in TINYINT NOT NULL DEFAULT 0,
  available_for_new_work TINYINT NOT NULL DEFAULT 0,
  is_restricted TINYINT NOT NULL DEFAULT 0,
  row_version BIGINT NOT NULL DEFAULT 0,
  UNIQUE (member_id),
  CONSTRAINT ck_developer_profiles_1 CHECK (is_public IN (0,1)),
  CONSTRAINT ck_developer_profiles_2 CHECK (matching_opt_in IN (0,1)),
  CONSTRAINT ck_developer_profiles_3 CHECK (available_for_new_work IN (0,1)),
  CONSTRAINT ck_developer_profiles_4 CHECK (is_restricted IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE skills (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  code VARCHAR(40) NOT NULL,
  name VARCHAR(80) NOT NULL,
  UNIQUE (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE profile_skills (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  profile_id BIGINT NOT NULL,
  skill_id BIGINT NOT NULL,
  UNIQUE (profile_id, skill_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE project_drafts (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  owner_id BIGINT NOT NULL,
  title VARCHAR(160) NOT NULL,
  content_json JSON NOT NULL,
  row_version BIGINT NOT NULL DEFAULT 0,
  archived_at DATETIME(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE postings (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  owner_id BIGINT NOT NULL,
  draft_id BIGINT NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  current_revision_id BIGINT,
  recruit_deadline DATETIME(6) NOT NULL,
  is_restricted TINYINT NOT NULL DEFAULT 0,
  row_version BIGINT NOT NULL DEFAULT 0,
  UNIQUE (draft_id),
  CONSTRAINT ck_postings_1 CHECK (status IN ('DRAFT','OPEN','EXPIRED','PAUSED','MATCHED','CANCELED')),
  CONSTRAINT ck_postings_2 CHECK (is_restricted IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE posting_revisions (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  posting_id BIGINT NOT NULL,
  revision_no INT NOT NULL,
  title VARCHAR(160) NOT NULL,
  service_type VARCHAR(40) NOT NULL,
  development_type VARCHAR(40) NOT NULL,
  budget_type VARCHAR(32) NOT NULL,
  budget_min DECIMAL(15,0),
  budget_max DECIMAL(15,0),
  desired_days INT,
  public_scope_json JSON NOT NULL,
  snapshot_hash VARCHAR(64) NOT NULL,
  UNIQUE (posting_id, id),
  UNIQUE (posting_id, revision_no),
  CONSTRAINT ck_posting_revisions_1 CHECK (budget_type IN ('FIXED','RANGE','NEGOTIABLE')),
  CONSTRAINT ck_posting_revisions_2 CHECK ((budget_type='NEGOTIABLE' AND budget_min IS NULL AND budget_max IS NULL) OR (budget_type IN ('FIXED','RANGE') AND budget_min IS NOT NULL AND budget_max IS NOT NULL AND budget_min>0 AND budget_max>=budget_min)),
  CONSTRAINT ck_posting_revisions_3 CHECK (budget_type<>'FIXED' OR budget_min=budget_max),
  CONSTRAINT ck_posting_revisions_4 CHECK (desired_days IS NULL OR desired_days>0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE applications (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  posting_id BIGINT NOT NULL,
  applicant_id BIGINT NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  current_revision_id BIGINT,
  close_reason VARCHAR(40),
  row_version BIGINT NOT NULL DEFAULT 0,
  UNIQUE (posting_id, applicant_id),
  UNIQUE (posting_id, id),
  CONSTRAINT ck_applications_1 CHECK (status IN ('DRAFT','SUBMITTED','RECONFIRM','OFFERED','ACCEPTED','WITHDRAWN','CLOSED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE application_revisions (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  posting_id BIGINT NOT NULL,
  application_id BIGINT NOT NULL,
  posting_revision_id BIGINT NOT NULL,
  revision_no INT NOT NULL,
  quote_amount DECIMAL(15,0) NOT NULL,
  duration_days INT NOT NULL,
  available_start DATE NOT NULL,
  scope_json JSON NOT NULL,
  profile_snapshot_json JSON NOT NULL,
  snapshot_hash VARCHAR(64) NOT NULL,
  submitted_at DATETIME(6) NOT NULL,
  UNIQUE (application_id, id),
  UNIQUE (application_id, revision_no),
  CONSTRAINT ck_application_revisions_1 CHECK (quote_amount>0),
  CONSTRAINT ck_application_revisions_2 CHECK (duration_days>0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE ai_runs (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  requested_by BIGINT NOT NULL,
  workspace_id BIGINT,
  draft_id BIGINT,
  posting_revision_id BIGINT,
  base_revision_id BIGINT,
  kind VARCHAR(32) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  model_name VARCHAR(100),
  input_hash VARCHAR(64) NOT NULL,
  result_json JSON,
  error_code VARCHAR(50),
  completed_at DATETIME(6),
  CONSTRAINT ck_ai_runs_1 CHECK (kind IN ('CONSULT','RECOMMEND','EXTRACT','COMPARE','CHANGE','REVIEW_GUIDE')),
  CONSTRAINT ck_ai_runs_2 CHECK (status IN ('PENDING','RUNNING','SUCCEEDED','FAILED','STALE')),
  CONSTRAINT ck_ai_runs_3 CHECK (base_revision_id IS NULL OR workspace_id IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE recommendation_candidates (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  ai_run_id BIGINT NOT NULL,
  member_id BIGINT NOT NULL,
  rank_no TINYINT NOT NULL,
  reason_json JSON NOT NULL,
  UNIQUE (ai_run_id, rank_no),
  UNIQUE (ai_run_id, member_id),
  CONSTRAINT ck_recommendation_candidates_1 CHECK (rank_no BETWEEN 1 AND 5)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE invitations (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  kind VARCHAR(32) NOT NULL,
  sender_id BIGINT NOT NULL,
  recipient_id BIGINT NOT NULL,
  posting_id BIGINT,
  draft_id BIGINT,
  ai_run_id BIGINT,
  sender_side VARCHAR(32) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  expires_at DATETIME(6) NOT NULL,
  responded_at DATETIME(6),
  active_draft_id BIGINT GENERATED ALWAYS AS (CASE WHEN kind='DIRECT' AND status='PENDING' THEN draft_id ELSE NULL END) STORED,
  entry_mode VARCHAR(32),
  UNIQUE (kind, posting_id, recipient_id),
  UNIQUE (active_draft_id),
  CONSTRAINT ck_invitations_1 CHECK (kind IN ('SUPPORT','DIRECT')),
  CONSTRAINT ck_invitations_2 CHECK (sender_side IN ('CLIENT','DEVELOPER')),
  CONSTRAINT ck_invitations_3 CHECK (status IN ('PENDING','APPLIED','ACCEPTED','DECLINED','CANCELED','EXPIRED')),
  CONSTRAINT ck_invitations_4 CHECK (sender_id<>recipient_id),
  CONSTRAINT ck_invitations_5 CHECK ((kind='SUPPORT' AND posting_id IS NOT NULL AND draft_id IS NULL AND sender_side='CLIENT' AND status<>'ACCEPTED') OR (kind='DIRECT' AND draft_id IS NOT NULL AND posting_id IS NULL AND ai_run_id IS NULL AND status<>'APPLIED')),
  CONSTRAINT ck_invitations_6 CHECK ((kind='SUPPORT' AND entry_mode IS NULL) OR (kind='DIRECT' AND entry_mode IS NOT NULL AND entry_mode IN ('NEW_AGREEMENT','REGISTER_EXISTING')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE selection_offers (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  posting_id BIGINT NOT NULL,
  application_id BIGINT NOT NULL,
  application_revision_id BIGINT NOT NULL,
  posting_revision_id BIGINT NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  expires_at DATETIME(6) NOT NULL,
  responded_at DATETIME(6),
  released_at DATETIME(6),
  active_posting_id BIGINT GENERATED ALWAYS AS (CASE WHEN status='PENDING' OR (status='ACCEPTED' AND released_at IS NULL) THEN posting_id ELSE NULL END) STORED,
  UNIQUE (active_posting_id),
  UNIQUE (posting_id, id),
  CONSTRAINT ck_selection_offers_1 CHECK (status IN ('PENDING','ACCEPTED','DECLINED','CANCELED','EXPIRED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE workspaces (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  source_offer_id BIGINT,
  source_invitation_id BIGINT,
  entry_mode VARCHAR(32) NOT NULL,
  phase VARCHAR(32) NOT NULL DEFAULT 'NEGOTIATING',
  current_revision_id BIGINT,
  current_delivery_id BIGINT,
  closure_proposal_id BIGINT,
  state_epoch BIGINT NOT NULL DEFAULT 0,
  closed_at DATETIME(6),
  review_deadline_at DATETIME(6),
  UNIQUE (source_offer_id),
  UNIQUE (source_invitation_id),
  CONSTRAINT ck_workspaces_1 CHECK ((source_offer_id IS NOT NULL AND source_invitation_id IS NULL) OR (source_offer_id IS NULL AND source_invitation_id IS NOT NULL)),
  CONSTRAINT ck_workspaces_2 CHECK (entry_mode IN ('NEW_AGREEMENT','REGISTER_EXISTING')),
  CONSTRAINT ck_workspaces_3 CHECK (phase IN ('NEGOTIATING','NEGOTIATION_CLOSED','DEVELOPING','REVIEWING','REVIEW_ACCEPTED','CLOSED_NORMAL','CLOSED_EARLY'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE workspace_members (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  member_id BIGINT NOT NULL,
  side VARCHAR(32) NOT NULL,
  archived_at DATETIME(6),
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, member_id),
  UNIQUE (workspace_id, side),
  CONSTRAINT ck_workspace_members_1 CHECK (side IN ('CLIENT','DEVELOPER'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE agreement_revisions (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  revision_no INT NOT NULL,
  version_no INT,
  status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  base_revision_id BIGINT,
  total_amount DECIMAL(15,0),
  tax_type VARCHAR(32) NOT NULL DEFAULT 'UNDECIDED',
  start_date DATE,
  delivery_due_date DATE,
  review_days INT,
  recheck_days INT,
  review_start_rule VARCHAR(32) NOT NULL DEFAULT 'SUBMISSION',
  explicit_review_date DATE,
  terms_json JSON NOT NULL,
  snapshot_hash VARCHAR(64),
  confirmed_at DATETIME(6),
  row_version BIGINT NOT NULL DEFAULT 0,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, revision_no),
  UNIQUE (workspace_id, version_no),
  CONSTRAINT ck_agreement_revisions_1 CHECK (status IN ('DRAFT','FROZEN','CONFIRMED')),
  CONSTRAINT ck_agreement_revisions_2 CHECK (tax_type IN ('INCLUDED','EXCLUDED','EXEMPT','UNDECIDED')),
  CONSTRAINT ck_agreement_revisions_3 CHECK (review_start_rule IN ('SUBMISSION','ACCESS_CONFIRMED','EXPLICIT_DATE')),
  CONSTRAINT ck_agreement_revisions_4 CHECK (total_amount IS NULL OR total_amount>0),
  CONSTRAINT ck_agreement_revisions_5 CHECK (delivery_due_date IS NULL OR start_date IS NULL OR delivery_due_date>=start_date),
  CONSTRAINT ck_agreement_revisions_6 CHECK (review_days IS NULL OR review_days>0),
  CONSTRAINT ck_agreement_revisions_7 CHECK (recheck_days IS NULL OR recheck_days>0),
  CONSTRAINT ck_agreement_revisions_8 CHECK (status='DRAFT' OR (total_amount IS NOT NULL AND start_date IS NOT NULL AND delivery_due_date IS NOT NULL AND review_days IS NOT NULL AND recheck_days IS NOT NULL AND tax_type<>'UNDECIDED' AND snapshot_hash IS NOT NULL)),
  CONSTRAINT ck_agreement_revisions_9 CHECK ((status='CONFIRMED' AND version_no IS NOT NULL AND confirmed_at IS NOT NULL) OR (status<>'CONFIRMED' AND version_no IS NULL AND confirmed_at IS NULL)),
  CONSTRAINT ck_agreement_revisions_10 CHECK (review_start_rule<>'EXPLICIT_DATE' OR explicit_review_date IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE requirements (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  requirement_key VARCHAR(40) NOT NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, requirement_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE revision_requirements (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  revision_id BIGINT NOT NULL,
  requirement_id BIGINT NOT NULL,
  name VARCHAR(160) NOT NULL,
  description TEXT NOT NULL,
  kind VARCHAR(32) NOT NULL,
  scope_type VARCHAR(32) NOT NULL,
  details_json JSON NOT NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, revision_id, requirement_id),
  CONSTRAINT ck_revision_requirements_1 CHECK (kind IN ('FUNCTION','QUALITY','DELIVERABLE')),
  CONSTRAINT ck_revision_requirements_2 CHECK (scope_type IN ('INCLUDED','EXCLUDED','DEFERRED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE acceptance_criteria (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  revision_id BIGINT NOT NULL,
  requirement_id BIGINT NOT NULL,
  criterion_key VARCHAR(40) NOT NULL,
  inspector_type VARCHAR(32) NOT NULL,
  method TEXT NOT NULL,
  expected_result TEXT NOT NULL,
  environment_json JSON NOT NULL,
  is_required TINYINT NOT NULL DEFAULT 1,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, revision_id, id),
  UNIQUE (revision_id, criterion_key),
  CONSTRAINT ck_acceptance_criteria_1 CHECK (inspector_type IN ('CLIENT','DEVELOPER','EXTERNAL_REPORT')),
  CONSTRAINT ck_acceptance_criteria_2 CHECK (is_required IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE payment_terms (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  revision_id BIGINT NOT NULL,
  sequence_no INT NOT NULL,
  amount DECIMAL(15,0) NOT NULL,
  condition_text TEXT NOT NULL,
  due_date DATE,
  UNIQUE (workspace_id, id),
  UNIQUE (revision_id, sequence_no),
  CONSTRAINT ck_payment_terms_1 CHECK (amount>0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE work_requests (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  base_revision_id BIGINT NOT NULL,
  requester_id BIGINT NOT NULL,
  kind VARCHAR(32) NOT NULL DEFAULT 'UNKNOWN',
  status VARCHAR(32) NOT NULL DEFAULT 'WAITING',
  description TEXT NOT NULL,
  origin_inspection_id BIGINT,
  origin_delivery_id BIGINT,
  desired_by DATE,
  is_post_closure TINYINT NOT NULL DEFAULT 0,
  completed_at DATETIME(6),
  UNIQUE (workspace_id, id),
  CONSTRAINT ck_work_requests_1 CHECK (kind IN ('UNKNOWN','QUESTION','CORRECTION','CHANGE')),
  CONSTRAINT ck_work_requests_2 CHECK (status IN ('WAITING','DISCUSSING','IN_PROGRESS','AWAITING_CHECK','DONE','CANCELED')),
  CONSTRAINT ck_work_requests_3 CHECK (is_post_closure IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE request_targets (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  work_request_id BIGINT NOT NULL,
  requirement_id BIGINT NOT NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (work_request_id, requirement_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE proposals (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  kind VARCHAR(32) NOT NULL,
  proposer_id BIGINT NOT NULL,
  responder_id BIGINT NOT NULL,
  candidate_revision_id BIGINT,
  base_revision_id BIGINT,
  work_request_id BIGINT,
  base_delivery_id BIGINT,
  guard_epoch BIGINT,
  closure_snapshot_json JSON,
  status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  snapshot_hash VARCHAR(64),
  submitted_at DATETIME(6),
  expires_at DATETIME(6),
  decided_at DATETIME(6),
  UNIQUE (workspace_id, id),
  UNIQUE (candidate_revision_id),
  CONSTRAINT ck_proposals_1 CHECK (kind IN ('INITIAL','CHANGE','CLOSE_NORMAL','CLOSE_EARLY')),
  CONSTRAINT ck_proposals_2 CHECK (proposer_id<>responder_id),
  CONSTRAINT ck_proposals_3 CHECK (status IN ('DRAFT','PENDING','APPROVED','REJECTED','WITHDRAWN','STALE')),
  CONSTRAINT ck_proposals_4 CHECK ((kind IN ('INITIAL','CHANGE') AND candidate_revision_id IS NOT NULL AND closure_snapshot_json IS NULL) OR (kind IN ('CLOSE_NORMAL','CLOSE_EARLY') AND candidate_revision_id IS NULL AND base_revision_id IS NOT NULL)),
  CONSTRAINT ck_proposals_5 CHECK (kind<>'INITIAL' OR base_revision_id IS NULL),
  CONSTRAINT ck_proposals_6 CHECK (kind<>'CHANGE' OR (base_revision_id IS NOT NULL AND work_request_id IS NOT NULL)),
  CONSTRAINT ck_proposals_7 CHECK (status='DRAFT' OR (snapshot_hash IS NOT NULL AND submitted_at IS NOT NULL)),
  CONSTRAINT ck_proposals_8 CHECK (base_delivery_id IS NULL OR workspace_id IS NOT NULL),
  CONSTRAINT ck_proposals_9 CHECK (status='DRAFT' OR kind NOT IN ('CLOSE_NORMAL','CLOSE_EARLY') OR (closure_snapshot_json IS NOT NULL AND guard_epoch IS NOT NULL)),
  CONSTRAINT ck_proposals_10 CHECK (kind<>'CLOSE_NORMAL' OR status='DRAFT' OR base_delivery_id IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE proposal_decisions (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  proposal_id BIGINT NOT NULL,
  actor_id BIGINT NOT NULL,
  action VARCHAR(32) NOT NULL,
  snapshot_hash VARCHAR(64) NOT NULL,
  response_slot BIGINT GENERATED ALWAYS AS (CASE WHEN action IN ('ACCEPT','REJECT') THEN proposal_id ELSE NULL END) STORED,
  UNIQUE (workspace_id, id),
  UNIQUE (proposal_id, actor_id, action),
  UNIQUE (response_slot),
  CONSTRAINT ck_proposal_decisions_1 CHECK (action IN ('SUBMIT','ACCEPT','REJECT','WITHDRAW'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE documents (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  owner_id BIGINT NOT NULL,
  draft_id BIGINT,
  object_key VARCHAR(200) NOT NULL,
  original_name VARCHAR(200) NOT NULL,
  mime_type VARCHAR(80) NOT NULL,
  size_bytes BIGINT NOT NULL,
  sha256 VARCHAR(64) NOT NULL,
  extraction_status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  owner_ai_allowed TINYINT NOT NULL DEFAULT 0,
  source_kind VARCHAR(40) NOT NULL,
  UNIQUE (object_key),
  CONSTRAINT ck_documents_1 CHECK (size_bytes>0 AND size_bytes<=10485760),
  CONSTRAINT ck_documents_2 CHECK (extraction_status IN ('PENDING','EXTRACTED','UNSUPPORTED_SCAN','FAILED')),
  CONSTRAINT ck_documents_3 CHECK (owner_ai_allowed IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE document_grants (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  document_id BIGINT NOT NULL,
  workspace_id BIGINT NOT NULL,
  granted_by BIGINT NOT NULL,
  share_enabled TINYINT NOT NULL DEFAULT 0,
  ai_allowed TINYINT NOT NULL DEFAULT 0,
  retained_basis TINYINT NOT NULL DEFAULT 0,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, document_id),
  CONSTRAINT ck_document_grants_1 CHECK (share_enabled IN (0,1)),
  CONSTRAINT ck_document_grants_2 CHECK (ai_allowed IN (0,1)),
  CONSTRAINT ck_document_grants_3 CHECK (retained_basis IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE revision_documents (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  revision_id BIGINT NOT NULL,
  document_id BIGINT NOT NULL,
  document_hash VARCHAR(64) NOT NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (revision_id, document_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE document_chunks (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  document_id BIGINT NOT NULL,
  chunk_no INT NOT NULL,
  page_no INT,
  start_offset INT NOT NULL,
  end_offset INT NOT NULL,
  content_text TEXT NOT NULL,
  content_hash VARCHAR(64) NOT NULL,
  UNIQUE (document_id, chunk_no),
  CONSTRAINT ck_document_chunks_1 CHECK (start_offset>=0 AND end_offset>=start_offset)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE deliveries (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  revision_id BIGINT NOT NULL,
  submitted_by BIGINT NOT NULL,
  delivery_no INT NOT NULL,
  kind VARCHAR(32) NOT NULL DEFAULT 'FINAL',
  status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
  release_ref VARCHAR(120),
  notes TEXT NOT NULL,
  submitted_at DATETIME(6),
  access_confirmed_at DATETIME(6),
  review_requested_at DATETIME(6),
  previous_delivery_id BIGINT,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, delivery_no),
  UNIQUE (workspace_id, revision_id, id),
  CONSTRAINT ck_deliveries_1 CHECK (kind IN ('FINAL','INTERMEDIATE')),
  CONSTRAINT ck_deliveries_2 CHECK (status IN ('DRAFT','SUBMITTED')),
  CONSTRAINT ck_deliveries_3 CHECK (status<>'SUBMITTED' OR submitted_at IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE delivery_artifacts (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  delivery_id BIGINT NOT NULL,
  kind VARCHAR(32) NOT NULL,
  label VARCHAR(160) NOT NULL,
  url VARCHAR(1000),
  document_id BIGINT,
  UNIQUE (workspace_id, id),
  CONSTRAINT ck_delivery_artifacts_1 CHECK (kind IN ('LINK','DOCUMENT')),
  CONSTRAINT ck_delivery_artifacts_2 CHECK ((kind='LINK' AND url IS NOT NULL AND document_id IS NULL) OR (kind='DOCUMENT' AND document_id IS NOT NULL AND url IS NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE developer_checks (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  revision_id BIGINT NOT NULL,
  delivery_id BIGINT NOT NULL,
  criterion_id BIGINT NOT NULL,
  result VARCHAR(32) NOT NULL,
  evidence TEXT NOT NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (delivery_id, criterion_id),
  CONSTRAINT ck_developer_checks_1 CHECK (result IN ('PASS','FAIL','NOT_RUN'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE inspections (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  revision_id BIGINT NOT NULL,
  delivery_id BIGINT NOT NULL,
  client_id BIGINT NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
  attempt_no INT NOT NULL,
  decided_at DATETIME(6),
  UNIQUE (workspace_id, id),
  UNIQUE (delivery_id, attempt_no),
  UNIQUE (workspace_id, revision_id, id),
  CONSTRAINT ck_inspections_1 CHECK (status IN ('OPEN','CHANGES_REQUESTED','ACCEPTED','STALE'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE inspection_results (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  workspace_id BIGINT NOT NULL,
  revision_id BIGINT NOT NULL,
  inspection_id BIGINT NOT NULL,
  criterion_id BIGINT NOT NULL,
  observed_by BIGINT NOT NULL,
  result VARCHAR(32) NOT NULL,
  actual_result TEXT NOT NULL,
  evidence_json JSON,
  sequence_no INT NOT NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (inspection_id, criterion_id, sequence_no),
  CONSTRAINT ck_inspection_results_1 CHECK (result IN ('UNCHECKED','PASS','FAIL','BLOCKED','EVIDENCE_PENDING','RECHECK'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE messages (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  author_id BIGINT NOT NULL,
  application_id BIGINT,
  workspace_id BIGINT,
  work_request_id BIGINT,
  body TEXT NOT NULL,
  CONSTRAINT ck_messages_1 CHECK ((application_id IS NOT NULL AND workspace_id IS NULL AND work_request_id IS NULL) OR (application_id IS NULL AND workspace_id IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE notifications (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  recipient_id BIGINT NOT NULL,
  event_key VARCHAR(120) NOT NULL,
  target_kind VARCHAR(40) NOT NULL,
  target_id BIGINT,
  read_at DATETIME(6),
  UNIQUE (recipient_id, event_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE reports (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  reporter_id BIGINT NOT NULL,
  target_kind VARCHAR(40) NOT NULL,
  target_id BIGINT NOT NULL,
  reason_code VARCHAR(40) NOT NULL,
  description TEXT NOT NULL,
  minimal_evidence_json JSON,
  status VARCHAR(32) NOT NULL DEFAULT 'RECEIVED',
  resolution VARCHAR(40),
  CONSTRAINT ck_reports_1 CHECK (status IN ('RECEIVED','REVIEWING','RESOLVED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE admin_actions (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  admin_id BIGINT NOT NULL,
  report_id BIGINT,
  target_kind VARCHAR(40) NOT NULL,
  target_id BIGINT NOT NULL,
  action_code VARCHAR(40) NOT NULL,
  reason TEXT NOT NULL,
  before_json JSON NOT NULL,
  after_json JSON NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE audit_events (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  actor_id BIGINT,
  workspace_id BIGINT,
  event_key VARCHAR(120) NOT NULL,
  event_type VARCHAR(60) NOT NULL,
  target_kind VARCHAR(40) NOT NULL,
  target_id BIGINT,
  details_json JSON NOT NULL,
  request_id VARCHAR(64) NOT NULL,
  UNIQUE (event_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE idempotency_keys (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  actor_id BIGINT NOT NULL,
  operation VARCHAR(60) NOT NULL,
  idempotency_key VARCHAR(100) NOT NULL,
  request_hash VARCHAR(64) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'IN_PROGRESS',
  response_json JSON,
  expires_at DATETIME(6) NOT NULL,
  UNIQUE (actor_id, operation, idempotency_key),
  CONSTRAINT ck_idempotency_keys_1 CHECK (status IN ('IN_PROGRESS','COMPLETED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE request_quotas (
  id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
  created_at DATETIME(6) NOT NULL,
  member_id BIGINT NOT NULL,
  quota_date DATE NOT NULL,
  operation VARCHAR(40) NOT NULL,
  used_count INT NOT NULL DEFAULT 0,
  UNIQUE (member_id, quota_date, operation),
  CONSTRAINT ck_request_quotas_1 CHECK (used_count>=0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE consent_events ADD CONSTRAINT fk_consent_events_1 FOREIGN KEY (member_id) REFERENCES members (id);

ALTER TABLE developer_profiles ADD CONSTRAINT fk_developer_profiles_1 FOREIGN KEY (member_id) REFERENCES members (id);

ALTER TABLE profile_skills ADD CONSTRAINT fk_profile_skills_1 FOREIGN KEY (profile_id) REFERENCES developer_profiles (id);

ALTER TABLE profile_skills ADD CONSTRAINT fk_profile_skills_2 FOREIGN KEY (skill_id) REFERENCES skills (id);

ALTER TABLE project_drafts ADD CONSTRAINT fk_project_drafts_1 FOREIGN KEY (owner_id) REFERENCES members (id);

ALTER TABLE postings ADD CONSTRAINT fk_postings_1 FOREIGN KEY (owner_id) REFERENCES members (id);

ALTER TABLE postings ADD CONSTRAINT fk_postings_2 FOREIGN KEY (draft_id) REFERENCES project_drafts (id);

ALTER TABLE postings ADD CONSTRAINT fk_postings_3 FOREIGN KEY (id, current_revision_id) REFERENCES posting_revisions (posting_id, id);

ALTER TABLE posting_revisions ADD CONSTRAINT fk_posting_revisions_1 FOREIGN KEY (posting_id) REFERENCES postings (id);

ALTER TABLE applications ADD CONSTRAINT fk_applications_1 FOREIGN KEY (posting_id) REFERENCES postings (id);

ALTER TABLE applications ADD CONSTRAINT fk_applications_2 FOREIGN KEY (applicant_id) REFERENCES members (id);

ALTER TABLE applications ADD CONSTRAINT fk_applications_3 FOREIGN KEY (id, current_revision_id) REFERENCES application_revisions (application_id, id);

ALTER TABLE application_revisions ADD CONSTRAINT fk_application_revisions_1 FOREIGN KEY (posting_id) REFERENCES postings (id);

ALTER TABLE application_revisions ADD CONSTRAINT fk_application_revisions_2 FOREIGN KEY (posting_id, application_id) REFERENCES applications (posting_id, id);

ALTER TABLE application_revisions ADD CONSTRAINT fk_application_revisions_3 FOREIGN KEY (posting_id, posting_revision_id) REFERENCES posting_revisions (posting_id, id);

ALTER TABLE ai_runs ADD CONSTRAINT fk_ai_runs_1 FOREIGN KEY (requested_by) REFERENCES members (id);

ALTER TABLE ai_runs ADD CONSTRAINT fk_ai_runs_2 FOREIGN KEY (draft_id) REFERENCES project_drafts (id);

ALTER TABLE ai_runs ADD CONSTRAINT fk_ai_runs_3 FOREIGN KEY (posting_revision_id) REFERENCES posting_revisions (id);

ALTER TABLE ai_runs ADD CONSTRAINT fk_ai_runs_4 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE ai_runs ADD CONSTRAINT fk_ai_runs_5 FOREIGN KEY (workspace_id, base_revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE recommendation_candidates ADD CONSTRAINT fk_recommendation_candidates_1 FOREIGN KEY (ai_run_id) REFERENCES ai_runs (id);

ALTER TABLE recommendation_candidates ADD CONSTRAINT fk_recommendation_candidates_2 FOREIGN KEY (member_id) REFERENCES members (id);

ALTER TABLE invitations ADD CONSTRAINT fk_invitations_1 FOREIGN KEY (sender_id) REFERENCES members (id);

ALTER TABLE invitations ADD CONSTRAINT fk_invitations_2 FOREIGN KEY (recipient_id) REFERENCES members (id);

ALTER TABLE invitations ADD CONSTRAINT fk_invitations_3 FOREIGN KEY (posting_id) REFERENCES postings (id);

ALTER TABLE invitations ADD CONSTRAINT fk_invitations_4 FOREIGN KEY (draft_id) REFERENCES project_drafts (id);

ALTER TABLE invitations ADD CONSTRAINT fk_invitations_5 FOREIGN KEY (ai_run_id) REFERENCES ai_runs (id);

ALTER TABLE selection_offers ADD CONSTRAINT fk_selection_offers_1 FOREIGN KEY (posting_id) REFERENCES postings (id);

ALTER TABLE selection_offers ADD CONSTRAINT fk_selection_offers_2 FOREIGN KEY (posting_id, application_id) REFERENCES applications (posting_id, id);

ALTER TABLE selection_offers ADD CONSTRAINT fk_selection_offers_3 FOREIGN KEY (application_id, application_revision_id) REFERENCES application_revisions (application_id, id);

ALTER TABLE selection_offers ADD CONSTRAINT fk_selection_offers_4 FOREIGN KEY (posting_id, posting_revision_id) REFERENCES posting_revisions (posting_id, id);

ALTER TABLE workspaces ADD CONSTRAINT fk_workspaces_1 FOREIGN KEY (source_offer_id) REFERENCES selection_offers (id);

ALTER TABLE workspaces ADD CONSTRAINT fk_workspaces_2 FOREIGN KEY (source_invitation_id) REFERENCES invitations (id);

ALTER TABLE workspaces ADD CONSTRAINT fk_workspaces_3 FOREIGN KEY (id, current_revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE workspaces ADD CONSTRAINT fk_workspaces_4 FOREIGN KEY (id, current_delivery_id) REFERENCES deliveries (workspace_id, id);

ALTER TABLE workspaces ADD CONSTRAINT fk_workspaces_5 FOREIGN KEY (id, closure_proposal_id) REFERENCES proposals (workspace_id, id);

ALTER TABLE workspace_members ADD CONSTRAINT fk_workspace_members_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE workspace_members ADD CONSTRAINT fk_workspace_members_2 FOREIGN KEY (member_id) REFERENCES members (id);

ALTER TABLE agreement_revisions ADD CONSTRAINT fk_agreement_revisions_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE agreement_revisions ADD CONSTRAINT fk_agreement_revisions_2 FOREIGN KEY (workspace_id, base_revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE requirements ADD CONSTRAINT fk_requirements_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE revision_requirements ADD CONSTRAINT fk_revision_requirements_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE revision_requirements ADD CONSTRAINT fk_revision_requirements_2 FOREIGN KEY (workspace_id, revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE revision_requirements ADD CONSTRAINT fk_revision_requirements_3 FOREIGN KEY (workspace_id, requirement_id) REFERENCES requirements (workspace_id, id);

ALTER TABLE acceptance_criteria ADD CONSTRAINT fk_acceptance_criteria_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE acceptance_criteria ADD CONSTRAINT fk_acceptance_criteria_2 FOREIGN KEY (workspace_id, revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE acceptance_criteria ADD CONSTRAINT fk_acceptance_criteria_3 FOREIGN KEY (workspace_id, revision_id, requirement_id) REFERENCES revision_requirements (workspace_id, revision_id, requirement_id);

ALTER TABLE payment_terms ADD CONSTRAINT fk_payment_terms_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE payment_terms ADD CONSTRAINT fk_payment_terms_2 FOREIGN KEY (workspace_id, revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE work_requests ADD CONSTRAINT fk_work_requests_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE work_requests ADD CONSTRAINT fk_work_requests_2 FOREIGN KEY (workspace_id, base_revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE work_requests ADD CONSTRAINT fk_work_requests_3 FOREIGN KEY (requester_id) REFERENCES members (id);

ALTER TABLE work_requests ADD CONSTRAINT fk_work_requests_4 FOREIGN KEY (workspace_id, origin_delivery_id) REFERENCES deliveries (workspace_id, id);

ALTER TABLE work_requests ADD CONSTRAINT fk_work_requests_5 FOREIGN KEY (workspace_id, origin_inspection_id) REFERENCES inspections (workspace_id, id);

ALTER TABLE request_targets ADD CONSTRAINT fk_request_targets_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE request_targets ADD CONSTRAINT fk_request_targets_2 FOREIGN KEY (workspace_id, work_request_id) REFERENCES work_requests (workspace_id, id);

ALTER TABLE request_targets ADD CONSTRAINT fk_request_targets_3 FOREIGN KEY (workspace_id, requirement_id) REFERENCES requirements (workspace_id, id);

ALTER TABLE proposals ADD CONSTRAINT fk_proposals_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE proposals ADD CONSTRAINT fk_proposals_2 FOREIGN KEY (proposer_id) REFERENCES members (id);

ALTER TABLE proposals ADD CONSTRAINT fk_proposals_3 FOREIGN KEY (responder_id) REFERENCES members (id);

ALTER TABLE proposals ADD CONSTRAINT fk_proposals_4 FOREIGN KEY (workspace_id, proposer_id) REFERENCES workspace_members (workspace_id, member_id);

ALTER TABLE proposals ADD CONSTRAINT fk_proposals_5 FOREIGN KEY (workspace_id, responder_id) REFERENCES workspace_members (workspace_id, member_id);

ALTER TABLE proposals ADD CONSTRAINT fk_proposals_6 FOREIGN KEY (workspace_id, candidate_revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE proposals ADD CONSTRAINT fk_proposals_7 FOREIGN KEY (workspace_id, base_revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE proposals ADD CONSTRAINT fk_proposals_8 FOREIGN KEY (workspace_id, work_request_id) REFERENCES work_requests (workspace_id, id);

ALTER TABLE proposals ADD CONSTRAINT fk_proposals_9 FOREIGN KEY (workspace_id, base_delivery_id) REFERENCES deliveries (workspace_id, id);

ALTER TABLE proposal_decisions ADD CONSTRAINT fk_proposal_decisions_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE proposal_decisions ADD CONSTRAINT fk_proposal_decisions_2 FOREIGN KEY (workspace_id, proposal_id) REFERENCES proposals (workspace_id, id);

ALTER TABLE proposal_decisions ADD CONSTRAINT fk_proposal_decisions_3 FOREIGN KEY (actor_id) REFERENCES members (id);

ALTER TABLE proposal_decisions ADD CONSTRAINT fk_proposal_decisions_4 FOREIGN KEY (workspace_id, actor_id) REFERENCES workspace_members (workspace_id, member_id);

ALTER TABLE documents ADD CONSTRAINT fk_documents_1 FOREIGN KEY (owner_id) REFERENCES members (id);

ALTER TABLE documents ADD CONSTRAINT fk_documents_2 FOREIGN KEY (draft_id) REFERENCES project_drafts (id);

ALTER TABLE document_grants ADD CONSTRAINT fk_document_grants_1 FOREIGN KEY (document_id) REFERENCES documents (id);

ALTER TABLE document_grants ADD CONSTRAINT fk_document_grants_2 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE document_grants ADD CONSTRAINT fk_document_grants_3 FOREIGN KEY (granted_by) REFERENCES members (id);

ALTER TABLE revision_documents ADD CONSTRAINT fk_revision_documents_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE revision_documents ADD CONSTRAINT fk_revision_documents_2 FOREIGN KEY (workspace_id, revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE revision_documents ADD CONSTRAINT fk_revision_documents_3 FOREIGN KEY (workspace_id, document_id) REFERENCES document_grants (workspace_id, document_id);

ALTER TABLE document_chunks ADD CONSTRAINT fk_document_chunks_1 FOREIGN KEY (document_id) REFERENCES documents (id);

ALTER TABLE deliveries ADD CONSTRAINT fk_deliveries_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE deliveries ADD CONSTRAINT fk_deliveries_2 FOREIGN KEY (workspace_id, revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE deliveries ADD CONSTRAINT fk_deliveries_3 FOREIGN KEY (submitted_by) REFERENCES members (id);

ALTER TABLE deliveries ADD CONSTRAINT fk_deliveries_4 FOREIGN KEY (workspace_id, previous_delivery_id) REFERENCES deliveries (workspace_id, id);

ALTER TABLE delivery_artifacts ADD CONSTRAINT fk_delivery_artifacts_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE delivery_artifacts ADD CONSTRAINT fk_delivery_artifacts_2 FOREIGN KEY (workspace_id, delivery_id) REFERENCES deliveries (workspace_id, id);

ALTER TABLE delivery_artifacts ADD CONSTRAINT fk_delivery_artifacts_3 FOREIGN KEY (workspace_id, document_id) REFERENCES document_grants (workspace_id, document_id);

ALTER TABLE developer_checks ADD CONSTRAINT fk_developer_checks_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE developer_checks ADD CONSTRAINT fk_developer_checks_2 FOREIGN KEY (workspace_id, revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE developer_checks ADD CONSTRAINT fk_developer_checks_3 FOREIGN KEY (workspace_id, revision_id, delivery_id) REFERENCES deliveries (workspace_id, revision_id, id);

ALTER TABLE developer_checks ADD CONSTRAINT fk_developer_checks_4 FOREIGN KEY (workspace_id, revision_id, criterion_id) REFERENCES acceptance_criteria (workspace_id, revision_id, id);

ALTER TABLE inspections ADD CONSTRAINT fk_inspections_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE inspections ADD CONSTRAINT fk_inspections_2 FOREIGN KEY (workspace_id, revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE inspections ADD CONSTRAINT fk_inspections_3 FOREIGN KEY (workspace_id, revision_id, delivery_id) REFERENCES deliveries (workspace_id, revision_id, id);

ALTER TABLE inspections ADD CONSTRAINT fk_inspections_4 FOREIGN KEY (client_id) REFERENCES members (id);

ALTER TABLE inspection_results ADD CONSTRAINT fk_inspection_results_1 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE inspection_results ADD CONSTRAINT fk_inspection_results_2 FOREIGN KEY (workspace_id, revision_id) REFERENCES agreement_revisions (workspace_id, id);

ALTER TABLE inspection_results ADD CONSTRAINT fk_inspection_results_3 FOREIGN KEY (workspace_id, revision_id, inspection_id) REFERENCES inspections (workspace_id, revision_id, id);

ALTER TABLE inspection_results ADD CONSTRAINT fk_inspection_results_4 FOREIGN KEY (workspace_id, revision_id, criterion_id) REFERENCES acceptance_criteria (workspace_id, revision_id, id);

ALTER TABLE inspection_results ADD CONSTRAINT fk_inspection_results_5 FOREIGN KEY (observed_by) REFERENCES members (id);

ALTER TABLE messages ADD CONSTRAINT fk_messages_1 FOREIGN KEY (author_id) REFERENCES members (id);

ALTER TABLE messages ADD CONSTRAINT fk_messages_2 FOREIGN KEY (application_id) REFERENCES applications (id);

ALTER TABLE messages ADD CONSTRAINT fk_messages_3 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE messages ADD CONSTRAINT fk_messages_4 FOREIGN KEY (workspace_id, work_request_id) REFERENCES work_requests (workspace_id, id);

ALTER TABLE notifications ADD CONSTRAINT fk_notifications_1 FOREIGN KEY (recipient_id) REFERENCES members (id);

ALTER TABLE reports ADD CONSTRAINT fk_reports_1 FOREIGN KEY (reporter_id) REFERENCES members (id);

ALTER TABLE admin_actions ADD CONSTRAINT fk_admin_actions_1 FOREIGN KEY (admin_id) REFERENCES members (id);

ALTER TABLE admin_actions ADD CONSTRAINT fk_admin_actions_2 FOREIGN KEY (report_id) REFERENCES reports (id);

ALTER TABLE audit_events ADD CONSTRAINT fk_audit_events_1 FOREIGN KEY (actor_id) REFERENCES members (id);

ALTER TABLE audit_events ADD CONSTRAINT fk_audit_events_2 FOREIGN KEY (workspace_id) REFERENCES workspaces (id);

ALTER TABLE idempotency_keys ADD CONSTRAINT fk_idempotency_keys_1 FOREIGN KEY (actor_id) REFERENCES members (id);

ALTER TABLE request_quotas ADD CONSTRAINT fk_request_quotas_1 FOREIGN KEY (member_id) REFERENCES members (id);
CREATE INDEX ix_members_1 ON members (status, account_type);
CREATE INDEX ix_developer_profiles_1 ON developer_profiles (matching_opt_in, available_for_new_work, is_restricted);
CREATE INDEX ix_postings_1 ON postings (status, is_restricted, recruit_deadline);
CREATE INDEX ix_postings_2 ON postings (owner_id, created_at);
CREATE INDEX ix_posting_revisions_1 ON posting_revisions (service_type, development_type, budget_max);
CREATE INDEX ix_applications_1 ON applications (posting_id, status);
CREATE INDEX ix_applications_2 ON applications (applicant_id, status);
CREATE INDEX ix_selection_offers_1 ON selection_offers (status, expires_at);
CREATE INDEX ix_invitations_1 ON invitations (recipient_id, status, expires_at);
CREATE INDEX ix_invitations_2 ON invitations (sender_id, created_at);
CREATE INDEX ix_workspaces_1 ON workspaces (phase, created_at);
CREATE INDEX ix_workspace_members_1 ON workspace_members (member_id, archived_at);
CREATE INDEX ix_proposals_1 ON proposals (workspace_id, status, kind);
CREATE INDEX ix_proposals_2 ON proposals (responder_id, status, expires_at);
CREATE INDEX ix_work_requests_1 ON work_requests (workspace_id, status, kind);
CREATE INDEX ix_deliveries_1 ON deliveries (workspace_id, submitted_at);
CREATE INDEX ix_inspection_results_1 ON inspection_results (inspection_id, criterion_id, sequence_no);
CREATE INDEX ix_ai_runs_1 ON ai_runs (workspace_id, kind, status);
CREATE INDEX ix_ai_runs_2 ON ai_runs (requested_by, created_at);
CREATE INDEX ix_notifications_1 ON notifications (recipient_id, read_at, created_at);
CREATE INDEX ix_audit_events_1 ON audit_events (workspace_id, created_at);
CREATE INDEX ix_reports_1 ON reports (status, created_at);
CREATE INDEX ix_documents_1 ON documents (owner_id, created_at);

-- DESIGN v3, NOT APPLIED. Additive reference catalog, five new tables.
-- Runtime stays at core41 until implementation, review, migration and tests.
-- No DROP/ALTER/seed/real import is performed by delivering this file.
CREATE TABLE reference_sources (
 id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
 source_name VARCHAR(255) NOT NULL,
 authority_name VARCHAR(255),
 source_url VARCHAR(2048) NOT NULL,
 access_type VARCHAR(32) NOT NULL,
 review_note TEXT,
 created_at DATETIME(6) NOT NULL,
 updated_at DATETIME(6) NOT NULL,
 CONSTRAINT ck_ref_source_access CHECK (access_type IN ('PUBLIC','PROVIDED','RESTRICTED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE reference_documents (
 id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
 source_id BIGINT NOT NULL,
 original_filename VARCHAR(512) NOT NULL,
 source_url VARCHAR(2048) NOT NULL,
 sha256 CHAR(64) NOT NULL,
 retrieved_at DATETIME(6) NOT NULL,
 origin_status VARCHAR(32) NOT NULL,
 rights_status VARCHAR(32) NOT NULL DEFAULT 'REVIEW_REQUIRED',
 rights_evidence TEXT,
 rights_reviewed_at DATETIME(6),
 local_storage_key VARCHAR(512) NOT NULL,
 created_at DATETIME(6) NOT NULL,
 UNIQUE KEY uq_ref_doc_sha (sha256),
 CONSTRAINT fk_ref_doc_source FOREIGN KEY (source_id) REFERENCES reference_sources(id),
 CONSTRAINT ck_ref_doc_origin CHECK (origin_status IN ('REAL_OFFICIAL','ORIGIN_UNVERIFIED','ILLUSTRATION')),
 CONSTRAINT ck_ref_doc_rights CHECK (rights_status IN ('REVIEW_REQUIRED','METADATA_ONLY','REUSE_ALLOWED','PROHIBITED')),
 CONSTRAINT ck_ref_doc_rights_proof CHECK (rights_status NOT IN ('METADATA_ONLY','REUSE_ALLOWED') OR (rights_evidence IS NOT NULL AND rights_reviewed_at IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE reference_import_batches (
 id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
 source_id BIGINT NOT NULL,
 input_document_id BIGINT NOT NULL,
 mapping_version VARCHAR(64) NOT NULL,
 status VARCHAR(32) NOT NULL DEFAULT 'PLANNED',
 source_row_count INT,
 accepted_count INT,
 rejected_count INT,
 duplicate_count INT,
 pending_count INT,
 report_storage_key VARCHAR(512),
 started_at DATETIME(6),
 finished_at DATETIME(6),
 UNIQUE KEY uq_ref_import_input (input_document_id,mapping_version),
 CONSTRAINT fk_ref_batch_source FOREIGN KEY (source_id) REFERENCES reference_sources(id),
 CONSTRAINT fk_ref_batch_doc FOREIGN KEY (input_document_id) REFERENCES reference_documents(id),
 CONSTRAINT ck_ref_batch_status CHECK (status IN ('PLANNED','RUNNING','SUCCEEDED','FAILED')),
 CONSTRAINT ck_ref_batch_counts CHECK ((source_row_count IS NULL OR source_row_count>=0) AND (accepted_count IS NULL OR accepted_count>=0) AND (rejected_count IS NULL OR rejected_count>=0) AND (duplicate_count IS NULL OR duplicate_count>=0) AND (pending_count IS NULL OR pending_count>=0)),
 CONSTRAINT ck_ref_batch_reconcile CHECK (status<>'SUCCEEDED' OR (source_row_count IS NOT NULL AND accepted_count IS NOT NULL AND rejected_count IS NOT NULL AND duplicate_count IS NOT NULL AND pending_count IS NOT NULL AND source_row_count=accepted_count+rejected_count+duplicate_count+pending_count AND finished_at IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE reference_projects (
 id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
 source_id BIGINT NOT NULL,
 import_batch_id BIGINT NOT NULL,
 external_key VARCHAR(255) NOT NULL,
 key_method VARCHAR(32) NOT NULL,
 title VARCHAR(512) NOT NULL,
 agency_name VARCHAR(255),
 source_notice_no VARCHAR(128),
 budget_amount BIGINT,
 tax_treatment VARCHAR(32) NOT NULL DEFAULT 'UNKNOWN',
 period_days INT,
 period_start_basis VARCHAR(32) NOT NULL DEFAULT 'UNKNOWN',
 actual_start_date DATE,
 actual_end_date DATE,
 verification_status VARCHAR(32) NOT NULL DEFAULT 'UNVERIFIED',
 publish_status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
 projection_sha256 CHAR(64) NOT NULL,
 created_at DATETIME(6) NOT NULL,
 updated_at DATETIME(6) NOT NULL,
 UNIQUE KEY uq_ref_project_identity (source_id,external_key),
 CONSTRAINT fk_ref_project_source FOREIGN KEY (source_id) REFERENCES reference_sources(id),
 CONSTRAINT fk_ref_project_batch FOREIGN KEY (import_batch_id) REFERENCES reference_import_batches(id),
 CONSTRAINT ck_ref_project_key CHECK (key_method IN ('OFFICIAL_ID','FILE_ROW_LOCATOR')),
 CONSTRAINT ck_ref_project_money CHECK (budget_amount IS NULL OR budget_amount>=0),
 CONSTRAINT ck_ref_project_tax CHECK (tax_treatment IN ('INCLUDED','EXCLUDED','UNKNOWN')),
 CONSTRAINT ck_ref_project_period CHECK (period_days IS NULL OR period_days>0),
 CONSTRAINT ck_ref_project_basis CHECK (period_start_basis IN ('CONTRACT_DATE','START_NOTICE','FIXED_DATE','UNKNOWN')),
 CONSTRAINT ck_ref_project_dates CHECK (actual_start_date IS NULL OR actual_end_date IS NULL OR actual_end_date>=actual_start_date),
 CONSTRAINT ck_ref_project_verify CHECK (verification_status IN ('UNVERIFIED','VERIFIED','REJECTED')),
 CONSTRAINT ck_ref_project_publish CHECK (publish_status IN ('DRAFT','APPROVED','HIDDEN')),
 CONSTRAINT ck_ref_project_approval CHECK (publish_status<>'APPROVED' OR verification_status='VERIFIED')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE reference_evidence_links (
 id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
 reference_project_id BIGINT NOT NULL,
 document_id BIGINT NOT NULL,
 locator VARCHAR(1024) NOT NULL,
 link_confidence VARCHAR(32) NOT NULL,
 approved_fields_json JSON NOT NULL,
 rights_scope_note TEXT,
 reviewed_at DATETIME(6),
 created_at DATETIME(6) NOT NULL,
 CONSTRAINT fk_ref_evidence_project FOREIGN KEY (reference_project_id) REFERENCES reference_projects(id),
 CONSTRAINT fk_ref_evidence_doc FOREIGN KEY (document_id) REFERENCES reference_documents(id),
 CONSTRAINT ck_ref_evidence_confidence CHECK (link_confidence IN ('DIRECT_ID','CORROBORATED','REVIEW_REQUIRED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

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
