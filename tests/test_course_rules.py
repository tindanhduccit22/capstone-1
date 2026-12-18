"""
Bộ kiểm thử đơn vị (Unit Tests) cho Phase 5 - Prerequisite & Curriculum Interpretation.

Kiểm tra các quy tắc diễn giải trong app/services/domain/course_rules.py:
- Không có tiên quyết ([]) vs thiếu dữ liệu tiên quyết (None).
- 1 nhóm tiên quyết đơn, nhiều nhóm AND (CSW 480), nhiều môn OR trong 1 nhóm (STAT 101).
- Kết hợp AND + OR và bảo toàn ý nghĩa cột `kind` (PREREQUISITE / PRIOR_STUDY).
- Diễn giải CTĐT tách rõ theo ngành & khóa, không trộn lẫn bắt buộc/tự chọn.

Cách chạy:
    python -m unittest tests/test_course_rules.py -v
"""

import unittest

from app.services.domain.course_rules import (
    filter_curricula,
    interpret_curriculum,
    interpret_prerequisites,
)


class TestPrerequisiteInterpretation(unittest.TestCase):
    """Kiểm tra logic diễn giải điều kiện tiên quyết (AND/OR, kind, thiếu dữ liệu)."""

    def test_no_prerequisites_vs_missing_data(self):
        # Môn không có tiên quyết ([])
        res_none = interpret_prerequisites([], language="vi")
        self.assertEqual(res_none["status"], "none")
        self.assertFalse(res_none["has_prerequisites"])
        self.assertIn("không có môn tiên quyết", res_none["summary"].lower())

        # Thiếu dữ liệu (None) -> KHÔNG được hiểu là không có tiên quyết
        res_missing = interpret_prerequisites(None, language="vi")
        self.assertEqual(res_missing["status"], "unknown")
        self.assertIsNone(res_missing["has_prerequisites"])
        self.assertIn("chưa có dữ liệu", res_missing["summary"].lower())

    def test_and_across_different_option_groups_csw480(self):
        # CSW 480: Group 1 (CSW 306) AND Group 2 (CSW 309)
        groups = [
            {
                "option_group": 2,  # Cố tình đảo thứ tự để kiểm tra tự sắp xếp tăng dần
                "required_courses": [
                    {"required_code": "CSW 309", "required_name": "Phân tích & thiết kế HTTT", "kind": "PREREQUISITE"}
                ],
            },
            {
                "option_group": 1,
                "required_courses": [
                    {"required_code": "CSW 306", "required_name": "Lập trình back-end", "kind": "PREREQUISITE"}
                ],
            },
        ]

        res_vi = interpret_prerequisites(groups, language="vi")
        self.assertEqual(res_vi["status"], "has_prerequisites")
        self.assertTrue(res_vi["has_prerequisites"])
        self.assertEqual(res_vi["expression"], "CSW 306 VÀ CSW 309")
        self.assertEqual([g["option_group"] for g in res_vi["groups"]], [1, 2])

        res_en = interpret_prerequisites(groups, language="en")
        self.assertEqual(res_en["expression"], "CSW 306 AND CSW 309")

    def test_or_within_same_option_group_stat101(self):
        # STAT 101: Group 1 (MATH 103 OR MATH 111)
        groups = [
            {
                "option_group": 1,
                "required_courses": [
                    {"required_code": "MATH 103", "required_name": "Đại số tuyến tính", "kind": "PREREQUISITE"},
                    {"required_code": "MATH 111", "required_name": "Giải tích I", "kind": "PREREQUISITE"},
                ],
            }
        ]

        res_vi = interpret_prerequisites(groups, language="vi")
        self.assertEqual(res_vi["expression"], "MATH 103 HOẶC MATH 111")
        self.assertEqual(res_vi["groups"][0]["operator"], "OR")

        res_en = interpret_prerequisites(groups, language="en")
        self.assertEqual(res_en["expression"], "MATH 103 OR MATH 111")

    def test_combined_and_or_and_prior_study_kind(self):
        # Kết hợp: (MATH 103 OR MATH 111) AND CSE 201 [PRIOR_STUDY]
        groups = [
            {
                "option_group": 1,
                "required_courses": [
                    {"required_code": "MATH 103", "required_name": "Đại số tuyến tính", "kind": "PREREQUISITE"},
                    {"required_code": "MATH 111", "required_name": "Giải tích I", "kind": "PREREQUISITE"},
                ],
            },
            {
                "option_group": 2,
                "required_courses": [
                    {"required_code": "CSE 201", "required_name": "Cấu trúc dữ liệu", "kind": "PRIOR_STUDY"},
                ],
            },
        ]

        res_vi = interpret_prerequisites(groups, language="vi")
        self.assertEqual(res_vi["expression"], "(MATH 103 HOẶC MATH 111) VÀ CSE 201")
        self.assertIn("[học trước]", res_vi["summary"])

        res_en = interpret_prerequisites(groups, language="en")
        self.assertEqual(res_en["expression"], "(MATH 103 OR MATH 111) AND CSE 201")
        self.assertIn("[prior study]", res_en["summary"])


