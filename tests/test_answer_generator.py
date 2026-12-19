"""
Bộ kiểm thử đơn vị (Unit Tests) cho Phase 7 - Answer Generation.

Kiểm tra:
- Định dạng xác định cho Course từ MySQL (tín chỉ, tiên quyết AND/OR, IELTS, CTĐT tách ngành,
  quan hệ ngược, tên môn mơ hồ, mã môn không tồn tại, có nguồn trích dẫn).
- Streaming ngữ nghĩa cho Course từ Qdrant (fallback khi rỗng, stream LLM + citation khi đủ dữ liệu).
- Câu trả lời Cross-module (môn đồ án có/không khớp giảng viên, môn thường không có phân công giảng dạy).
- Câu trả lời Out-of-scope / Greeting / Capstone 2 / Prompt injection (Việt & Anh).
- Bảo toàn Lecturer contact answer (ưu tiên MySQL, fallback Qdrant).

Cách chạy:
    python -m unittest tests/test_answer_generator.py -v
"""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.services import answer_generator
from app.services.conversation.query_router import SOURCE_MYSQL, SOURCE_QDRANT
from app.services.generation import course_answer_generator


class _FakeStreamContext:
    """Giả lập context manager streaming trả về từ openai_client.chat.completions.create."""

    def __init__(self, pieces: list[str]):
        self._pieces = pieces

    def __enter__(self):
        return [
            SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=p))])
            for p in self._pieces
        ]

    def __exit__(self, exc_type, exc, tb):
        return False


