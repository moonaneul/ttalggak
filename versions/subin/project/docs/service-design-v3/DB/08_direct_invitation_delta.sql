-- Additive immutable invitation scope: no public posting or application is manufactured.
CREATE TABLE direct_invitation_bases (
 invitation_id BIGINT NOT NULL PRIMARY KEY,
 draft_version BIGINT NOT NULL,
 snapshot_json JSON NOT NULL,
 snapshot_hash CHAR(64) NOT NULL,
 CONSTRAINT fk_direct_invitation_basis FOREIGN KEY(invitation_id) REFERENCES invitations(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
DELIMITER $$
CREATE TRIGGER direct_basis_no_update BEFORE UPDATE ON direct_invitation_bases FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='immutable direct invitation snapshot'; END$$
CREATE TRIGGER direct_basis_no_delete BEFORE DELETE ON direct_invitation_bases FOR EACH ROW BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='immutable direct invitation snapshot'; END$$
DELIMITER ;
