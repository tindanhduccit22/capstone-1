"""
Bộ kiểm thử tích hợp (Integration Tests) cho Phase 8 - Conversation Orchestrator & /api/chat.

Kiểm tra:
- Luồng Course (MySQL exact code) đi qua Orchestrator mà KHÔNG gọi Lecturer Module.
- Luồng Lecturer (kể cả caller cũ không có trường `domain`) đi qua Lecturer Module mà KHÔNG gọi Course Retriever.
- Luồng Cross-module (giảng viên + CSW 480, và môn thường không bịa liên kết).
- Luồng Out-of-scope / Clarify không gọi bất kỳ Retriever nào.
- Xử lý lỗi độc lập khi nhánh Course gặp lỗi DB.
- Tương thích contract endpoint POST /api/chat (giữ nguyên StreamingResponse, fallback offline khi LLM lỗi).

Cách chạy:
    python -m unittest tests/test_orchestrator.py -v
"""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.services import chat_service
from app.services.conversation import orchestrator
from app.services.conversation.query_router import SOURCE_MYSQL
from app.services.conversation.query_schema import (
    DOMAIN_COURSE,
    DOMAIN_CROSS_MODULE,
    DOMAIN_LECTURER,
    DOMAIN_OUT_OF_SCOPE,
)


class TestConversationOrchestrator(unittest.TestCase):
    """Kiểm tra điều phối thống nhất giữa Phase 2 -> Phase 3 -> Phase 4/6 -> Phase 7."""

    @patch.object(orchestrator, "handle_lecturer_query")
    @patch.object(orchestrator, "retrieve_course_data")
    def test_course_route_only_calls_course_retriever_once(
        self, mock_course_retrieve, mock_lecturer_handler
    ):
        mock_course_retrieve.return_value = {
            "source": SOURCE_MYSQL,
            "strategy": "exact_code",
            "found": True,
            "is_ambiguous": False,
            "courses": [
                {
                    "course_code": "CSW 480",
                    "course_name": "Đồ án tốt nghiệp KTPM I",
                    "credits": 2,
                    "ielts_requirement": None,
                    "curricula": [],
                    "prerequisite_groups": [],
                    "source": SOURCE_MYSQL,
                    "citation": "MySQL:Course:CSW 480",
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
            "dependent_courses": [],
            "requested_codes": ["CSW 480"],
            "missing_codes": [],
            "citations": ["MySQL:Course:CSW 480"],
        }

        analysis = {
            "domain": DOMAIN_COURSE,
            "intent": "course_credits",
            "course_code": "CSW 480",
            "course_codes": ["CSW 480"],
            "query_type": "other",
            "language": "vi",
        }

        answer = "".join(
            chat_service.generate_answer_stream("CSW 480 có bao nhiêu tín chỉ?", filters=analysis)
        )

        mock_course_retrieve.assert_called_once()
        mock_lecturer_handler.assert_not_called()
        self.assertIn("CSW 480", answer)
        self.assertIn("2 tín chỉ", answer)
        self.assertIn("Nguồn tham khảo:\nCIT Audit Report K13 (cit_audit_k13.xlsx)", answer)

    @patch.object(orchestrator, "retrieve_course_data")
    @patch.object(orchestrator, "handle_lecturer_query")
    def test_lecturer_route_preserves_legacy_filters_without_domain(
        self, mock_lecturer_handler, mock_course_retrieve
    ):
        mock_lecturer_handler.return_value = iter(["Email: vinh.phan@eiu.edu.vn"])

        # Giả lập caller cũ chỉ truyền dict Lecturer chưa có trường `domain`
        legacy_filters = {
            "lecturer_name": "Phan Văn Vinh",
            "query_type": "other",
        }

        answer = "".join(
            chat_service.generate_answer_stream(
                "Email của thầy Phan Văn Vinh là gì?",
                filters=legacy_filters,
            )
        )

        mock_lecturer_handler.assert_called_once()
        mock_course_retrieve.assert_not_called()
        self.assertIn("vinh.phan@eiu.edu.vn", answer)

    @patch.object(orchestrator, "retrieve_course_supervisors")
    def test_cross_module_route_checks_project_supervisors(self, mock_supervisors):
        mock_supervisors.return_value = {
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

        analysis = {
            "domain": DOMAIN_CROSS_MODULE,
            "intent": "cross_lecturer_course",
            "lecturer_name": "Phạm Đại Xuân",
            "course_code": "CSW 480",
            "course_codes": ["CSW 480"],
            "query_type": "other",
            "language": "vi",
        }

        answer = "".join(
            chat_service.generate_answer_stream(
                "Thầy Phạm Đại Xuân có hướng dẫn CSW 480 không?",
                filters=analysis,
            )
        )

        mock_supervisors.assert_called_once_with("CSW 480")
        self.assertIn("Có.", answer)
        self.assertIn("Phạm Đại Xuân", answer)

    @patch.object(orchestrator, "handle_lecturer_query")
    @patch.object(orchestrator, "retrieve_course_data")
    def test_out_of_scope_calls_no_retriever(
        self, mock_course_retrieve, mock_lecturer_handler
    ):
        analysis = {
            "domain": DOMAIN_OUT_OF_SCOPE,
            "intent": "capstone2_advising",
            "query_type": "other",
            "language": "vi",
        }
        answer = "".join(
            chat_service.generate_answer_stream(
                "Kỳ sau em nên đăng ký môn gì?",
                filters=analysis,
            )
        )

        mock_course_retrieve.assert_not_called()
        mock_lecturer_handler.assert_not_called()
        self.assertIn("Capstone 2", answer)

    @patch.object(orchestrator, "retrieve_course_data", side_effect=RuntimeError("DB down"))
    def test_course_error_is_handled_gracefully(self, _mock_fail):
        analysis = {
            "domain": DOMAIN_COURSE,
            "intent": "course_credits",
            "course_code": "CSW 480",
            "course_codes": ["CSW 480"],
            "query_type": "other",
            "language": "vi",
        }
        answer = "".join(
            chat_service.generate_answer_stream("CSW 480 mấy tín chỉ?", filters=analysis)
        )
        self.assertIn("gặp lỗi", answer.lower())


class TestChatEndpointContract(unittest.TestCase):
    """Kiểm tra endpoint POST /api/chat giữ nguyên contract và fallback offline khi LLM lỗi."""

    @patch("app.api.chat_router.analyze_query", side_effect=RuntimeError("OpenAI timeout"))
    @patch.object(orchestrator, "retrieve_course_data")
    def test_api_chat_keeps_streaming_and_uses_offline_fallback(
        self, mock_course_retrieve, _mock_analyze_fail
    ):
        mock_course_retrieve.return_value = {
            "source": SOURCE_MYSQL,
            "strategy": "exact_code",
            "found": True,
            "is_ambiguous": False,
            "courses": [
                {
                    "course_code": "CSW 480",
                    "course_name": "Đồ án tốt nghiệp KTPM I",
                    "credits": 2,
                    "ielts_requirement": None,
                    "curricula": [],
                    "prerequisite_groups": [],
                    "source": SOURCE_MYSQL,
                    "citation": "MySQL:Course:CSW 480",
                }
            ],
            "dependent_courses": [],
            "requested_codes": ["CSW 480"],
            "missing_codes": [],
            "citations": ["MySQL:Course:CSW 480"],
        }

        client = TestClient(app)
        response = client.post("/api/chat", json={"query": "CSW480 có bao nhiêu tín chỉ?"})

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/plain", response.headers.get("content-type", ""))
        self.assertIn("CSW 480", response.text)
        self.assertIn("2 tín chỉ", response.text)


if __name__ == "__main__":
    unittest.main()