class TestCourseAnswerGeneration(unittest.TestCase):
    """Kiểm tra sinh câu trả lời cho miền Course (MySQL + Qdrant)."""

    def setUp(self):
        self.csw480 = {
            "course_code": "CSW 480",
            "course_name": "Đồ án tốt nghiệp KTPM I",
            "credits": 2,
            "ielts_requirement": None,
            "curricula": [
                {
                    "cohort": "K13",
                    "major_id": 1,
                    "major": "Software Engineering",
                    "block": "ADVANCED PROGRAM",
                    "group_id": 14,
                    "group_name": "Capstone Project - 10 Credits",
                    "is_elective": False,
                }
            ],
            "prerequisite_groups": [
                {
                    "option_group": 1,
                    "required_courses": [
                        {"required_code": "CSW 306", "required_name": "Lập trình back-end", "kind": "PREREQUISITE"}
                    ],
                },
                {
                    "option_group": 2,
                    "required_courses": [
                        {"required_code": "CSW 309", "required_name": "Phân tích & thiết kế HTTT", "kind": "PREREQUISITE"}
                    ],
                },
            ],
            "source": SOURCE_MYSQL,
            "citation": "MySQL:Course:CSW 480",
            "sources": [
                {
                    "source_document_id": "cit-k13-curriculum-audit-excel",
                    "source_name": "CIT Audit Report K13 (cit_audit_k13.xlsx)",
                    "source_type": "curriculum_audit_excel",
                    "source_url": None,
                    "verified_fields": [
                        "course_code",
                        "course_name",
                        "credits",
                        "ielts_requirement",
                        "curricula",
                        "group_name",
                        "is_elective",
                        "prerequisite_groups",
                    ],
                }
            ],
        }

        self.stat101 = {
            "course_code": "STAT 101",
            "course_name": "Xác suất thống kê I",
            "credits": 4,
            "ielts_requirement": None,
            "curricula": [],
            "prerequisite_groups": [
                {
                    "option_group": 1,
                    "required_courses": [
                        {"required_code": "MATH 103", "required_name": "Đại số tuyến tính", "kind": "PREREQUISITE"},
                        {"required_code": "MATH 111", "required_name": "Giải tích I", "kind": "PREREQUISITE"},
                    ],
                }
            ],
            "source": SOURCE_MYSQL,
            "citation": "MySQL:Course:STAT 101",
            "sources": [
                {
                    "source_document_id": "cit-k13-curriculum-audit-excel",
                    "source_name": "CIT Audit Report K13 (cit_audit_k13.xlsx)",
                    "source_type": "curriculum_audit_excel",
                    "source_url": None,
                    "verified_fields": [
                        "course_code",
                        "course_name",
                        "credits",
                        "prerequisite_groups",
                    ],
                }
            ],
        }

    def test_course_credits_and_prerequisites_and_or_with_citation(self):
        # 1. Hỏi số tín chỉ tiếng Việt
        retrieval = {
            "source": SOURCE_MYSQL,
            "strategy": "exact_code",
            "found": True,
            "is_ambiguous": False,
            "courses": [self.csw480],
            "dependent_courses": [],
            "missing_codes": [],
            "citations": ["MySQL:Course:CSW 480"],
        }
        ans_credits = course_answer_generator.format_course_answer(
            retrieval, {"intent": "course_credits", "language": "vi", "resolved_entities": {}}
        )
        self.assertIn("CSW 480", ans_credits)
        self.assertIn("2 tín chỉ", ans_credits)
        self.assertIn("Nguồn tham khảo:\nCIT Audit Report K13 (cit_audit_k13.xlsx)", ans_credits)

        # 2. Hỏi tiên quyết AND (CSW 480)
        ans_and = course_answer_generator.format_course_answer(
            retrieval, {"intent": "course_prerequisites", "language": "vi", "resolved_entities": {}}
        )
        self.assertIn("CSW 306 VÀ CSW 309", ans_and)

        # 3. Hỏi tiên quyết OR bằng tiếng Anh (STAT 101)
        retrieval_or = {
            "source": SOURCE_MYSQL,
            "strategy": "exact_code",
            "found": True,
            "is_ambiguous": False,
            "courses": [self.stat101],
            "dependent_courses": [],
            "missing_codes": [],
            "citations": ["MySQL:Course:STAT 101"],
        }
        ans_or = course_answer_generator.format_course_answer(
            retrieval_or, {"intent": "course_prerequisites", "language": "en", "resolved_entities": {}}
        )
        self.assertIn("MATH 103 OR MATH 111", ans_or)
        self.assertIn("Sources:\nCIT Audit Report K13 (cit_audit_k13.xlsx)", ans_or)

    def test_unknown_course_and_ambiguous_course_name(self):
        # Mã môn không tồn tại
        not_found_res = {
            "source": SOURCE_MYSQL,
            "strategy": "exact_code",
            "found": False,
            "is_ambiguous": False,
            "courses": [],
            "dependent_courses": [],
            "missing_codes": ["CSW 999"],
            "citations": [],
        }
        ans = course_answer_generator.format_course_answer(
            not_found_res, {"intent": "course_info", "language": "vi", "resolved_entities": {}}
        )
        self.assertIn("CSW 999", ans)
        self.assertIn("Không tìm thấy", ans)

        # Tên môn mơ hồ trùng 2 môn -> hỏi lại sinh viên chọn mã môn
        ambiguous_res = {
            "source": SOURCE_MYSQL,
            "strategy": "course_name",
            "found": True,
            "is_ambiguous": True,
            "courses": [self.csw480, self.stat101],
            "dependent_courses": [],
            "missing_codes": [],
            "citations": ["MySQL:Course:CSW 480", "MySQL:Course:STAT 101"],
        }
        ans_amb = course_answer_generator.format_course_answer(
            ambiguous_res, {"intent": "course_info", "language": "vi", "resolved_entities": {}}
        )
        self.assertIn("2 môn học", ans_amb)
        self.assertIn("CSW 480", ans_amb)
        self.assertIn("STAT 101", ans_amb)

    @patch.object(course_answer_generator.openai_client.chat.completions, "create")
    def test_qdrant_semantic_stream_and_fallback_when_empty(self, mock_create):
        # Khi Qdrant không có chunk đạt ngưỡng -> trả fallback, KHÔNG gọi OpenAI
        empty_res = {
            "source": SOURCE_QDRANT,
            "strategy": "semantic_search",
            "found": False,
            "courses": [],
            "citations": [],
        }
        fallback_text = "".join(
            course_answer_generator.stream_course_answer(
                "Môn về thiên văn học", empty_res, {"language": "vi"}
            )
        )
        mock_create.assert_not_called()
        self.assertIn("chưa tìm thấy", fallback_text.lower())

        # Khi có chunk đạt ngưỡng -> stream LLM và gắn nguồn đã xác thực từ manifest ở cuối
        mock_create.return_value = _FakeStreamContext(["Có môn ", "CSW 330 - Trí tuệ nhân tạo."])
        hit_res = {
            "source": SOURCE_QDRANT,
            "strategy": "semantic_search",
            "found": True,
            "courses": [
                {
                    "course_code": "CSW 330",
                    "course_name": "Trí tuệ nhân tạo",
                    "content": "Môn Trí tuệ nhân tạo có mã CSW 330.",
                    "sources": [
                        {
                            "source_document_id": "cit-k13-curriculum-audit-excel",
                            "source_name": "CIT Audit Report K13 (cit_audit_k13.xlsx)",
                            "source_type": "curriculum_audit_excel",
                            "source_url": None,
                            "verified_fields": ["course_code", "course_name", "credits"],
                        }
                    ],
                }
            ],
            "citations": ["Qdrant:course:CSW 330_chunk_0 (score=0.82)"],
        }
        streamed = "".join(
            course_answer_generator.stream_course_answer(
                "Các môn về AI", hit_res, {"language": "vi"}
            )
        )
        mock_create.assert_called_once()
        self.assertIn("CSW 330 - Trí tuệ nhân tạo.", streamed)
        self.assertIn("Nguồn tham khảo:\nCIT Audit Report K13 (cit_audit_k13.xlsx)", streamed)


