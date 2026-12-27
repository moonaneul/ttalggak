-- Apply after 01,03..09 to a reviewed schema; never auto-applied at startup.
-- Additive change: original snapshots and party relationships stay immutable.
ALTER TABLE postings ADD COLUMN deleted_at DATETIME(6) NULL;
CREATE INDEX ix_postings_deleted ON postings (owner_id, deleted_at, id);

CREATE TABLE auth_token_sessions (
 id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
 member_id BIGINT NOT NULL,
 auth_version BIGINT NOT NULL,
 account_type VARCHAR(32) NOT NULL,
 created_at DATETIME(6) NOT NULL,
 expires_at DATETIME(6) NOT NULL,
 revoked_at DATETIME(6),
 CONSTRAINT fk_token_session_member FOREIGN KEY (member_id) REFERENCES members(id),
 INDEX ix_token_session_member (member_id, expires_at)
) ENGINE=InnoDB;
CREATE TABLE auth_refresh_credentials (
 token_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
 session_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
 created_at DATETIME(6) NOT NULL,
 consumed_at DATETIME(6),
 CONSTRAINT fk_refresh_session FOREIGN KEY (session_id) REFERENCES auth_token_sessions(id) ON DELETE CASCADE,
 INDEX ix_refresh_session (session_id)
) ENGINE=InnoDB;
CREATE TABLE member_withdrawal_requests (
 member_id BIGINT PRIMARY KEY,
 requested_at DATETIME(6) NOT NULL,
 completed_at DATETIME(6),
 CONSTRAINT fk_withdrawal_member FOREIGN KEY (member_id) REFERENCES members(id)
) ENGINE=InnoDB;
-- A review queue is NOT a legal retention basis or an approved retention period.
-- Immutable trade/AI snapshots require the existing 48-policy source before purge.
CREATE TABLE privacy_retention_reviews (
 member_id BIGINT PRIMARY KEY,
 created_at DATETIME(6) NOT NULL,
 reason VARCHAR(80) NOT NULL,
 reviewed_at DATETIME(6),
 CONSTRAINT fk_privacy_review_member FOREIGN KEY (member_id) REFERENCES members(id)
) ENGINE=InnoDB;
