"""
Bộ kiểm thử đơn vị (Unit Tests) cho Phase 3 - Query Routing.
Kiểm tra chính xác việc phân luồng sang Course, Lecturer, Cross-module,
Clarify, Out-of-scope và chọn đúng nguồn dữ liệu (mysql hoặc qdrant).

Cách chạy:
    python -m unittest tests/test_query_router.py -v
"""

import unittest

from app.services.conversation.query_router import (
    ROUTE_CLARIFY,
    ROUTE_COURSE,
    ROUTE_CROSS_MODULE,
    ROUTE_LECTURER,
    ROUTE_OUT_OF_SCOPE,
    SOURCE_MYSQL,
    SOURCE_QDRANT,
    route_query,
)
from app.services.conversation.query_schema import (
    DOMAIN_AMBIGUOUS,
    DOMAIN_COURSE,
    DOMAIN_CROSS_MODULE,
    DOMAIN_LECTURER,
    DOMAIN_OUT_OF_SCOPE,
)


class TestQueryRouter(unittest.TestCase):
    """Kiểm tra toàn bộ các tình huống định tuyến của Phase 3."""

    # 1. CÁC CÂU HỎI MIỀN COURSE (MYSQL vs QDRANT)

    def test_course_exact_code_routes_to_mysql(self):
        analysis = {
            "domain": DOMAIN_COURSE,
            "intent": "course_credits",
            "course_code": "CSW 480",
            "course_codes": ["CSW 480"],
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis)

        self.assertEqual(decision["route"], ROUTE_COURSE)
        self.assertEqual(decision["modules"], [ROUTE_COURSE])
        self.assertEqual(decision["data_source"], SOURCE_MYSQL)
        self.assertNotIn(ROUTE_LECTURER, decision["modules"])

    def test_course_prerequisites_routes_to_mysql(self):
        analysis = {
            "domain": DOMAIN_COURSE,
            "intent": "course_prerequisites",
            "course_code": "CSE 302",
            "course_codes": ["CSE 302"],
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis)

        self.assertEqual(decision["route"], ROUTE_COURSE)
        self.assertEqual(decision["data_source"], SOURCE_MYSQL)

    def test_course_by_name_routes_to_mysql(self):
        analysis = {
            "domain": DOMAIN_COURSE,
            "intent": "course_info",
            "course_name": "Hệ điều hành",
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis)

        self.assertEqual(decision["route"], ROUTE_COURSE)
        self.assertEqual(decision["data_source"], SOURCE_MYSQL)

    def test_course_semantic_search_routes_to_qdrant(self):
        analysis = {
            "domain": DOMAIN_COURSE,
            "intent": "course_search",
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis)

        self.assertEqual(decision["route"], ROUTE_COURSE)
        self.assertEqual(decision["modules"], [ROUTE_COURSE])
        self.assertEqual(decision["data_source"], SOURCE_QDRANT)

    def test_course_curriculum_filter_routes_to_mysql(self):
        analysis = {
            "domain": DOMAIN_COURSE,
            "intent": "course_curriculum",
            "major": "Software Engineering",
            "cohort": "K13",
            "is_elective": True,
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis)

        self.assertEqual(decision["route"], ROUTE_COURSE)
        self.assertEqual(decision["data_source"], SOURCE_MYSQL)

    # 2. CÁC CÂU HỎI MIỀN LECTURER (MYSQL vs QDRANT)

    def test_lecturer_contact_routes_to_mysql(self):
        analysis = {
            "domain": DOMAIN_LECTURER,
            "intent": "lecturer_contact",
            "lecturer_name": "Phan Văn Vinh",
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis)

        self.assertEqual(decision["route"], ROUTE_LECTURER)
        self.assertEqual(decision["modules"], [ROUTE_LECTURER])
        self.assertEqual(decision["data_source"], SOURCE_MYSQL)
        self.assertNotIn(ROUTE_COURSE, decision["modules"])

    def test_lecturer_list_routes_to_mysql(self):
        analysis = {
            "domain": DOMAIN_LECTURER,
            "intent": "lecturer_list",
            "major": "Software Engineering",
            "query_type": "list",
            "language": "vi",
        }
        decision = route_query(analysis)

        self.assertEqual(decision["route"], ROUTE_LECTURER)
        self.assertEqual(decision["data_source"], SOURCE_MYSQL)

    def test_lecturer_open_question_routes_to_qdrant(self):
        analysis = {
            "domain": DOMAIN_LECTURER,
            "intent": "lecturer_research",
            "research_areas": ["Natural Language Processing"],
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis)

        self.assertEqual(decision["route"], ROUTE_LECTURER)
        self.assertEqual(decision["data_source"], SOURCE_QDRANT)

    # 3. CÂU HỎI KẾT HỢP (CROSS-MODULE)

    def test_cross_module_routes_to_both_modules_on_mysql(self):
        analysis = {
            "domain": DOMAIN_CROSS_MODULE,
            "intent": "cross_lecturer_course",
            "lecturer_name": "Phan Văn Vinh",
            "course_code": "CSW 480",
            "course_codes": ["CSW 480"],
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis)

        self.assertEqual(decision["route"], ROUTE_CROSS_MODULE)
        self.assertEqual(decision["modules"], [ROUTE_LECTURER, ROUTE_COURSE])
        self.assertEqual(decision["data_source"], SOURCE_MYSQL)

    def test_cross_module_followup_uses_active_lecturer(self):
        # Lượt 1 hỏi thầy A, lượt 2 hỏi "Thầy đó có hướng dẫn CSW 480 không?"
        analysis = {
            "domain": DOMAIN_CROSS_MODULE,
            "intent": "cross_lecturer_course",
            "course_code": "CSW 480",
            "course_codes": ["CSW 480"],
            "is_followup": True,
            "followup_target": "lecturer",
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis, active_lecturer="Phan Văn Vinh")

        self.assertEqual(decision["route"], ROUTE_CROSS_MODULE)
        self.assertEqual(decision["resolved_entities"]["lecturer_name"], "Phan Văn Vinh")
        self.assertEqual(decision["resolved_entities"]["course_code"], "CSW 480")
        self.assertTrue(decision["used_session_context"])

    # 4. NGỮ CẢNH NỐI TIẾP (FOLLOW-UP) & CHỌN GIẢNG VIÊN TRÙNG TÊN

    def test_course_followup_with_active_course(self):
        analysis = {
            "domain": DOMAIN_COURSE,
            "intent": "course_prerequisites",
            "is_followup": True,
            "followup_target": "course",
            "query_type": "other",
            "language": "en",
        }
        decision = route_query(analysis, active_course="CSW 480")

        self.assertEqual(decision["route"], ROUTE_COURSE)
        self.assertEqual(decision["data_source"], SOURCE_MYSQL)
        self.assertEqual(decision["resolved_entities"]["course_code"], "CSW 480")
        self.assertTrue(decision["used_session_context"])

    def test_course_followup_without_context_asks_clarification(self):
        analysis = {
            "domain": DOMAIN_COURSE,
            "intent": "course_prerequisites",
            "is_followup": True,
            "followup_target": "course",
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis, active_course=None)

        self.assertEqual(decision["route"], ROUTE_CLARIFY)
        self.assertEqual(decision["modules"], [])
        self.assertIsNone(decision["data_source"])
        self.assertIn("môn học", decision["clarification_message"].lower())

    def test_pending_lecturer_selection_is_preserved(self):
        # Người dùng trả lời "1" khi đang có danh sách giảng viên trùng tên
        analysis = {
            "domain": DOMAIN_AMBIGUOUS,
            "intent": "ambiguous",
            "query_type": "other",
            "language": "vi",
        }
        decision = route_query(analysis, has_pending_selection=True)

        self.assertEqual(decision["route"], ROUTE_LECTURER)
        self.assertEqual(decision["intent"], "lecturer_selection")
        self.assertTrue(decision["used_session_context"])

    # 5. NGOÀI PHẠM VI, AN TOÀN VÀ MƠ HỒ (KHÔNG GỌI RETRIEVER)

    def test_out_of_scope_never_calls_db(self):
        for intent in ("out_of_scope", "capstone2_advising", "prompt_injection", "greeting"):
            analysis = {
                "domain": DOMAIN_OUT_OF_SCOPE,
                "intent": intent,
                "query_type": "other",
                "language": "vi",
            }
            decision = route_query(analysis)

            self.assertEqual(decision["route"], ROUTE_OUT_OF_SCOPE)
            self.assertEqual(decision["modules"], [])
            self.assertIsNone(decision["data_source"])

    def test_ambiguous_query_requests_clarification(self):
        analysis = {
            "domain": DOMAIN_AMBIGUOUS,
            "intent": "ambiguous",
            "query_type": "other",
            "language": "en",
        }
        decision = route_query(analysis)

        self.assertEqual(decision["route"], ROUTE_CLARIFY)
        self.assertEqual(decision["modules"], [])
        self.assertIsNone(decision["data_source"])
        self.assertIn("clarify", decision["clarification_message"].lower())


if __name__ == "__main__":
    unittest.main()
