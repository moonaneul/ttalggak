-- Preserve historical requests/jobs as unbound; new correction requests bind the exact observation.
ALTER TABLE inspection_results ADD UNIQUE uq_delivery_observation_basis(workspace_id,revision_id,inspection_id,criterion_id,sequence_no);
ALTER TABLE work_requests ADD origin_criterion_id BIGINT NULL, ADD origin_observed_sequence INT NULL,
 ADD CONSTRAINT fk_delivery_correction_observation FOREIGN KEY(workspace_id,base_revision_id,origin_inspection_id,origin_criterion_id,origin_observed_sequence) REFERENCES inspection_results(workspace_id,revision_id,inspection_id,criterion_id,sequence_no);
ALTER TABLE ai_runs ADD inspection_id BIGINT NULL,
 ADD CONSTRAINT fk_review_guide_inspection FOREIGN KEY(workspace_id,base_revision_id,inspection_id) REFERENCES inspections(workspace_id,revision_id,id);
DELIMITER $$
CREATE TRIGGER v4_delivery_basis_immutable BEFORE UPDATE ON deliveries FOR EACH ROW BEGIN
 IF OLD.status='SUBMITTED' AND NOT(NEW.basis_hash <=> OLD.basis_hash) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='IMMUTABLE_SUBMITTED_DELIVERY_HASH'; END IF;
END$$
DELIMITER ;
