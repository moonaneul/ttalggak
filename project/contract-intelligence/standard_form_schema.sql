-- Only inventory and comparison metadata, independent of retrievable fragments.
USE ddalkkak_legal;
CREATE TABLE IF NOT EXISTS standard_form_audit (
  audit_sha256 CHAR(64) NOT NULL,
  ordinal_no TINYINT UNSIGNED NOT NULL,
  form_name VARCHAR(120) NOT NULL,
  source_url VARCHAR(255) NOT NULL,
  checked_utc DATETIME(6) NOT NULL,
  local_sha256 CHAR(64) NOT NULL,
  association_sha256 CHAR(64) NOT NULL,
  ministry_hwp_sha256 CHAR(64) NOT NULL,
  ministry_hwpx_sha256 CHAR(64) NOT NULL,
  comparison JSON NOT NULL,
  rights_code VARCHAR(40) NOT NULL,
  latest_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
  allow_rag BOOLEAN NOT NULL DEFAULT FALSE,
  allow_training BOOLEAN NOT NULL DEFAULT FALSE,
  allow_rewrite BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (audit_sha256, ordinal_no),
  UNIQUE KEY form_in_audit (audit_sha256, form_name),
  CHECK (ordinal_no BETWEEN 1 AND 6),
  CHECK (rights_code='KOGL_4_NO_AI_TRAINING'),
  CHECK (latest_confirmed=0 AND allow_rag=0 AND allow_training=0 AND allow_rewrite=0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;
