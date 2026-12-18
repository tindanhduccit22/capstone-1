"""
Bộ kiểm thử hội thoại nhiều lượt (Multi-turn Conversation Tests) cho Phase 9.

Kiểm tra đầy đủ các kịch bản trong tài liệu Handover Phase 9:
- Hội thoại A (Course -> Follow-up): "How many credits does CSW 480 have?" -> "What are its prerequisites?"
- Follow-up cùng nhóm: "CSW 480 có bao nhiêu tín chỉ?" -> "Còn môn nào cùng nhóm không?"
- Hội thoại B (Lecturer -> Cross-module follow-up): nhớ Lecturer A -> "Does this lecturer supervise CSW 480?"
- Chuyển chủ đề & tách biệt active_course / active_lecturer không xung đột nhau.
- Hết hạn TTL (stale context) -> hỏi lại thay vì dùng ngữ cảnh cũ.

Cách chạy:
    python -m unittest tests/test_multi_turn.py -v
"""

import unittest
from time import monotonic
from unittest.mock import patch

from sqlalchemy import create_engine, text

from app.services import chat_service, chat_state
from app.services.conversation.query_analyzer import analyze_query_offline
from app.services.infrastructure import mysql_client


def _create_multiturn_db():
    """Tạo database mẫu trong bộ nhớ khớp data/init.sql cho kiểm thử multi-turn end-to-end."""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE Major (major_id INT PRIMARY KEY, major_name VARCHAR(100))"))
        conn.execute(text("CREATE TABLE Course (course_code VARCHAR(10) PRIMARY KEY, course_name VARCHAR(255), credits INT, ielts_requirement VARCHAR(20))"))
        conn.execute(text("CREATE TABLE Curriculum (curriculum_id INT PRIMARY KEY, major_id INT, cohort VARCHAR(10), total_credits INT)"))
        conn.execute(text("CREATE TABLE CurriculumGroup (group_id INT PRIMARY KEY, curriculum_id INT, block VARCHAR(100), group_name VARCHAR(100), is_elective INT, min_credits INT, display_order INT, rule_note VARCHAR(255))"))
        conn.execute(text("CREATE TABLE CurriculumCourse (group_id INT, course_code VARCHAR(10), display_order INT)"))
        conn.execute(text("CREATE TABLE CoursePrerequisite (course_code VARCHAR(10), required_code VARCHAR(10), option_group INT, kind VARCHAR(20))"))
        conn.execute(text("CREATE TABLE Lecturer (lecturer_id INT PRIMARY KEY, major_id INT, lecturer_name VARCHAR(255), email VARCHAR(255), phone_number VARCHAR(15))"))
        conn.execute(text("CREATE TABLE Project (project_id INT PRIMARY KEY, project_code VARCHAR(10), project_name VARCHAR(100), major_id INT)"))
        conn.execute(text("CREATE TABLE LecturerProject (lecturer_id INT, project_id INT, major_id INT)"))

        conn.execute(text("INSERT INTO Major VALUES (1, 'Software Engineering'), (2, 'Data communications and Computer Networks')"))
        conn.execute(text("INSERT INTO Curriculum VALUES (1, 1, 'K13', 180), (2, 2, 'K13', 180)"))
        conn.execute(text("""
            INSERT INTO Course VALUES
            ('CSE 302', 'Hệ điều hành', 4, NULL),
            ('CSW 306', 'Lập trình back-end', 4, NULL),
            ('CSW 309', 'Phân tích & thiết kế hệ thống thông tin', 4, NULL),
            ('CSW 480', 'Đồ án tốt nghiệp KTPM I', 2, NULL),
            ('CSW 481', 'Đồ án tốt nghiệp KTPM II', 4, NULL),
            ('CSW 482', 'Đồ án tốt nghiệp KTPM III', 4, NULL)
        """))
        conn.execute(text("""
            INSERT INTO CurriculumGroup VALUES
            (8, 1, 'ADVANCED PROGRAM', 'Foundation Core', 0, NULL, 8, NULL),
            (14, 1, 'ADVANCED PROGRAM', 'Capstone Project - 10 Credits', 0, NULL, 14, NULL)
        """))
        conn.execute(text("""
            INSERT INTO CurriculumCourse VALUES
            (8, 'CSE 302', 11),
            (14, 'CSW 480', 1),
            (14, 'CSW 481', 2),
            (14, 'CSW 482', 3)
        """))
        conn.execute(text("""
            INSERT INTO CoursePrerequisite VALUES
            ('CSW 480', 'CSW 306', 1, 'PREREQUISITE'),
            ('CSW 480', 'CSW 309', 2, 'PREREQUISITE')
        """))
        conn.execute(text("""
            INSERT INTO Lecturer VALUES
            (6, 1, 'Phạm Đại Xuân', 'xuan.phamdai@eiu.edu.vn', '0909156924'),
            (2, 2, 'Phan Văn Vinh', 'vinh.phan@eiu.edu.vn', '0918491753')
        """))
        conn.execute(text("INSERT INTO Project VALUES (7, 'CSW 480', 'Capstone project 1', 1)"))
        conn.execute(text("INSERT INTO LecturerProject VALUES (6, 7, 1)"))
    return engine


