"""Import K13 courses, curriculum groups and prerequisites from the CIT audit workbook.

Only the agreed ranges of the workbook are read:
  - sheet "PM"   A1:E148 -> Software Engineering (major_id 1)
  - sheet "MMT" A1:E130 -> Data communications and Computer Networks (major_id 2)
Hidden sheets, hidden columns and rows outside these ranges are out of scope.

Before loading:
  1. Run data/migrations/001_course_tables.sql.
  2. Create the two K13 rows in Curriculum (one per major_id above).

Usage:
  python pipeline/import_courses.py WORKBOOK --dry-run [--out-dir DIR]
  python pipeline/import_courses.py WORKBOOK [--out-dir DIR]

--dry-run parses and validates the workbook and writes preview CSV files
without connecting to the database. A real run writes the same preview files,
then loads everything in a single transaction: any error rolls back all writes.

Load semantics (safe to rerun):
  - Course and CurriculumGroup rows are upserted on their keys.
  - CurriculumCourse rows of the imported curricula and CoursePrerequisite rows
    of the imported courses are replaced, so the database mirrors the workbook.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

COHORT = "K13"
# Team decision (2026-11-19): "(HT)" (prior study) is treated as a normal prerequisite,
# so every row gets this kind. The column still accepts PRIOR_STUDY for future use.
PREREQUISITE = "PREREQUISITE"

# Column lengths from data/migrations/001_course_tables.sql.
COURSE_NAME_MAX = 255
NAME_MAX = 100  # CurriculumGroup.block and CurriculumGroup.group_name
RULE_NOTE_MAX = 255


@dataclass(frozen=True)
class SheetSpec:
    sheet_name: str  # matched after stripping spaces: the real tab is "MMT "
    last_row: int
    major_id: int


SHEETS = (
    SheetSpec(sheet_name="PM", last_row=148, major_id=1),
    SheetSpec(sheet_name="MMT", last_row=130, major_id=2),
)

COURSE_CODE_RE = re.compile(r"[A-Z]{2,5}(?:-[A-Z])?\s?\d{3}")
BLOCK_RE = re.compile(r"^(GENERAL EDUCATION PROGRAM|ADVANCED PROGRAM)\b", re.IGNORECASE)
SUBGROUP_RE = re.compile(r"^Group\s+\d+\b", re.IGNORECASE)
MIN_CREDITS_RE = re.compile(r"at least\s+(\d+)\s+credits", re.IGNORECASE)
PRIOR_STUDY_MARK_RE = re.compile(r"\(\s*HT\s*\)", re.IGNORECASE)


class WorkbookError(ValueError):
    """The workbook does not match the expected layout or contains invalid data."""


@dataclass
class Course:
    course_code: str
    course_name: str
    credits: int
    ielts_requirement: str | None
    source: str


@dataclass(frozen=True)
class Prerequisite:
    course_code: str
    required_code: str
    option_group: int  # same number = alternatives (OR); different numbers = all required (AND)
    kind: str


@dataclass
class Group:
    major_id: int
    block: str
    group_name: str
    is_elective: bool
    min_credits: int | None
    rule_note: str | None
    source: str
    course_codes: list[str] = field(default_factory=list)
    has_starred_course: bool = False
    display_order: int = 0


@dataclass
class ParseResult:
    courses: dict[str, Course]
    groups: list[Group]
    prerequisites: dict[str, list[Prerequisite]]
    course_rows: dict[str, int]  # course rows read per sheet


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------


def read_sheet_rows(workbook_path: Path, spec: SheetSpec) -> list[tuple]:
    """Return cached cell values of columns A-E, rows 1..last_row, one tuple per row."""
    from openpyxl import load_workbook

    workbook = load_workbook(workbook_path, data_only=True)
    try:
        name = next((n for n in workbook.sheetnames if n.strip() == spec.sheet_name), None)
        if name is None:
            raise WorkbookError(f"Sheet {spec.sheet_name!r} not found in {workbook_path}")
        sheet = workbook[name]
        return [
            tuple(row)
            for row in sheet.iter_rows(
                min_row=1, max_row=spec.last_row, min_col=1, max_col=5, values_only=True
            )
        ]
    finally:
        workbook.close()


# ---------------------------------------------------------------------------
# Parse
# ---------------------------------------------------------------------------


def cell_text(value: object) -> str:
    """Convert a cell value to trimmed text with single spaces; 4.0 becomes "4"."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r"\s+", " ", str(value)).strip()


