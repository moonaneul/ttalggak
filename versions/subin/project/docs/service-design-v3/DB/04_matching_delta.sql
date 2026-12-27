-- 04B additive migration, once after 01_schema_mysql84.sql and 03_immutability.sql.
-- No new tables; existing records remain valid and retain their legacy provenance.
ALTER TABLE invitations
 ADD posting_revision_id BIGINT NULL,
 ADD message VARCHAR(4000) NOT NULL DEFAULT '',
 ADD response_hours INT NOT NULL DEFAULT 48,
 ADD row_version BIGINT NOT NULL DEFAULT 1,
 ADD CONSTRAINT fk_matching_invitation_revision FOREIGN KEY(posting_id,posting_revision_id) REFERENCES posting_revisions(posting_id,id),
 ADD CONSTRAINT ck_matching_response_hours CHECK(response_hours BETWEEN 1 AND 8760);
ALTER TABLE applications
 ADD source_invitation_id BIGINT NULL,
 ADD entry_route VARCHAR(40) NOT NULL DEFAULT 'DIRECT_APPLICATION',
 ADD UNIQUE uq_matching_source_invitation(source_invitation_id),
 ADD CONSTRAINT fk_matching_application_invitation FOREIGN KEY(source_invitation_id) REFERENCES invitations(id),
 ADD CONSTRAINT ck_matching_application_route CHECK(entry_route IN ('DIRECT_APPLICATION','AI_RECOMMENDATION_INVITE','DIRECT_INVITE'));
