-- 05A additive: bind each condition question to the immutable proposal it actually reviewed.
-- Existing unbound history stays NULL and is never silently treated as current.
ALTER TABLE clarification_threads
 ADD application_revision_id BIGINT NULL,
 ADD source_ai_run_id BIGINT NULL,
 ADD CONSTRAINT fk_review_thread_application_revision FOREIGN KEY(posting_id,posting_revision_id,application_revision_id) REFERENCES application_revisions(posting_id,posting_revision_id,id),
 ADD CONSTRAINT fk_review_thread_ai_run FOREIGN KEY(source_ai_run_id) REFERENCES ai_runs(id);