class TestMultiTurnConversation(unittest.TestCase):
    """Kiểm tra hội thoại nhiều lượt end-to-end cho Course, Lecturer và Cross-module."""

    def setUp(self):
        self.session_id = "session-phase9-test"
        chat_state.clear_active_course(self.session_id)
        chat_state.clear_active_lecturer(self.session_id)
        chat_state.clear_pending_selection(self.session_id)

        self.engine = _create_multiturn_db()
        self.engine_patcher = patch.object(mysql_client, "get_engine", return_value=self.engine)
        self.engine_patcher.start()

    def tearDown(self):
        self.engine_patcher.stop()
        self.engine.dispose()
        chat_state.clear_active_course(self.session_id)
        chat_state.clear_active_lecturer(self.session_id)
        chat_state.clear_pending_selection(self.session_id)

    def _ask(self, query: str) -> str:
        analysis = analyze_query_offline(query)
        return "".join(
            chat_service.generate_answer_stream(
                query=query,
                filters=analysis,
                session_id=self.session_id,
            )
        )

    def test_conversation_a_english_course_followup_prerequisites(self):
        # Lượt 1: hỏi tín chỉ CSW 480 -> hệ thống phải nhớ active_course = "CSW 480"
        ans1 = self._ask("How many credits does CSW 480 have?")
        self.assertIn("2 credits", ans1)
        self.assertEqual(chat_state.get_active_course(self.session_id), "CSW 480")

        # Lượt 2: hỏi nối tiếp "What are its prerequisites?" -> tự hiểu là CSW 480
        ans2 = self._ask("What are its prerequisites?")
        self.assertIn("CSW 480", ans2)
        self.assertIn("CSW 306 AND CSW 309", ans2)

    def test_course_followup_same_group_courses(self):
        # Lượt 1: hỏi CSW 480
        self._ask("CSW 480 có bao nhiêu tín chỉ?")
        self.assertEqual(chat_state.get_active_course(self.session_id), "CSW 480")

        # Lượt 2: hỏi "Còn môn nào cùng nhóm không?" -> trả về CSW 481 và CSW 482
        ans2 = self._ask("Còn môn nào cùng nhóm không?")
        self.assertIn("Capstone Project - 10 Credits", ans2)
        self.assertIn("CSW 481", ans2)
        self.assertIn("CSW 482", ans2)
        self.assertNotIn("1. CSW 480", ans2)

    def test_conversation_b_lecturer_then_cross_module_followup(self):
        # Giả lập lượt 1 đã ghi nhớ giảng viên đang hỏi là Phạm Đại Xuân
        chat_state.remember_active_lecturer(self.session_id, "Phạm Đại Xuân")

        # Lượt 2: hỏi nối tiếp Cross-module "Does this lecturer supervise CSW 480?"
        ans = self._ask("Does this lecturer supervise CSW 480?")
        self.assertIn("Yes.", ans)
        self.assertIn("Phạm Đại Xuân", ans)
        self.assertIn("CSW 480", ans)

        # Kiểm tra cả hai ngữ cảnh đều được giữ song song không xung đột
        self.assertEqual(chat_state.get_active_lecturer(self.session_id), "Phạm Đại Xuân")
        self.assertEqual(chat_state.get_active_course(self.session_id), "CSW 480")

    def test_topic_change_updates_active_course_without_erasing_active_lecturer(self):
        chat_state.remember_active_lecturer(self.session_id, "Phạm Đại Xuân")

        # Lượt 1: hỏi CSW 480
        self._ask("CSW 480 mấy tín chỉ?")
        self.assertEqual(chat_state.get_active_course(self.session_id), "CSW 480")

        # Lượt 2: đổi chủ đề sang CSE 302
        ans2 = self._ask("CSE 302 có bao nhiêu tín chỉ?")
        self.assertIn("4 tín chỉ", ans2)
        self.assertEqual(chat_state.get_active_course(self.session_id), "CSE 302")
        # Ngữ cảnh giảng viên vẫn còn nguyên không bị xung đột
        self.assertEqual(chat_state.get_active_lecturer(self.session_id), "Phạm Đại Xuân")

        # Lượt 3: hỏi kết hợp cả hai ("Thầy đó có hướng dẫn môn này không?")
        # -> đối chiếu Phạm Đại Xuân với CSE 302 (môn thường chưa có phân công giảng dạy)
        ans3 = self._ask("Thầy đó có hướng dẫn môn này không?")
        self.assertIn("CSE 302", ans3)
        self.assertIn("chưa có dữ liệu phân công giảng dạy", ans3.lower())

    def test_expired_course_context_requests_clarification(self):
        chat_state.remember_active_course(self.session_id, "CSW 480")
        # Giả lập ngữ cảnh đã quá hạn TTL 10 phút
        chat_state.ACTIVE_COURSES[self.session_id]["expires_at"] = monotonic() - 1

        self.assertIsNone(chat_state.get_active_course(self.session_id))

        ans = self._ask("Môn đó có bao nhiêu tín chỉ?")
        self.assertIn("môn học nào", ans.lower())


if __name__ == "__main__":
    unittest.main()
