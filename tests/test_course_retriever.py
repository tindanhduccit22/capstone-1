"""
Bộ kiểm thử đơn vị (Unit Tests) cho Phase 4 - Course Retrieval (MySQL + Qdrant).

Cách kiểm thử:
- Phần MySQL: tạo bản sao cấu trúc bảng rút gọn trong bộ nhớ (SQLite in-memory)
  chứa dữ liệu mẫu giống hệt data/init.sql (CSW 480, STAT 101, CSE 201, CSE 100,
  LNGS-J101, Project, Lecturer...) để chạy kiểm chứng câu SQL thật mà không đụng DB thật.
- Phần Qdrant: giả lập phản hồi Embedding & Qdrant để kiểm tra bộ lọc bắt buộc
  doc_type='course', khử trùng theo course_code, và ngưỡng score_threshold.

Cách chạy:
    python -m unittest tests/test_course_retriever.py -v
"""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine, text

from app.services.conversation.query_router import ROUTE_COURSE, SOURCE_MYSQL, SOURCE_QDRANT
from app.services.infrastructure import mysql_client
from app.services.retrieval import course_retriever


def _create_test_db_engine():
    """Tạo database mẫu trong bộ nhớ có schema và dữ liệu khớp với data/init.sql."""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE Major (
                major_id INT PRIMARY KEY,
                major_name VARCHAR(100) NOT NULL
            )
        """))
        conn.execute(text("""
            CREATE TABLE Course (
                course_code VARCHAR(10) PRIMARY KEY,
                course_name VARCHAR(255) NOT NULL,
                credits INT NOT NULL,
                ielts_requirement VARCHAR(20)
            )
        """))
        conn.execute(text("""
            CREATE TABLE Curriculum (
                curriculum_id INT PRIMARY KEY,
                major_id INT NOT NULL,
                cohort VARCHAR(10) NOT NULL,
                total_credits INT NOT NULL
            )
        """))
        conn.execute(text("""
            CREATE TABLE CurriculumGroup (
                group_id INT PRIMARY KEY,
                curriculum_id INT NOT NULL,
                block VARCHAR(100) NOT NULL,
                group_name VARCHAR(100) NOT NULL,
                is_elective INT NOT NULL,
                min_credits INT,
                display_order INT NOT NULL,
                rule_note VARCHAR(255)
            )
        """))
        conn.execute(text("""
            CREATE TABLE CurriculumCourse (
                group_id INT NOT NULL,
                course_code VARCHAR(10) NOT NULL,
                display_order INT NOT NULL
            )
        """))
        conn.execute(text("""
            CREATE TABLE CoursePrerequisite (
                course_code VARCHAR(10) NOT NULL,
                required_code VARCHAR(10) NOT NULL,
                option_group INT NOT NULL,
                kind VARCHAR(20) NOT NULL
            )
        """))
        conn.execute(text("""
            CREATE TABLE Lecturer (
                lecturer_id INT PRIMARY KEY,
                major_id INT NOT NULL,
                lecturer_name VARCHAR(255) NOT NULL,
                email VARCHAR(255) NOT NULL,
                phone_number VARCHAR(15)
            )
        """))
        conn.execute(text("""
            CREATE TABLE Project (
                project_id INT PRIMARY KEY,
                project_code VARCHAR(10) NOT NULL,
                project_name VARCHAR(100) NOT NULL,
                major_id INT NOT NULL
            )
        """))
        conn.execute(text("""
            CREATE TABLE LecturerProject (
                lecturer_id INT NOT NULL,
                project_id INT NOT NULL,
                major_id INT NOT NULL
            )
        """))

        # Dữ liệu mẫu khớp data/init.sql
        conn.execute(text("""
            INSERT INTO Major VALUES
            (1, 'Software Engineering'),
            (2, 'Data communications and Computer Networks')
        """))
        conn.execute(text("""
            INSERT INTO Curriculum VALUES
            (1, 1, 'K13', 180),
            (2, 2, 'K13', 180)
        """))
        conn.execute(text("""
            INSERT INTO Course VALUES
            ('CSE 100', 'Nhập môn công nghệ thông tin', 4, NULL),
            ('CSE 201', 'Cấu trúc dữ liệu và giải thuật', 4, NULL),
            ('CSE 302', 'Hệ điều hành', 4, NULL),
            ('CSW 303', 'Kỹ thuật phần mềm', 4, NULL),
            ('CSW 306', 'Lập trình back-end', 4, NULL),
            ('CSW 309', 'Phân tích & thiết kế hệ thống thông tin', 4, NULL),
            ('CSW 480', 'Đồ án tốt nghiệp KTPM I', 2, NULL),
            ('CSW 481', 'Đồ án tốt nghiệp KTPM II', 4, NULL),
            ('MATH 103', 'Đại số tuyến tính', 4, NULL),
            ('MATH 111', 'Giải tích I', 4, NULL),
            ('STAT 101', 'Xác suất thống kê I', 4, NULL),
            ('LNGS-J101', 'Tiếng Nhật 1', 4, 'IELTS 6.0')
        """))
        conn.execute(text("""
            INSERT INTO CurriculumGroup VALUES
            (8,  1, 'ADVANCED PROGRAM', 'Foundation Core', 0, NULL, 8, NULL),
            (9,  1, 'ADVANCED PROGRAM', 'Advanced CIT core', 0, NULL, 9, NULL),
            (14, 1, 'ADVANCED PROGRAM', 'Capstone Project - 10 Credits', 0, NULL, 14, NULL),
            (25, 2, 'ADVANCED PROGRAM', 'Concentration: Quản trị Mạng máy tính và truyền thông', 1, 12, 11, NULL)
        """))
        # Lưu ý: CSW 306 là bắt buộc ở ngành SE (group 9), nhưng là tự chọn ở ngành CNDC (group 25)
        conn.execute(text("""
            INSERT INTO CurriculumCourse VALUES
            (8,  'CSE 100', 1),
            (8,  'CSE 201', 5),
            (8,  'CSE 302', 11),
            (9,  'CSW 306', 3),
            (9,  'CSW 309', 5),
            (14, 'CSW 480', 1),
            (14, 'CSW 481', 2),
            (25, 'CSW 306', 10)
        """))
        # CSW 480: CSW 306 (group 1) AND CSW 309 (group 2)
        # STAT 101: MATH 103 (group 1) OR MATH 111 (group 1)
        # CSW 303 & CSW 306 dùng để test quan hệ ngược từ CSE 201
        conn.execute(text("""
            INSERT INTO CoursePrerequisite VALUES
            ('CSW 480', 'CSW 306', 1, 'PREREQUISITE'),
            ('CSW 480', 'CSW 309', 2, 'PREREQUISITE'),
            ('STAT 101', 'MATH 103', 1, 'PREREQUISITE'),
            ('STAT 101', 'MATH 111', 1, 'PREREQUISITE'),
            ('CSW 303', 'CSE 201', 1, 'PREREQUISITE'),
            ('CSW 481', 'CSW 480', 1, 'PREREQUISITE')
        """))
        conn.execute(text("""
            INSERT INTO Lecturer VALUES
            (6, 1, 'Phạm Đại Xuân', 'xuan.phamdai@eiu.edu.vn', '0909156924'),
            (7, 1, 'Hà Minh Ngọc', 'ngoc.ha@eiu.edu.vn', '0908003888')
        """))
        conn.execute(text("""
            INSERT INTO Project VALUES
            (7, 'CSW 480', 'Capstone project 1', 1)
        """))
        conn.execute(text("""
            INSERT INTO LecturerProject VALUES
            (6, 7, 1),
            (7, 7, 1)
        """))
    return engine


class TestCourseRetrieverMySQL(unittest.TestCase):
    """Kiểm tra toàn bộ nhánh truy vấn chính xác từ MySQL."""

    def setUp(self):
        self.engine = _create_test_db_engine()
        self.engine_patcher = patch.object(mysql_client, "get_engine", return_value=self.engine)
        self.engine_patcher.start()

    def tearDown(self):
        self.engine_patcher.stop()
        self.engine.dispose()

    def test_exact_code_lookup_normalizes_input_and_returns_and_prerequisites(self):
        # Viết mã không chuẩn "csw-480" vẫn tìm đúng "CSW 480"
        course = course_retriever.retrieve_course_by_code("csw-480")
        self.assertIsNotNone(course)
        self.assertEqual(course["course_code"], "CSW 480")
        self.assertEqual(course["credits"], 2)
        self.assertEqual(course["source"], SOURCE_MYSQL)
        self.assertEqual(course["citation"], "MySQL:Course:CSW 480")

        # Kiểm tra 2 option_group riêng biệt (CSW 306 AND CSW 309)
        self.assertEqual(len(course["prerequisite_groups"]), 2)
        self.assertEqual(course["prerequisite_groups"][0]["option_group"], 1)
        self.assertEqual(course["prerequisite_groups"][0]["required_courses"][0]["required_code"], "CSW 306")
        self.assertEqual(course["prerequisite_groups"][1]["option_group"], 2)
        self.assertEqual(course["prerequisite_groups"][1]["required_courses"][0]["required_code"], "CSW 309")

    def test_exact_code_or_prerequisites_and_special_lngs_code(self):
        # STAT 101 có 1 option_group gồm 2 môn thay thế (MATH 103 OR MATH 111)
        stat = course_retriever.retrieve_course_by_code("stat101")
        self.assertIsNotNone(stat)
        self.assertEqual(len(stat["prerequisite_groups"]), 1)
        codes = [item["required_code"] for item in stat["prerequisite_groups"][0]["required_courses"]]
        self.assertEqual(codes, ["MATH 103", "MATH 111"])

        # Mã môn ngoại ngữ LNGS-J101 có yêu cầu IELTS 6.0
        jp = course_retriever.retrieve_course_by_code("lngs j101")
        self.assertIsNotNone(jp)
        self.assertEqual(jp["course_code"], "LNGS-J101")
        self.assertEqual(jp["ielts_requirement"], "IELTS 6.0")

    def test_distinguish_no_prerequisite_vs_unknown_course(self):
        # CSE 100 có thật trong bảng Course nhưng không có tiên quyết
        cse100 = course_retriever.retrieve_course_by_code("CSE 100")
        self.assertIsNotNone(cse100)
        self.assertEqual(cse100["prerequisite_groups"], [])

        # CSW 999 không tồn tại -> trả về None (và nằm trong missing_codes)
        found, missing = course_retriever.retrieve_courses_by_codes(["CSE 100", "CSW 999"])
        self.assertEqual([c["course_code"] for c in found], ["CSE 100"])
        self.assertEqual(missing, ["CSW 999"])

    def test_search_by_name_vietnamese_with_and_without_accents_and_ambiguity(self):
        # Tìm không dấu khớp 1 môn duy nhất
        os_courses = course_retriever.retrieve_courses_by_name("he dieu hanh")
        self.assertEqual(len(os_courses), 1)
        self.assertEqual(os_courses[0]["course_code"], "CSE 302")

        # Tên chung trùng nhiều môn ("do an tot nghiep") -> trả nhiều kết quả để nhận biết mơ hồ
        capstone_courses = course_retriever.retrieve_courses_by_name("do an tot nghiep")
        self.assertEqual(len(capstone_courses), 2)
        self.assertEqual(
            [c["course_code"] for c in capstone_courses],
            ["CSW 480", "CSW 481"],
        )

    def test_filter_courses_preserves_major_specific_elective_status(self):
        # CSW 306 là bắt buộc (is_elective=False) ở Software Engineering
        se_required = course_retriever.retrieve_courses_by_filters(
            major="Software Engineering",
            cohort="K13",
            is_elective=False,
        )
        se_codes = [c["course_code"] for c in se_required]
        self.assertIn("CSW 306", se_codes)

        # Nhưng CSW 306 là tự chọn (is_elective=True) ở CNDC
        cndc_elective = course_retriever.retrieve_courses_by_filters(
            major="Data communications and Computer Networks",
            cohort="K13",
            is_elective=True,
        )
        self.assertEqual([c["course_code"] for c in cndc_elective], ["CSW 306"])
        self.assertTrue(cndc_elective[0]["curricula"][0]["is_elective"])

    def test_dependent_courses_and_project_supervisors(self):
        # CSE 201 mở khóa CSW 303
        rel = course_retriever.retrieve_dependent_courses("CSE 201")
        self.assertIsNotNone(rel["course"])
        self.assertEqual([d["course_code"] for d in rel["dependent_courses"]], ["CSW 303"])

        # CSW 480 có 2 giảng viên hướng dẫn trong bảng Project / LecturerProject
        sup = course_retriever.retrieve_course_supervisors("CSW 480")
        self.assertIsNotNone(sup["course"])
        self.assertEqual(
            [item["lecturer_name"] for item in sup["supervisors"]],
            ["Hà Minh Ngọc", "Phạm Đại Xuân"],
        )

        # Môn thường (CSE 302) không có trong bảng Project -> trả rỗng (không bịa)
        sup_none = course_retriever.retrieve_course_supervisors("CSE 302")
        self.assertIsNotNone(sup_none["course"])
        self.assertEqual(sup_none["supervisors"], [])

    @patch.object(course_retriever, "retrieve_course_context")
    def test_retrieve_course_data_mysql_never_calls_qdrant(self, mock_qdrant_search):
        decision = {
            "route": ROUTE_COURSE,
            "data_source": SOURCE_MYSQL,
            "intent": "course_credits",
            "resolved_entities": {"course_code": "CSW 480", "course_codes": ["CSW 480"]},
        }
        result = course_retriever.retrieve_course_data("CSW 480 mấy tín chỉ?", decision)

        mock_qdrant_search.assert_not_called()
        self.assertEqual(result["source"], SOURCE_MYSQL)
        self.assertEqual(result["strategy"], "exact_code")
        self.assertTrue(result["found"])
        self.assertEqual(result["courses"][0]["course_code"], "CSW 480")


class TestCourseRetrieverQdrant(unittest.TestCase):
    """Kiểm tra nhánh tìm kiếm ngữ nghĩa trên Qdrant (giả lập OpenAI + Qdrant)."""

    @patch.object(course_retriever.qdrant, "query_points")
    @patch.object(course_retriever.openai_client.embeddings, "create")
    def test_semantic_search_filters_doc_type_dedups_and_applies_threshold(
        self, mock_embed, mock_query_points
    ):
        mock_embed.return_value = SimpleNamespace(
            data=[SimpleNamespace(embedding=[0.1] * 1536)]
        )
        # Giả lập 4 point trả về: 1 trùng mã môn, 1 điểm dưới ngưỡng 0.40, 2 môn hợp lệ
        mock_query_points.return_value = SimpleNamespace(
            points=[
                SimpleNamespace(
                    id="p1",
                    score=0.82,
                    payload={
                        "doc_type": "course",
                        "course_code": "CSW 330",
                        "course_name": "Trí tuệ nhân tạo",
                        "credits": 4,
                        "source_id": "course:CSW 330",
                        "chunk_id": "course:CSW 330_chunk_0",
                        "content": "Môn Trí tuệ nhân tạo có mã môn học là CSW 330.",
                    },
                ),
                SimpleNamespace(
                    id="p2",
                    score=0.79,
                    payload={
                        "doc_type": "course",
                        "course_code": "CSW 330",  # Trùng mã môn -> phải bị loại
                        "course_name": "Trí tuệ nhân tạo",
                        "source_id": "course:CSW 330",
                        "chunk_id": "course:CSW 330_chunk_1",
                        "content": "Chunk 2 của CSW 330.",
                    },
                ),
                SimpleNamespace(
                    id="p3",
                    score=0.68,
                    payload={
                        "doc_type": "course",
                        "course_code": "CSW 332",
                        "course_name": "Máy học và ứng dụng",
                        "credits": 4,
                        "source_id": "course:CSW 332",
                        "chunk_id": "course:CSW 332_chunk_0",
                        "content": "Môn Máy học và ứng dụng có mã môn học là CSW 332.",
                    },
                ),
                SimpleNamespace(
                    id="p4",
                    score=0.25,  # Dưới ngưỡng 0.40 -> phải bị loại
                    payload={
                        "doc_type": "course",
                        "course_code": "ART 101",
                        "course_name": "Nghệ thuật",
                        "source_id": "course:ART 101",
                        "chunk_id": "course:ART 101_chunk_0",
                        "content": "Môn Nghệ thuật.",
                    },
                ),
            ]
        )

        hits = course_retriever.retrieve_course_context(
            "Các môn liên quan đến trí tuệ nhân tạo",
            top_k=3,
            score_threshold=0.40,
        )

        # Xác nhận bắt buộc có filter doc_type == "course"
        called_filter = mock_query_points.call_args.kwargs["query_filter"]
        self.assertEqual(len(called_filter.must), 1)
        self.assertEqual(called_filter.must[0].key, "doc_type")
        self.assertEqual(called_filter.must[0].match.value, "course")

        # Chỉ giữ 2 môn đạt ngưỡng và không trùng mã môn
        self.assertEqual([h["course_code"] for h in hits], ["CSW 330", "CSW 332"])
        self.assertEqual(hits[0]["source"], SOURCE_QDRANT)
        self.assertIn("Qdrant:", hits[0]["citation"])

    @patch.object(mysql_client, "get_course_by_code")
    @patch.object(course_retriever, "retrieve_course_context", return_value=[])
    def test_retrieve_course_data_qdrant_never_calls_mysql(
        self, mock_qdrant_search, mock_mysql
    ):
        decision = {
            "route": ROUTE_COURSE,
            "data_source": SOURCE_QDRANT,
            "intent": "course_search",
            "resolved_entities": {},
        }
        result = course_retriever.retrieve_course_data("Các môn về vũ trụ học", decision)

        mock_mysql.assert_not_called()
        mock_qdrant_search.assert_called_once()
        self.assertEqual(result["source"], SOURCE_QDRANT)
        self.assertEqual(result["strategy"], "semantic_search")
        self.assertFalse(result["found"])


if __name__ == "__main__":
    unittest.main()