def parse_prerequisites(text: str, course_code: str, source: str) -> list[Prerequisite]:
    """Split a Prerequisites cell: "," separates AND parts, "/" separates OR alternatives.

    The "(HT)" mark is removed and the course is stored as a normal PREREQUISITE.
    Example: "MATH 111/ MATH 103" gives two rows with option_group 1;
    "CSE 201, CSE 203" gives option_group 1 and 2.
    """
    text = cell_text(text)
    if not text:
        return []

    result: list[Prerequisite] = []
    seen: set[str] = set()
    parts = [part for part in text.split(",") if part.strip()]
    for option_group, part in enumerate(parts, start=1):
        part = PRIOR_STUDY_MARK_RE.sub("", part)
        for alternative in part.split("/"):
            code = cell_text(alternative)
            if not COURSE_CODE_RE.fullmatch(code):
                raise WorkbookError(f"{source}: cannot read prerequisite {text!r} (part {code!r})")
            if code == course_code:
                raise WorkbookError(f"{source}: {course_code} lists itself as a prerequisite")
            if code in seen:
                raise WorkbookError(f"{source}: {code} appears twice in {text!r}")
            seen.add(code)
            result.append(Prerequisite(course_code, code, option_group, PREREQUISITE))
    return result


def parse_sheet(
    rows: list[tuple], spec: SheetSpec
) -> tuple[list[Group], list[tuple[Course, list[Prerequisite]]]]:
    """Walk the sheet top to bottom, tracking the current block, section and group.

    Row kinds:
      - "GENERAL EDUCATION PROGRAM - ..." / "ADVANCED PROGRAM - ...": starts a block.
      - "Electives ...": starts an elective group under the current section title;
        "at least N credits" gives min_credits.
      - "Group N ...": an elective subgroup; it keeps the "Electives" wording as rule_note
        and has no min_credits (the minimum applies to the subgroups together).
      - Course code in A and a number in C: a course of the current group.
      - Any other text after the first block: a section title that starts a required group.
    Header rows ("Course"), the "Student must declare" row and "*" notes are not groups.
    Groups without courses are dropped.
    """
    groups: list[Group] = []
    courses: list[tuple[Course, list[Prerequisite]]] = []
    block: str | None = None
    section: str | None = None
    current: Group | None = None
    elective_rule: str | None = None

    def new_group(name: str, is_elective: bool, min_credits: int | None,
                  rule_note: str | None, where: str) -> Group:
        if block is None:
            raise WorkbookError(f"{where}: group {name!r} appears before any program block")
        if len(name) > NAME_MAX:
            raise WorkbookError(f"{where}: group name longer than {NAME_MAX} characters")
        return Group(spec.major_id, block, name, is_elective, min_credits, rule_note, where)

    for row_no, raw in enumerate(rows, start=1):
        a, b, c, d, e = (cell_text(value) for value in (list(raw) + [None] * 5)[:5])
        where = f"{spec.sheet_name}!A{row_no}"

        if COURSE_CODE_RE.fullmatch(a) and c.isdigit():
            if current is None:
                raise WorkbookError(f"{where}: course {a} appears before any group title")
            name = b.rstrip("*").strip()
            if not name or len(name) > COURSE_NAME_MAX:
                raise WorkbookError(f"{where}: missing or too long course name for {a}")
            if a in current.course_codes:
                raise WorkbookError(f"{where}: {a} listed twice in group {current.group_name!r}")
            if not current.course_codes:
                groups.append(current)
            current.course_codes.append(a)
            current.has_starred_course |= b.endswith("*")
            course = Course(a, name, int(c), e or None, where)
            prerequisites = parse_prerequisites(d, a, f"{spec.sheet_name}!D{row_no}")
            courses.append((course, prerequisites))
            continue

        if not a:
            continue

        if BLOCK_RE.match(a):
            block = a.split(" - ")[0].strip()
            section = current = elective_rule = None
            continue

        if block is None or a == "Course":
            continue  # university header, student fields, major title, column headers

        if a.lower().startswith("student must declare"):
            # MMT concentration: the selected concentration (D108) names the section.
            if current is not None and not current.course_codes and d:
                section = f"{current.group_name}: {d}"
                current.group_name = section
            continue

        if a.startswith("*"):
            # Footnote for courses marked "*" in the group just above it.
            if current is not None and current.has_starred_course:
                current.rule_note = a if not current.rule_note else f"{current.rule_note} | {a}"
            continue

        if a.lower().startswith("electives"):
            if section is None:
                raise WorkbookError(f"{where}: electives row without a section title")
            wording = cell_text(f"{a} {b}")
            match = MIN_CREDITS_RE.search(wording)
            current = new_group(section, True, int(match.group(1)) if match else None, None, where)
            elective_rule = wording
            continue

        if SUBGROUP_RE.match(a):
            if elective_rule is None:
                raise WorkbookError(f"{where}: subgroup {a!r} without an electives row above it")
            current = new_group(a, True, None, elective_rule, where)
            continue

        section = a
        elective_rule = None
        current = new_group(a, False, None, None, where)

    return groups, courses


