"""
Bộ kiểm thử đơn vị (Unit Tests) cho Course Source Citation (Manifest + Provenance Validation).

Kiểm tra:
- Đọc và xác thực cấu trúc Course source manifest (hợp lệ với URL HTTPS hoặc source_url=null).
- Từ chối các manifest sai chuẩn (sai version, trùng ID, sai source_type, URL http/chứa mật khẩu,
  trường không thuộc COURSE_FIELDS, dùng khóa cũ name/url).
- Khớp phạm vi khóa học & chuyên ngành (`cohorts`, `majors`) để không trích dẫn tài liệu không liên quan.
- Đối chiếu `verified_fields` theo đúng các trường được dùng trong câu trả lời (`filter_verified_course_sources`).
- Chế độ fallback an toàn khi thiếu file manifest: trả lời bình thường, không crash và không bịa nguồn.

Cách chạy:
    python -m unittest tests/test_course_source_manifest.py -v
"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.conversation.query_router import SOURCE_MYSQL
from app.services.domain import course_source_manifest
from app.services.domain.course_source_manifest import (
    CourseManifestValidationError,
    build_citation_footer,
    filter_verified_course_sources,
    format_course_citation_labels,
    get_sources_for_course,
    load_course_manifest,
    load_course_manifest_safe,
    validate_course_manifest,
)
from app.services.generation import course_answer_generator
from app.services.retrieval import course_retriever


def _sample_manifest_payload(source_url: str | None = None) -> dict:
    """Tạo dữ liệu manifest hợp lệ dùng chung cho các test case."""
    return {
        "manifest_version": 1,
        "source_documents": [
            {
                "source_document_id": "cit-k13-audit",
                "source_name": "CIT Audit Report K13 (cit_audit_k13.xlsx)",
                "source_type": "curriculum_audit_excel",
                "source_url": source_url,
                "cohorts": ["K13"],
                "majors": ["Software Engineering", "Data communications and Computer Networks"],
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


class TestCourseSourceManifestValidation(unittest.TestCase):
    """Kiểm tra validate và load file Course source manifest."""

    def test_validate_accepts_null_url_and_valid_https_url(self):
        validated_null = validate_course_manifest(_sample_manifest_payload(source_url=None))
        self.assertEqual(validated_null["manifest_version"], 1)
        self.assertIsNone(validated_null["source_documents"][0]["source_url"])

        https_url = "https://cit.eiu.edu.vn/curriculum/k13"
        validated_https = validate_course_manifest(_sample_manifest_payload(source_url=https_url))
        self.assertEqual(validated_https["source_documents"][0]["source_url"], https_url)

    def test_validate_rejects_invalid_manifest_structures(self):
        # 1. Sai manifest_version
        bad_version = _sample_manifest_payload()
        bad_version["manifest_version"] = 2
        with self.assertRaises(CourseManifestValidationError):
            validate_course_manifest(bad_version)

        # 2. source_documents rỗng
        with self.assertRaises(CourseManifestValidationError):
            validate_course_manifest({"manifest_version": 1, "source_documents": []})

        # 3. Trùng source_document_id
        dup_docs = _sample_manifest_payload()
        dup_docs["source_documents"].append(dict(dup_docs["source_documents"][0]))
        with self.assertRaises(CourseManifestValidationError):
            validate_course_manifest(dup_docs)

        # 4. source_type không hỗ trợ
        bad_type = _sample_manifest_payload()
        bad_type["source_documents"][0]["source_type"] = "random_blog"
        with self.assertRaises(CourseManifestValidationError):
            validate_course_manifest(bad_type)

        # 5. URL dùng HTTP không an toàn hoặc có chứa username:password
        bad_http = _sample_manifest_payload(source_url="http://cit.eiu.edu.vn/k13")
        with self.assertRaises(CourseManifestValidationError):
            validate_course_manifest(bad_http)

        bad_creds = _sample_manifest_payload(source_url="https://user:secret@cit.eiu.edu.vn/k13")
        with self.assertRaises(CourseManifestValidationError):
            validate_course_manifest(bad_creds)

        # 6. verified_fields chứa trường không thuộc COURSE_FIELDS
        bad_field = _sample_manifest_payload()
        bad_field["source_documents"][0]["verified_fields"] = ["course_code", "lecturer_phone"]
        with self.assertRaises(CourseManifestValidationError):
            validate_course_manifest(bad_field)

        # 7. Dùng khóa cũ 'name' hoặc 'url'
        legacy_key = _sample_manifest_payload()
        legacy_key["source_documents"][0]["name"] = "Old Name"
        with self.assertRaises(CourseManifestValidationError):
            validate_course_manifest(legacy_key)

    def test_load_from_file_and_safe_fallback_when_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            valid_file = Path(tmpdir) / "course_source_manifest.json"
            valid_file.write_text(
                json.dumps(_sample_manifest_payload(), ensure_ascii=False),
                encoding="utf-8",
            )
            loaded = load_course_manifest(valid_file)
            self.assertEqual(len(loaded["source_documents"]), 1)

            missing_file = Path(tmpdir) / "does_not_exist.json"
            with self.assertRaises(CourseManifestValidationError):
                load_course_manifest(missing_file)
            self.assertIsNone(load_course_manifest_safe(missing_file))


class TestCourseSourceScopeAndProvenanceFiltering(unittest.TestCase):
    """Kiểm tra gắn nguồn theo phạm vi khóa/ngành và lọc đúng verified_fields."""

    def test_scope_matching_avoids_citing_unrelated_cohort_or_major(self):
        manifest = validate_course_manifest(_sample_manifest_payload())

        k13_se_course = {
            "course_code": "CSW 480",
            "curricula": [{"cohort": "K13", "major": "Software Engineering"}],
        }
        k14_other_course = {
            "course_code": "MGT 101",
            "curricula": [{"cohort": "K14", "major": "Business Administration"}],
        }

        matched = get_sources_for_course(k13_se_course, manifest)
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["source_document_id"], "cit-k13-audit")

        unmatched = get_sources_for_course(k14_other_course, manifest)
        self.assertEqual(unmatched, [])

    def test_filter_verified_fields_and_format_citation_labels(self):
        partial_source = {
            "source_document_id": "credits-only-doc",
            "source_name": "Bảng tín chỉ CIT",
            "source_type": "official_curriculum_document",
            "source_url": "https://cit.eiu.edu.vn/credits",
            "verified_fields": ["course_code", "course_name", "credits"],
        }
        full_source = {
            "source_document_id": "cit-k13-audit",
            "source_name": "CIT Audit Report K13 (cit_audit_k13.xlsx)",
            "source_type": "curriculum_audit_excel",
            "source_url": None,
            "verified_fields": ["course_code", "course_name", "credits", "prerequisite_groups"],
        }

        # Hỏi điều kiện tiên quyết -> chỉ nguồn có verified_fields chứa 'prerequisite_groups' mới được trích dẫn
        verified = filter_verified_course_sources(
            [partial_source, full_source],
            ["course_code", "course_name", "prerequisite_groups"],
        )
        self.assertEqual([s["source_document_id"] for s in verified], ["cit-k13-audit"])

        # Hỏi số tín chỉ -> cả 2 nguồn đều hợp lệ, định dạng có URL và không URL đúng chuẩn
        courses = [
            {"course_code": "CSW 480", "sources": [partial_source, full_source]},
            {"course_code": "CSW 306", "sources": [full_source]},
        ]
        labels = format_course_citation_labels(courses, ["course_code", "course_name", "credits"])
        self.assertEqual(
            labels,
            [
                "Bảng tín chỉ CIT (https://cit.eiu.edu.vn/credits)",
                "CIT Audit Report K13 (cit_audit_k13.xlsx)",
            ],
        )

        footer_vi = build_citation_footer(labels, language="vi")
        self.assertEqual(
            footer_vi,
            "\n\nNguồn tham khảo:\n"
            "Bảng tín chỉ CIT (https://cit.eiu.edu.vn/credits)\n"
            "CIT Audit Report K13 (cit_audit_k13.xlsx)",
        )

        footer_en = build_citation_footer([labels[1]], language="en")
        self.assertEqual(footer_en, "\n\nSources:\nCIT Audit Report K13 (cit_audit_k13.xlsx)")
        self.assertEqual(build_citation_footer([], language="vi"), "")

    @patch.object(course_retriever, "load_course_manifest_safe", return_value=None)
    @patch.object(course_retriever.mysql_client, "get_course_by_code")
    def test_missing_manifest_falls_back_safely_without_fabricating_sources(
        self, mock_get_course, _mock_missing_manifest
    ):
        mock_get_course.return_value = {
            "course_code": "CSW 480",
            "course_name": "Đồ án tốt nghiệp KTPM I",
            "credits": 2,
            "ielts_requirement": None,
            "curricula": [{"cohort": "K13", "major": "Software Engineering"}],
            "prerequisite_groups": [],
            "source": SOURCE_MYSQL,
            "citation": "MySQL:Course:CSW 480",
        }

        course = course_retriever.retrieve_course_by_code("CSW 480")
        self.assertIsNotNone(course)
        self.assertEqual(course["sources"], [])

        retrieval_result = {
            "source": SOURCE_MYSQL,
            "strategy": "exact_code",
            "found": True,
            "is_ambiguous": False,
            "courses": [course],
            "dependent_courses": [],
            "missing_codes": [],
            "citations": [],
        }
        answer = course_answer_generator.format_course_answer(
            retrieval_result,
            {"intent": "course_credits", "language": "vi", "resolved_entities": {}},
        )
        self.assertIn("CSW 480", answer)
        self.assertIn("2 tín chỉ", answer)
        # Khi thiếu manifest -> tuyệt đối không bịa nguồn hay URL
        self.assertNotIn("Nguồn tham khảo:", answer)
        self.assertNotIn("Sources:", answer)
        self.assertNotIn("http", answer.lower())

    def test_default_manifest_path_points_to_course_manifest_not_lecturer(self):
        self.assertTrue(
            str(course_source_manifest.DEFAULT_COURSE_MANIFEST_PATH).endswith(
                "course_source_manifest.json"
            )
        )
        self.assertNotIn(
            "lecturer",
            str(course_source_manifest.DEFAULT_COURSE_MANIFEST_PATH).lower(),
        )


if __name__ == "__main__":
    unittest.main()
