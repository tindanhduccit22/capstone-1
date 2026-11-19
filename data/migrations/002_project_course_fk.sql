-- Migration 002: link Project.project_code to Course.course_code.
-- Requires migration 001 and a completed course import (pipeline/import_courses.py):
-- every project code must already exist in Course, otherwise the foreign key cannot be added.
-- Safe to run more than once: the constraint is added only when it does not exist yet.
-- Both columns are VARCHAR(10) with utf8mb4_0900_ai_ci, and project_code already has a UNIQUE index,
-- which satisfies MySQL's type and index requirements for a foreign key.

-- Step 1 (check): project codes missing from Course. This must return no rows.
SELECT p.`project_code`, p.`project_name`
FROM `Project` p
LEFT JOIN `Course` c ON c.`course_code` = p.`project_code`
WHERE c.`course_code` IS NULL;

-- Step 2: add the foreign key if it is not there yet.
-- MySQL has no "ADD CONSTRAINT IF NOT EXISTS", so the statement is chosen at run time.
-- Default RESTRICT: a course that has a project cannot be deleted or have its code changed.
SET @fk_exists = (
  SELECT COUNT(*)
  FROM information_schema.TABLE_CONSTRAINTS
  WHERE CONSTRAINT_SCHEMA = DATABASE()
    AND TABLE_NAME = 'Project'
    AND CONSTRAINT_NAME = 'fk_project_course'
    AND CONSTRAINT_TYPE = 'FOREIGN KEY'
);

SET @migration_sql = IF(
  @fk_exists = 0,
  'ALTER TABLE `Project` ADD CONSTRAINT `fk_project_course` FOREIGN KEY (`project_code`) REFERENCES `Course` (`course_code`)',
  'SELECT ''fk_project_course already exists'' AS info'
);

PREPARE migration_stmt FROM @migration_sql;
EXECUTE migration_stmt;
DEALLOCATE PREPARE migration_stmt;