class TestCrossModuleOutOfScopeAndLecturerPreservation(unittest.TestCase):
    """Kiểm tra Cross-module, Out-of-scope và bảo toàn Lecturer contact."""

    def test_cross_module_supported_and_unsupported_relationships(self):
        # 1. Môn đồ án có danh sách giảng viên hướng dẫn
        sup_res = {
            "course": {
                "course_code": "CSW 480",
                "course_name": "Đồ án tốt nghiệp KTPM I",
                "citation": "MySQL:Course:CSW 480",
            },
            "supervisors": [
                {
                    "lecturer_name": "Phạm Đại Xuân",
                    "email": "xuan.phamdai@eiu.edu.vn",
                    "citation": "MySQL:LecturerProject:CSW 480:6",
                }
            ],
            "missing_codes": [],
        }

        ans_yes = course_answer_generator.format_cross_module_answer(
            sup_res, lecturer_name="Phạm Đại Xuân", language="vi"
        )
        self.assertIn("Có.", ans_yes)
        self.assertIn("Phạm Đại Xuân", ans_yes)

        ans_no = course_answer_generator.format_cross_module_answer(
            sup_res, lecturer_name="Phan Văn Vinh", language="vi"
        )
        self.assertIn("Không.", ans_no)

        # 2. Môn học thường không có trong bảng Project -> báo rõ chưa có phân công giảng dạy (không bịa)
        no_proj_res = {
            "course": {
                "course_code": "CSE 302",
                "course_name": "Hệ điều hành",
                "citation": "MySQL:Course:CSE 302",
            },
            "supervisors": [],
            "missing_codes": [],
        }
        ans_unsupported = course_answer_generator.format_cross_module_answer(
            no_proj_res, lecturer_name="Phan Văn Vinh", language="vi"
        )
        self.assertIn("chưa có dữ liệu phân công giảng dạy", ans_unsupported.lower())

    def test_out_of_scope_messages_vi_and_en(self):
        self.assertIn("Capstone 2", course_answer_generator.format_out_of_scope_answer("capstone2_advising", "vi"))
        self.assertIn("Capstone 2", course_answer_generator.format_out_of_scope_answer("capstone2_advising", "en"))
        self.assertIn("chỉ dẫn nội bộ", course_answer_generator.format_out_of_scope_answer("prompt_injection", "vi"))
        self.assertIn("CIT", course_answer_generator.format_out_of_scope_answer("greeting", "en"))

    @patch.object(answer_generator, "get_lecturer_contact_points")
    @patch.object(answer_generator, "get_lecturer_contact_from_mysql")
    def test_lecturer_contact_prefers_mysql_and_falls_back_to_qdrant(
        self, mock_mysql_contact, mock_qdrant_points
    ):
        # Ưu tiên MySQL khi có dữ liệu
        mock_mysql_contact.return_value = {
            "email": "vinh.phan@eiu.edu.vn",
            "phone": "0918491753",
            "citation": "MySQL:Lecturer:2",
        }
        ans_mysql = answer_generator.get_lecturer_contact_answer(
            "Phan Văn Vinh", "Email của thầy Phan Văn Vinh là gì?"
        )
        mock_qdrant_points.assert_not_called()
        self.assertIn("vinh.phan@eiu.edu.vn", ans_mysql)
        self.assertIn("MySQL:Lecturer:2", ans_mysql)

        # Dự phòng Qdrant khi MySQL trả None
        mock_mysql_contact.return_value = None
        mock_qdrant_points.return_value = [
            SimpleNamespace(payload={"email": "vinh.phan@eiu.edu.vn", "phone": "0918491753"})
        ]
        ans_qdrant = answer_generator.get_lecturer_contact_answer(
            "Phan Văn Vinh", "Số điện thoại của thầy Phan Văn Vinh là gì?"
        )
        mock_qdrant_points.assert_called_once()
        self.assertIn("0918491753", ans_qdrant)


if __name__ == "__main__":
    unittest.main()