def parse_workbook(workbook_path: Path) -> ParseResult:
    """Parse all sheets, merge shared courses and validate the result."""
    all_groups: list[Group] = []
    courses: dict[str, Course] = {}
    prerequisites: dict[str, list[Prerequisite]] = {}
    course_rows: dict[str, int] = {}
    conflicts: list[str] = []

    for spec in SHEETS:
        groups, sheet_courses = parse_sheet(read_sheet_rows(workbook_path, spec), spec)
        for order, group in enumerate(groups, start=1):
            group.display_order = order
        all_groups.extend(groups)
        course_rows[spec.sheet_name] = len(sheet_courses)

        for course, course_prerequisites in sheet_courses:
            existing = courses.get(course.course_code)
            if existing is None:
                courses[course.course_code] = course
                prerequisites[course.course_code] = course_prerequisites
                continue
            # A course shared by both majors must be described identically.
            same_course = (existing.course_name, existing.credits, existing.ielts_requirement) == (
                course.course_name, course.credits, course.ielts_requirement)
            same_prerequisites = set(prerequisites[course.course_code]) == set(course_prerequisites)
            if not (same_course and same_prerequisites):
                conflicts.append(
                    f"{course.course_code}: {existing.source} and {course.source} differ")

    seen_keys: set[tuple] = set()
    for group in all_groups:
        key = (group.major_id, group.block, group.group_name, group.is_elective)
        if key in seen_keys:
            conflicts.append(f"{group.source}: duplicate group {group.group_name!r}")
        seen_keys.add(key)
        if group.rule_note and len(group.rule_note) > RULE_NOTE_MAX:
            conflicts.append(f"{group.source}: rule_note longer than {RULE_NOTE_MAX} characters")

    for course_prerequisites in prerequisites.values():
        for item in course_prerequisites:
            if item.required_code not in courses:
                conflicts.append(f"{item.course_code}: prerequisite {item.required_code} is not a course in range")

    if conflicts:
        raise WorkbookError("Validation failed:\n  " + "\n  ".join(conflicts))
    return ParseResult(courses, all_groups, prerequisites, course_rows)


# ---------------------------------------------------------------------------
# Preview
# ---------------------------------------------------------------------------


def print_summary(result: ParseResult) -> None:
    prerequisite_count = sum(len(items) for items in result.prerequisites.values())
    for sheet, count in result.course_rows.items():
        print(f"Sheet {sheet}: {count} course rows")
    print(f"Distinct courses: {len(result.courses)}")
    print(f"Groups: {len(result.groups)}")
    print(f"Group-course links: {sum(len(g.course_codes) for g in result.groups)}")
    print(f"Prerequisite rows: {prerequisite_count}")