class TestCurriculumInterpretation(unittest.TestCase):
    """Kiểm tra logic diễn giải chương trình đào tạo theo từng ngành & khóa."""

    def setUp(self):
        # Ví dụ thực tế: CSW 306 là bắt buộc ở SE K13, nhưng là tự chọn ở CNDC K13
        self.sample_curricula = [
            {
                "cohort": "K13",
                "major_id": 1,
                "major": "Software Engineering",
                "block": "ADVANCED PROGRAM",
                "group_id": 9,
                "group_name": "Advanced CIT core",
                "is_elective": False,
                "min_credits": None,
                "rule_note": None,
            },
            {
                "cohort": "K13",
                "major_id": 2,
                "major": "Data communications and Computer Networks",
                "block": "ADVANCED PROGRAM",
                "group_id": 25,
                "group_name": "Concentration: Quản trị Mạng máy tính và truyền thông",
                "is_elective": True,
                "min_credits": 12,
                "rule_note": None,
            },
        ]

    def test_separates_majors_without_mixing_elective_status(self):
        res = interpret_curriculum(self.sample_curricula, language="vi")
        self.assertEqual(res["status"], "found")
        self.assertEqual(len(res["entries"]), 2)
        self.assertEqual(len(res["lines"]), 2)

        # Dòng 1 là SE (bắt buộc), dòng 2 là CNDC (tự chọn) - không gộp lẫn
        self.assertIn("Software Engineering", res["lines"][0])
        self.assertIn("bắt buộc", res["lines"][0])
        self.assertIn("Data communications and Computer Networks", res["lines"][1])
        self.assertIn("tự chọn", res["lines"][1])

    def test_filter_by_major_and_cohort(self):
        filtered = filter_curricula(
            self.sample_curricula,
            major="Software Engineering",
            cohort="K13",
        )
        self.assertEqual(len(filtered), 1)
        self.assertFalse(filtered[0]["is_elective"])

        res_en = interpret_curriculum(
            self.sample_curricula,
            major="Data communications and Computer Networks",
            cohort="K13",
            language="en",
        )
        self.assertEqual(res_en["status"], "found")
        self.assertEqual(len(res_en["lines"]), 1)
        self.assertIn("elective", res_en["lines"][0])

    def test_unknown_cohort_and_missing_curriculum_data(self):
        # Hỏi khóa K14 không có trong dữ liệu K13
        res_not_found = interpret_curriculum(self.sample_curricula, cohort="K14", language="vi")
        self.assertEqual(res_not_found["status"], "not_found")
        self.assertEqual(res_not_found["entries"], [])

        # Thiếu dữ liệu (None)
        res_unknown = interpret_curriculum(None, language="en")
        self.assertEqual(res_unknown["status"], "unknown")
        self.assertIn("unavailable", res_unknown["summary"].lower())


if __name__ == "__main__":
    unittest.main()
