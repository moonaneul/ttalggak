USE ddalkkak_precedent_review;
CREATE TABLE IF NOT EXISTS precedent_excerpt (
  case_id VARCHAR(32) NOT NULL,
  report_sha256 CHAR(64) NOT NULL,
  review_sha256 CHAR(64) NOT NULL,
  source_url VARCHAR(255) NOT NULL,
  locator VARCHAR(120) NOT NULL,
  excerpt VARCHAR(300) NOT NULL,
  excerpt_sha256 CHAR(64) NOT NULL,
  privacy_review VARCHAR(500) NOT NULL,
  applicability VARCHAR(500) NOT NULL,
  later_decisions JSON NOT NULL,
  imported_utc DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
  allow_rag BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (case_id, report_sha256, review_sha256),
  FOREIGN KEY (case_id, report_sha256)
    REFERENCES precedent_observation (case_id, report_sha256),
  CHECK (allow_rag = FALSE AND CHAR_LENGTH(excerpt) > 0),
  CHECK (SHA2(excerpt, 256) = excerpt_sha256),
  CHECK (JSON_TYPE(later_decisions) = 'ARRAY' AND JSON_LENGTH(later_decisions) > 0)
) ENGINE=InnoDB;