def write_preview(result: ParseResult, out_dir: Path) -> None:
    """Write one CSV per target table so the parsed data can be checked by eye (UTF-8 for Excel)."""
    out_dir.mkdir(parents=True, exist_ok=True)

    def write(name: str, header: list[str], rows: list[list]) -> None:
        with open(out_dir / name, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerows(rows)

    write("courses.csv", ["course_code", "course_name", "credits", "ielts_requirement", "source"],
          [[c.course_code, c.course_name, c.credits, c.ielts_requirement or "", c.source]
           for c in result.courses.values()])
    write("groups.csv",
          ["major_id", "display_order", "block", "group_name", "is_elective", "min_credits",
           "rule_note", "course_count", "source"],
          [[g.major_id, g.display_order, g.block, g.group_name, g.is_elective,
            "" if g.min_credits is None else g.min_credits, g.rule_note or "",
            len(g.course_codes), g.source] for g in result.groups])
    write("curriculum_courses.csv",
          ["major_id", "group_order", "group_name", "is_elective", "course_code", "display_order"],
          [[g.major_id, g.display_order, g.group_name, g.is_elective, code, order]
           for g in result.groups for order, code in enumerate(g.course_codes, start=1)])
    write("prerequisites.csv", ["course_code", "required_code", "option_group", "kind"],
          [[p.course_code, p.required_code, p.option_group, p.kind]
           for items in result.prerequisites.values() for p in items])
    print(f"Preview CSV files written to {out_dir}")


# ---------------------------------------------------------------------------
# Load
# ---------------------------------------------------------------------------

# Row alias syntax ("AS new") needs MySQL 8.0.19 or later.
UPSERT_COURSE = """
INSERT INTO `Course` (course_code, course_name, credits, ielts_requirement)
VALUES (:course_code, :course_name, :credits, :ielts_requirement) AS new
ON DUPLICATE KEY UPDATE
  course_name = new.course_name,
  credits = new.credits,
  ielts_requirement = new.ielts_requirement
"""

UPSERT_GROUP = """
INSERT INTO `CurriculumGroup`
  (curriculum_id, block, group_name, is_elective, min_credits, display_order, rule_note)
VALUES
  (:curriculum_id, :block, :group_name, :is_elective, :min_credits, :display_order, :rule_note) AS new
ON DUPLICATE KEY UPDATE
  min_credits = new.min_credits,
  display_order = new.display_order,
  rule_note = new.rule_note
"""

SELECT_GROUP_ID = """
SELECT group_id FROM `CurriculumGroup`
WHERE curriculum_id = :curriculum_id AND block = :block
  AND group_name = :group_name AND is_elective = :is_elective
"""

INSERT_CURRICULUM_COURSE = """
INSERT INTO `CurriculumCourse` (group_id, course_code, display_order)
VALUES (:group_id, :course_code, :display_order)
"""

INSERT_PREREQUISITE = """
INSERT INTO `CoursePrerequisite` (course_code, required_code, option_group, kind)
VALUES (:course_code, :required_code, :option_group, :kind)
"""


def create_db_engine():
    """Create the SQLAlchemy engine from DATABASE_URL, the same variable pipeline/extract.py uses."""
    from dotenv import load_dotenv
    from sqlalchemy import create_engine

    load_dotenv()
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is not set.")
    return create_engine(url)


def load_to_mysql(result: ParseResult, engine) -> None:
    """Write everything in one transaction; any error rolls back every write."""
    from sqlalchemy import bindparam, text

    with engine.begin() as conn:
        curriculum_ids: dict[int, int] = {}
        for major_id in sorted({group.major_id for group in result.groups}):
            curriculum_id = conn.execute(
                text("SELECT curriculum_id FROM `Curriculum` WHERE major_id = :major_id AND cohort = :cohort"),
                {"major_id": major_id, "cohort": COHORT},
            ).scalar()
            if curriculum_id is None:
                raise SystemExit(f"No Curriculum row for major_id={major_id}, cohort={COHORT}. Create it first.")
            curriculum_ids[major_id] = curriculum_id

        conn.execute(text(UPSERT_COURSE), [
            {"course_code": c.course_code, "course_name": c.course_name,
             "credits": c.credits, "ielts_requirement": c.ielts_requirement}
            for c in result.courses.values()
        ])

        group_ids: list[tuple[Group, int]] = []
        for group in result.groups:
            key = {"curriculum_id": curriculum_ids[group.major_id], "block": group.block,
                   "group_name": group.group_name, "is_elective": group.is_elective}
            conn.execute(text(UPSERT_GROUP), {**key, "min_credits": group.min_credits,
                                              "display_order": group.display_order,
                                              "rule_note": group.rule_note})
            group_ids.append((group, conn.execute(text(SELECT_GROUP_ID), key).scalar_one()))

        # Replace links of the imported curricula so removed rows do not linger.
        conn.execute(
            text("DELETE cc FROM `CurriculumCourse` cc "
                 "JOIN `CurriculumGroup` g ON g.group_id = cc.group_id "
                 "WHERE g.curriculum_id IN :ids").bindparams(bindparam("ids", expanding=True)),
            {"ids": list(curriculum_ids.values())},
        )
        conn.execute(text(INSERT_CURRICULUM_COURSE), [
            {"group_id": group_id, "course_code": code, "display_order": order}
            for group, group_id in group_ids
            for order, code in enumerate(group.course_codes, start=1)
        ])

        # Replace prerequisites of the imported courses.
        conn.execute(
            text("DELETE FROM `CoursePrerequisite` WHERE course_code IN :codes")
            .bindparams(bindparam("codes", expanding=True)),
            {"codes": list(result.courses)},
        )
        prerequisite_rows = [
            {"course_code": p.course_code, "required_code": p.required_code,
             "option_group": p.option_group, "kind": p.kind}
            for items in result.prerequisites.values() for p in items
        ]
        if prerequisite_rows:
            conn.execute(text(INSERT_PREREQUISITE), prerequisite_rows)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Import K13 courses, curriculum groups and prerequisites from the CIT audit workbook."
    )
    parser.add_argument("workbook", type=Path, help="path to the CIT audit report .xlsx file")
    parser.add_argument("--dry-run", action="store_true",
                        help="parse, validate and write preview CSV files without touching the database")
    parser.add_argument("--out-dir", type=Path, default=Path("import_preview"),
                        help="folder for preview CSV files (default: import_preview)")
    args = parser.parse_args(argv)

    try:
        result = parse_workbook(args.workbook)
    except WorkbookError as error:
        print(error, file=sys.stderr)
        return 1

    print_summary(result)
    write_preview(result, args.out_dir)
    if args.dry_run:
        print("Dry run: the database was not touched.")
        return 0

    load_to_mysql(result, create_db_engine())
    print("Import committed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
