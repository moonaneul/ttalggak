-- Apply to the v3 application schema before enabling social authentication.
ALTER TABLE members MODIFY password_hash VARCHAR(255) NULL;

CREATE TABLE IF NOT EXISTS member_social_accounts (
  provider VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  provider_user_id VARBINARY(255) NOT NULL,
  member_id BIGINT NOT NULL,
  created_at DATETIME(6) NOT NULL,
  PRIMARY KEY (provider, provider_user_id),
  UNIQUE KEY uq_member_social_provider (member_id, provider),
  CONSTRAINT fk_member_social_member FOREIGN KEY (member_id) REFERENCES members(id)
) ENGINE=InnoDB;
