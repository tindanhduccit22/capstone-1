"""
Bộ kiểm thử đơn vị (Unit Tests) cho Phase 6 - Lecturer Retrieval Preservation.

Kiểm tra toàn bộ yêu cầu bảo toàn Lecturer RAG:
- Bộ lọc tương thích ngược cho 23 điểm Lecturer cũ chưa có `doc_type` (dùng must_not doc_type='course').
- Đảm bảo không có điểm Course nào lọt vào kết quả Lecturer.
- Xác minh các bản sửa lỗi tiềm ẩn trong `list_lecturers()` (nhiều chunk cùng 1 GV,
  research_areas dạng chuỗi, thiếu parent_doc_id, sắp xếp theo số lĩnh vực khớp).
- Xác minh khớp tên có dấu, không dấu, và danh sách trùng tên (duplicate names).
- Xác minh tra cứu liên hệ (email/SĐT) trực tiếp từ MySQL và fallback Qdrant.

Cách chạy:
    python -m unittest tests/test_lecturer_retriever.py -v
"""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine, text

from app.services.infrastructure import mysql_client
from app.services.retrieval import lecturer_retriever


def _create_lecturer_test_db():
    """Tạo bảng Major và Lecturer mẫu trong bộ nhớ giống data/init.sql."""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE Major (
                major_id INT PRIMARY KEY,
                major_name VARCHAR(100) NOT NULL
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
            INSERT INTO Major VALUES
            (1, 'Software Engineering'),
            (2, 'Data communications and Computer Networks')
        """))
        conn.execute(text("""
            INSERT INTO Lecturer VALUES
            (1, 2, 'Huỳnh Tấn Phước', 'phuoc.huynh@eiu.edu.vn', '0909383432'),
            (2, 2, 'Phan Văn Vinh', 'vinh.phan@eiu.edu.vn', '0918491753'),
            (13, 1, 'Nguyễn Hải Vĩnh Cường', 'cuong.nguyenhaivinh@eiu.edu.vn', ''),
            (15, 1, 'Nguyễn Xuân Cường', 'cuong.nguyenxuan@eiu.edu.vn', '0382453914')
        """))
    return engine


class TestLecturerFilterAndCompatibility(unittest.TestCase):
    """Kiểm tra tương thích ngược cho 23 điểm Lecturer cũ chưa có doc_type."""

    def test_build_search_filter_excludes_course_instead_of_strict_lecturer(self):
        flt = lecturer_retriever.build_search_filter(major="Software Engineering")

        # Phải có must_not doc_type='course'
        self.assertIsNotNone(flt.must_not)
        self.assertEqual(len(flt.must_not), 1)
        self.assertEqual(flt.must_not[0].key, "doc_type")
        self.assertEqual(flt.must_not[0].match.value, "course")

        # Tuyệt đối KHÔNG được thêm must doc_type='lecturer' (sẽ làm mất 23 điểm cũ)
        must_keys = [cond.key for cond in (flt.must or [])]
        self.assertNotIn("doc_type", must_keys)
        self.assertIn("major", must_keys)

    @patch.object(lecturer_retriever.qdrant, "scroll")
    def test_list_lecturers_preserves_legacy_excludes_course_and_merges_chunks(
        self, mock_scroll
    ):
        # Giả lập kết quả trả về gồm:
        # - 2 chunk cùng của giảng viên legacy (không có doc_type), mỗi chunk 1 lĩnh vực khác nhau
        # - 1 giảng viên có research_areas lưu dạng chuỗi (str)
        # - 1 điểm Course giả sử bị lọt -> phải bị chặn hoàn toàn
        mock_scroll.return_value = (
            [
                SimpleNamespace(
                    id="legacy-1a",
                    payload={
                        "parent_doc_id": 2,
                        "lecturer_name": "Phan Văn Vinh",
                        "major": "Data communications and Computer Networks",
                        "research_areas": ["Artificial Intelligence"],
                    },
                ),
                SimpleNamespace(
                    id="legacy-1b",
                    payload={
                        "parent_doc_id": 2,
                        "lecturer_name": "Phan Văn Vinh",
                        "major": None,  # Chunk 2 thiếu major -> không được ghi đè mất major chunk 1
                        "research_areas": ["Machine Learning"],
                    },
                ),
                SimpleNamespace(
                    id="legacy-2",
                    payload={
                        "parent_doc_id": 18,
                        "lecturer_name": "Nguyễn Tiến Tuấn Khiêm",
                        "major": "Software Engineering",
                        "research_areas": "Artificial Intelligence, Computer Vision",
                    },
                ),
                SimpleNamespace(
                    id="course-leak",
                    payload={
                        "doc_type": "course",
                        "course_code": "CSW 480",
                        "lecturer_name": "Fake Course Entry",
                        "research_areas": ["Artificial Intelligence"],
                    },
                ),
            ],
            None,
        )

        result = lecturer_retriever.list_lecturers(
            research_areas=["Artificial Intelligence", "Machine Learning"]
        )

        # Chỉ trả về 2 giảng viên thật, không có điểm Course
        self.assertEqual(len(result), 2)
        names = [item["name"] for item in result]
        self.assertNotIn("Fake Course Entry", names)

        # Phan Văn Vinh khớp đủ cả 2 lĩnh vực từ 2 chunk -> đứng đầu & giữ nguyên major
        self.assertEqual(result[0]["name"], "Phan Văn Vinh")
        self.assertEqual(
            result[0]["major"],
            "Data communications and Computer Networks",
        )
        self.assertEqual(
            result[0]["matched_areas"],
            ["Artificial Intelligence", "Machine Learning"],
        )

        # Giảng viên thứ 2 (research_areas dạng chuỗi) khớp chính xác 1 lĩnh vực
        self.assertEqual(result[1]["name"], "Nguyễn Tiến Tuấn Khiêm")
        self.assertEqual(result[1]["matched_areas"], ["Artificial Intelligence"])

    @patch.object(lecturer_retriever, "list_lecturers")
    def test_resolve_lecturer_name_accents_no_accents_and_duplicates(self, mock_list):
        mock_list.return_value = [
            {"name": "Phan Văn Vinh", "major": "Data communications and Computer Networks", "matched_areas": []},
            {"name": "Nguyễn Hải Vĩnh Cường", "major": "Software Engineering", "matched_areas": []},
            {"name": "Nguyễn Xuân Cường", "major": "Software Engineering", "matched_areas": []},
        ]

        # Khớp tên ngắn có dấu
        self.assertEqual(lecturer_retriever.resolve_lecturer_name("Vinh"), ["Phan Văn Vinh"])

        # Khớp tên không dấu
        self.assertEqual(lecturer_retriever.resolve_lecturer_name("phan van vinh"), ["Phan Văn Vinh"])

        # Trùng tên ("Cường" / "cuong") -> trả đủ cả 2 giảng viên để kích hoạt chọn số thứ tự
        self.assertEqual(
            lecturer_retriever.resolve_lecturer_name("Cường"),
            ["Nguyễn Hải Vĩnh Cường", "Nguyễn Xuân Cường"],
        )
        self.assertEqual(
            lecturer_retriever.resolve_lecturer_name("cuong"),
            ["Nguyễn Hải Vĩnh Cường", "Nguyễn Xuân Cường"],
        )

    @patch.object(lecturer_retriever.qdrant, "query_points")
    @patch.object(lecturer_retriever.openai_client.embeddings, "create")
    def test_retrieve_context_blocks_course_points_even_if_returned(
        self, mock_embed, mock_query_points
    ):
        mock_embed.return_value = SimpleNamespace(
            data=[SimpleNamespace(embedding=[0.1] * 1536)]
        )
        mock_query_points.return_value = SimpleNamespace(
            points=[
                SimpleNamespace(
                    score=0.90,
                    payload={
                        "doc_type": "course",
                        "course_code": "CSW 480",
                        "content": "Môn Đồ án tốt nghiệp KTPM I",
                    },
                ),
                SimpleNamespace(
                    score=0.85,
                    payload={
                        "lecturer_name": "Phan Văn Vinh",
                        "content": "Giảng viên Phan Văn Vinh nghiên cứu về AI.",
                    },
                ),
            ]
        )

        context = lecturer_retriever.retrieve_context("Giảng viên Phan Văn Vinh")
        self.assertIn("Phan Văn Vinh", context)
        self.assertNotIn("Đồ án tốt nghiệp", context)


class TestLecturerContactMySQLAndFallback(unittest.TestCase):
    """Kiểm tra tra cứu liên hệ (email/SĐT) từ MySQL và fallback Qdrant."""

    def setUp(self):
        self.engine = _create_lecturer_test_db()
        self.engine_patcher = patch.object(mysql_client, "get_engine", return_value=self.engine)
        self.engine_patcher.start()

    def tearDown(self):
        self.engine_patcher.stop()
        self.engine.dispose()

    def test_contact_lookup_reads_directly_from_mysql_when_configured(self):
        with patch.dict(os.environ, {"DATABASE_URL": "sqlite:///:memory:"}):
            contact = lecturer_retriever.get_lecturer_contact_from_mysql("phan van vinh")
            self.assertIsNotNone(contact)
            self.assertEqual(contact["email"], "vinh.phan@eiu.edu.vn")
            self.assertEqual(contact["phone"], "0918491753")
            self.assertEqual(contact["source"], "mysql")

            owners = lecturer_retriever.find_contact_owner_names(
                email="phuoc.huynh@eiu.edu.vn",
                phone="",
            )
            self.assertEqual(owners, ["Huỳnh Tấn Phước"])

    @patch.object(lecturer_retriever.qdrant, "scroll")
    def test_find_contact_owner_falls_back_to_qdrant_without_database_url(
        self, mock_scroll
    ):
        mock_scroll.return_value = (
            [
                SimpleNamespace(
                    payload={"lecturer_name": "Phan Văn Vinh"}
                )
            ],
            None,
        )

        with patch.dict(os.environ, {"DATABASE_URL": ""}):
            owners = lecturer_retriever.find_contact_owner_names(
                email="vinh.phan@eiu.edu.vn",
                phone="",
            )
            self.assertEqual(owners, ["Phan Văn Vinh"])
            mock_scroll.assert_called_once()


if __name__ == "__main__":
    unittest.main()
