-- Independent legal knowledge schema; never changes the transactional app DB.
-- MySQL 8.x. Apply on an isolated, explicitly authorized database instance.
CREATE DATABASE IF NOT EXISTS ddalkkak_legal
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE ddalkkak_legal;

CREATE TABLE IF NOT EXISTS legal_document (
  document_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  provider VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  kind ENUM('STATUTE','DECREE') NOT NULL,
  provider_document_id VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  UNIQUE KEY uk_document (provider, provider_document_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS legal_version (
  version_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  document_id BIGINT UNSIGNED NOT NULL,
  master_seq VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  effective_on DATE NOT NULL,
  promulgated_on DATE NULL,
  law_name VARCHAR(255) NOT NULL,
  revision_kind VARCHAR(64) NULL,
  content_sha256 CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uk_version (document_id, master_seq, effective_on),
  CONSTRAINT fk_version_document FOREIGN KEY (document_id) REFERENCES legal_document(document_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS legal_source_observation (
  observation_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  version_id BIGINT UNSIGNED NOT NULL,
  raw_sha256 CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  raw_xml LONGBLOB NOT NULL,
  source_url VARCHAR(1000) NOT NULL COMMENT 'official source URI, without OC',
  fetched_at_utc DATETIME(6) NOT NULL,
  UNIQUE KEY uk_observation (version_id, raw_sha256),
  CONSTRAINT fk_obs_version FOREIGN KEY (version_id) REFERENCES legal_version(version_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS legal_fragment (
  fragment_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  version_id BIGINT UNSIGNED NOT NULL,
  locator VARCHAR(120) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  parent_locator VARCHAR(120) CHARACTER SET ascii COLLATE ascii_bin NULL,
  node_kind ENUM('ARTICLE','PARAGRAPH','ITEM','SUBITEM') NOT NULL,
  article_no INT UNSIGNED NOT NULL,
  article_branch INT UNSIGNED NOT NULL DEFAULT 0,
  article_effective_on DATE NULL,
  ordinal_in_parent INT UNSIGNED NOT NULL,
  official_label VARCHAR(100) NOT NULL COMMENT 'blank if the publisher supplied no label',
  article_title VARCHAR(500) NOT NULL,
  original_text LONGTEXT NOT NULL,
  fragment_sha256 CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  UNIQUE KEY uk_fragment (version_id, locator),
  KEY ix_article (version_id, article_no, article_branch),
  CONSTRAINT fk_fragment_version FOREIGN KEY (version_id) REFERENCES legal_version(version_id),
  CONSTRAINT fk_fragment_parent FOREIGN KEY (version_id, parent_locator) REFERENCES legal_fragment(version_id, locator)
) ENGINE=InnoDB;

-- A snapshot pins the exact current versions observed on a verified date.
-- Sampled historical versions are NOT automatically treated as complete history.
CREATE TABLE IF NOT EXISTS legal_snapshot (
  snapshot_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  snapshot_sha256 CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
  plan_sha256 CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  as_of_kst DATE NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS legal_snapshot_version (
  snapshot_id BIGINT UNSIGNED NOT NULL,
  document_id BIGINT UNSIGNED NOT NULL,
  version_id BIGINT UNSIGNED NOT NULL,
  PRIMARY KEY (snapshot_id, document_id),
  CONSTRAINT fk_sv_snapshot FOREIGN KEY (snapshot_id) REFERENCES legal_snapshot(snapshot_id),
  CONSTRAINT fk_sv_doc FOREIGN KEY (document_id) REFERENCES legal_document(document_id),
  CONSTRAINT fk_sv_version FOREIGN KEY (version_id) REFERENCES legal_version(version_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS legal_import_batch (
  batch_sha256 CHAR(64) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
  snapshot_id BIGINT UNSIGNED NOT NULL,
  version_count INT UNSIGNED NOT NULL,
  fragment_count INT UNSIGNED NOT NULL,
  imported_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_batch_snapshot FOREIGN KEY (snapshot_id) REFERENCES legal_snapshot(snapshot_id)
) ENGINE=InnoDB;
