-- Migration 001: course and curriculum tables for the K13 course import.
-- Additive only: creates new tables and does not modify existing ones.
-- Safe to run more than once (CREATE TABLE IF NOT EXISTS).
-- Tables are created in foreign-key order: each table only references tables created before it.

-- Each course is stored once, even when it appears in several majors.
CREATE TABLE IF NOT EXISTS `Course` (
  `course_code`       VARCHAR(10)      NOT NULL,
  `course_name`       VARCHAR(255)     NOT NULL,
  `credits`           TINYINT UNSIGNED NOT NULL,
  `ielts_requirement` VARCHAR(20)      NULL,
  PRIMARY KEY (`course_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- One curriculum = one major + one cohort (e.g. Software Engineering K13).
CREATE TABLE IF NOT EXISTS `Curriculum` (
  `curriculum_id` INT               NOT NULL AUTO_INCREMENT,
  `major_id`      INT               NOT NULL,
  `cohort`        VARCHAR(10)       NOT NULL,
  `total_credits` SMALLINT UNSIGNED NOT NULL,
  PRIMARY KEY (`curriculum_id`),
  UNIQUE KEY `uq_curriculum_major_cohort` (`major_id`, `cohort`),
  CONSTRAINT `fk_curriculum_major`
    FOREIGN KEY (`major_id`) REFERENCES `Major` (`major_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- A uniform group of courses: all required or all elective.
-- min_credits is NULL for required groups.
CREATE TABLE IF NOT EXISTS `CurriculumGroup` (
  `group_id`      INT               NOT NULL AUTO_INCREMENT,
  `curriculum_id` INT               NOT NULL,
  `block`         VARCHAR(100)      NOT NULL,
  `group_name`    VARCHAR(100)      NOT NULL,
  `is_elective`   BOOLEAN           NOT NULL,
  `min_credits`   SMALLINT UNSIGNED NULL,
  `display_order` SMALLINT UNSIGNED NOT NULL,
  `rule_note`     VARCHAR(255)      NULL,
  PRIMARY KEY (`group_id`),
  UNIQUE KEY `uq_curriculumgroup_natural`
    (`curriculum_id`, `block`, `group_name`, `is_elective`),
  CONSTRAINT `fk_curriculumgroup_curriculum`
    FOREIGN KEY (`curriculum_id`) REFERENCES `Curriculum` (`curriculum_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Associative table: which courses belong to which group.
CREATE TABLE IF NOT EXISTS `CurriculumCourse` (
  `group_id`      INT               NOT NULL,
  `course_code`   VARCHAR(10)       NOT NULL,
  `display_order` SMALLINT UNSIGNED NOT NULL,
  PRIMARY KEY (`group_id`, `course_code`),
  KEY `idx_curriculumcourse_course` (`course_code`),
  CONSTRAINT `fk_curriculumcourse_group`
    FOREIGN KEY (`group_id`) REFERENCES `CurriculumGroup` (`group_id`)
    ON DELETE CASCADE,
  CONSTRAINT `fk_curriculumcourse_course`
    FOREIGN KEY (`course_code`) REFERENCES `Course` (`course_code`)
    ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- One row per prerequisite relationship.
-- option_group: rows with the same number are alternatives (OR); different numbers must all be met (AND).
-- kind: PREREQUISITE, or PRIOR_STUDY for "(HT)" in the source file.
-- Both foreign keys use the default RESTRICT: MySQL forbids ON DELETE/ON UPDATE actions
-- on columns that are used in a CHECK constraint, and chk_courseprerequisite_not_self uses both columns.
CREATE TABLE IF NOT EXISTS `CoursePrerequisite` (
  `course_code`   VARCHAR(10)      NOT NULL,
  `required_code` VARCHAR(10)      NOT NULL,
  `option_group`  TINYINT UNSIGNED NOT NULL,
  `kind`          VARCHAR(20)      NOT NULL DEFAULT 'PREREQUISITE',
  PRIMARY KEY (`course_code`, `required_code`),
  KEY `idx_courseprerequisite_required` (`required_code`),
  CONSTRAINT `fk_courseprerequisite_course`
    FOREIGN KEY (`course_code`) REFERENCES `Course` (`course_code`),
  CONSTRAINT `fk_courseprerequisite_required`
    FOREIGN KEY (`required_code`) REFERENCES `Course` (`course_code`),
  CONSTRAINT `chk_courseprerequisite_not_self`
    CHECK (`course_code` <> `required_code`),
  CONSTRAINT `chk_courseprerequisite_kind`
    CHECK (`kind` IN ('PREREQUISITE', 'PRIOR_STUDY'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
