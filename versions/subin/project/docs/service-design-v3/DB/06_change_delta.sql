-- Append-only contract revisions remain protected by the existing immutability triggers.
-- Version only mutable work-request text/targets; historical rows receive an initial version.
ALTER TABLE work_requests ADD row_version BIGINT NOT NULL DEFAULT 1;
ALTER TABLE ai_runs ADD work_request_id BIGINT NULL,
 ADD CONSTRAINT fk_change_ai_request FOREIGN KEY(workspace_id,work_request_id) REFERENCES work_requests(workspace_id,id);
