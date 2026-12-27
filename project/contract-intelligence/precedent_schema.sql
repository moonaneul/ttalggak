-- Isolated review metadata only. No link to contract or statute retrieval.
CREATE DATABASE IF NOT EXISTS ddalkkak_precedent_review
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin;
USE ddalkkak_precedent_review;

CREATE TABLE IF NOT EXISTS precedent_observation (
  case_id VARCHAR(32) NOT NULL,
  case_no VARCHAR(40) NOT NULL,
  court VARCHAR(32) NOT NULL,
  decided_on DATE NOT NULL,
  review_scope VARCHAR(64) NOT NULL,
  source_url VARCHAR(255) NOT NULL,
  body_sha256 CHAR(64) NOT NULL,
  body_chars INT UNSIGNED NOT NULL,
  checked_at_utc DATETIME(6) NOT NULL,
  report_sha256 CHAR(64) NOT NULL,
  raw_xml_sha256 CHAR(64) NULL COMMENT 'Unknown for the initial metadata-only report',
  allow_rag BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (case_id, report_sha256),
  UNIQUE KEY case_in_report (case_no, report_sha256),
  CHECK (court = '대법원' AND allow_rag = FALSE AND body_chars > 0),
  CHECK (body_sha256 REGEXP '^[0-9a-f]{64}$' AND report_sha256 REGEXP '^[0-9a-f]{64}$'),
  CHECK (raw_xml_sha256 IS NULL OR raw_xml_sha256 REGEXP '^[0-9a-f]{64}$')
) ENGINE=InnoDB;
