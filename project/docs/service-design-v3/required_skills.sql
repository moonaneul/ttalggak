-- Team-maintained skill vocabulary; neither collected client records nor synthetic profiles.
-- Run manually in an empty test database first. Existing names are preserved on code conflicts.
INSERT INTO skills(created_at,code,name) VALUES
(UTC_TIMESTAMP(6),'JAVA','Java'),
(UTC_TIMESTAMP(6),'SPRING_BOOT','Spring Boot'),
(UTC_TIMESTAMP(6),'MYSQL','MySQL'),
(UTC_TIMESTAMP(6),'VUE','Vue'),
(UTC_TIMESTAMP(6),'REACT','React'),
(UTC_TIMESTAMP(6),'JAVASCRIPT','JavaScript'),
(UTC_TIMESTAMP(6),'TYPESCRIPT','TypeScript'),
(UTC_TIMESTAMP(6),'HTML','HTML'),
(UTC_TIMESTAMP(6),'CSS','CSS'),
(UTC_TIMESTAMP(6),'PYTHON','Python'),
(UTC_TIMESTAMP(6),'FASTAPI','FastAPI'),
(UTC_TIMESTAMP(6),'POSTGRESQL','PostgreSQL')
ON DUPLICATE KEY UPDATE name=skills.name;
