"""
Đọc, kiểm tra tính hợp lệ và đối chiếu nguồn trích dẫn (Source Citation) cho Môn học.

Thiết kế theo cùng nguyên tắc với `pipeline/lecturer_source_manifest.py` nhưng
tách biệt hoàn toàn và thích nghi đúng với cấu trúc dữ liệu Course (gồm phạm vi
khóa học `cohorts` và chuyên ngành `majors`, cho phép `source_url: null` đối với
tài liệu nội bộ không có link web công khai).
"""

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from app.services.common import logger
from app.services.conversation.query_normalizer import normalize_text

MANIFEST_VERSION = 1

# Các loại nguồn tài liệu hợp lệ cho dữ liệu Môn học / Chương trình đào tạo
SUPPORTED_SOURCE_TYPES = frozenset({
    "curriculum_audit_excel",
    "official_curriculum_document",
    "academic_handbook",
    "internal_google_sheet",
})

# Danh sách các trường dữ liệu Course có thể được xác thực bởi manifest
COURSE_FIELDS = frozenset({
    "course_code",
    "course_name",
    "credits",
    "ielts_requirement",
    "curricula",
    "group_name",
    "is_elective",
    "prerequisite_groups",
})

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_COURSE_MANIFEST_PATH = (
    PROJECT_ROOT / "data" / "sources" / "course_source_manifest.json"
)


class CourseManifestValidationError(ValueError):
    """Lỗi phát sinh khi file Course source manifest bị thiếu hoặc sai cấu trúc."""


def resolve_course_manifest_path(path: str | Path | None = None) -> Path:
    """Chuyển đường dẫn tương đối dựa trên thư mục gốc của dự án."""
    if path is None:
        return DEFAULT_COURSE_MANIFEST_PATH

    resolved = Path(path).expanduser()
    if not resolved.is_absolute():
        resolved = PROJECT_ROOT / resolved
    return resolved.resolve()


def _require_non_empty_text(value: Any, field_path: str) -> str:
    """Kiểm tra giá trị phải là chuỗi khác rỗng."""
    if not isinstance(value, str) or not value.strip():
        raise CourseManifestValidationError(f"{field_path} phải là chuỗi không rỗng.")
    return value.strip()


def _validate_source_url(value: Any, field_path: str) -> str | None:
    """
    Kiểm tra URL nguồn:
    - Cho phép None hoặc chuỗi rỗng (đối với tài liệu nội bộ không có link công khai).
    - Nếu có URL thì bắt buộc là HTTPS hợp lệ và không nhúng username/password.
    """
    if value is None:
        return None

    if not isinstance(value, str):
        raise CourseManifestValidationError(f"{field_path} phải là chuỗi HTTPS hoặc null.")

    source_url = value.strip()
    if not source_url:
        return None

    try:
        parsed = urlsplit(source_url)
        _ = parsed.port
    except ValueError as exc:
        raise CourseManifestValidationError(f"{field_path} không phải là URL HTTPS hợp lệ.") from exc

    if (
        any(ch.isspace() for ch in source_url)
        or parsed.scheme.casefold() != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise CourseManifestValidationError(
            f"{field_path} phải là URL HTTPS hợp lệ và không chứa thông tin đăng nhập."
        )

    return source_url


def _validate_verified_fields(value: Any, field_path: str) -> list[str]:
    """Kiểm tra danh sách verified_fields chỉ chứa các trường thuộc COURSE_FIELDS."""
    if not isinstance(value, list) or not value:
        raise CourseManifestValidationError(f"{field_path} phải là danh sách không rỗng.")

    cleaned: list[str] = []
    for index, raw_field in enumerate(value):
        field = _require_non_empty_text(raw_field, f"{field_path}[{index}]")
        if field not in COURSE_FIELDS:
            raise CourseManifestValidationError(
                f"Trường '{field}' tại {field_path}[{index}] không thuộc danh sách COURSE_FIELDS."
            )
        if field not in cleaned:
            cleaned.append(field)

    return cleaned


def _validate_scope_list(value: Any, field_path: str) -> list[str]:
    """
    Kiểm tra phạm vi áp dụng (`cohorts` hoặc `majors`).
    Cho phép bỏ trống (mặc định ['*'] = áp dụng chung) hoặc danh sách chuỗi không rỗng.
    """
    if value is None:
        return ["*"]

    if not isinstance(value, list) or not value:
        raise CourseManifestValidationError(f"{field_path} phải là danh sách chuỗi không rỗng.")

    cleaned: list[str] = []
    for index, item in enumerate(value):
        text_val = _require_non_empty_text(item, f"{field_path}[{index}]")
        if text_val not in cleaned:
            cleaned.append(text_val)
    return cleaned


def validate_course_manifest(data: Any) -> dict[str, Any]:
    """Kiểm tra toàn bộ cấu trúc file Course source manifest trước khi sử dụng."""
    if not isinstance(data, dict):
        raise CourseManifestValidationError("Course source manifest phải là một JSON object.")

    version = data.get("manifest_version")
    if version != MANIFEST_VERSION:
        raise CourseManifestValidationError(
            f"manifest_version phải là {MANIFEST_VERSION}."
        )

    raw_documents = data.get("source_documents")
    if not isinstance(raw_documents, list) or not raw_documents:
        raise CourseManifestValidationError("source_documents phải là mảng JSON không rỗng.")

    documents: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for index, raw_doc in enumerate(raw_documents):
        doc_path = f"source_documents[{index}]"
        if not isinstance(raw_doc, dict):
            raise CourseManifestValidationError(f"{doc_path} phải là JSON object.")

        if "name" in raw_doc or "url" in raw_doc:
            raise CourseManifestValidationError(
                f"{doc_path} phải dùng đúng tên khóa 'source_name' và 'source_url'."
            )

        doc_id = _require_non_empty_text(raw_doc.get("source_document_id"), f"{doc_path}.source_document_id")
        if doc_id in seen_ids:
            raise CourseManifestValidationError(f"Trùng source_document_id tại {doc_path}: {doc_id}")
        seen_ids.add(doc_id)

        source_name = _require_non_empty_text(raw_doc.get("source_name"), f"{doc_path}.source_name")
        source_type = _require_non_empty_text(raw_doc.get("source_type"), f"{doc_path}.source_type").casefold()
        if source_type not in SUPPORTED_SOURCE_TYPES:
            raise CourseManifestValidationError(f"{doc_path}.source_type '{source_type}' không được hỗ trợ.")

        if "verified_fields" not in raw_doc:
            raise CourseManifestValidationError(f"{doc_path}.verified_fields là bắt buộc.")

        documents.append({
            "source_document_id": doc_id,
            "source_name": source_name,
            "source_type": source_type,
            "source_url": _validate_source_url(raw_doc.get("source_url"), f"{doc_path}.source_url"),
            "cohorts": _validate_scope_list(raw_doc.get("cohorts"), f"{doc_path}.cohorts"),
            "majors": _validate_scope_list(raw_doc.get("majors"), f"{doc_path}.majors"),
            "verified_fields": _validate_verified_fields(
                raw_doc["verified_fields"], f"{doc_path}.verified_fields"
            ),
        })

    return {
        "manifest_version": MANIFEST_VERSION,
        "source_documents": documents,
    }


def load_course_manifest(path: str | Path | None = None) -> dict[str, Any]:
    """Đọc và kiểm tra hợp lệ file Course source manifest (ném lỗi nếu thiếu hoặc sai)."""
    manifest_path = resolve_course_manifest_path(path)

    try:
        raw_text = manifest_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise CourseManifestValidationError(
            f"Không đọc được Course source manifest tại {manifest_path}."
        ) from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise CourseManifestValidationError(
            f"Course source manifest không phải JSON hợp lệ (dòng {exc.lineno}, cột {exc.colno})."
        ) from exc

    return validate_course_manifest(data)


def load_course_manifest_safe(path: str | Path | None = None) -> dict[str, Any] | None:
    """
    Đọc Course source manifest theo chế độ an toàn cho runtime:
    nếu môi trường chưa có file manifest hoặc file bị lỗi, chỉ ghi cảnh báo và trả về None
    để hệ thống vẫn trả lời được môn học mà không crash hay bịa nguồn.
    """
    try:
        return load_course_manifest(path)
    except CourseManifestValidationError as exc:
        logger.warning("Bỏ qua Course citation do không tải được manifest: %s", exc)
        return None


def _matches_scope(course_curricula: list[dict], doc_cohorts: list[str], doc_majors: list[str]) -> bool:
    """
    Kiểm tra một tài liệu nguồn có phù hợp với khóa học và chuyên ngành của môn học không.
    Tránh trích dẫn tài liệu của khóa/ngành không liên quan.
    """
    any_cohort = "*" in doc_cohorts
    any_major = "*" in doc_majors

    # Nếu bản ghi môn học không có danh sách curricula (ví dụ chunk rút gọn) thì chỉ gắn nguồn dùng chung
    if not course_curricula:
        return any_cohort and any_major

    allowed_cohorts = {c.strip().upper() for c in doc_cohorts}
    allowed_majors = {normalize_text(m) for m in doc_majors}

    for entry in course_curricula:
        entry_cohort = (entry.get("cohort") or "").strip().upper()
        entry_major = normalize_text(entry.get("major") or "")

        cohort_ok = any_cohort or (entry_cohort in allowed_cohorts)
        major_ok = any_major or (entry_major in allowed_majors)
        if cohort_ok and major_ok:
            return True

    return False


def get_sources_for_course(
    course_record: dict,
    manifest: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """
    Trả về danh sách nguồn xác thực phù hợp cho 1 bản ghi môn học theo khóa & chuyên ngành.
    """
    if not manifest:
        return []

    curricula = course_record.get("curricula") or []
    matched: list[dict[str, Any]] = []

    for doc in manifest.get("source_documents") or []:
        if not doc.get("verified_fields"):
            continue
        if _matches_scope(curricula, doc.get("cohorts") or ["*"], doc.get("majors") or ["*"]):
            matched.append({
                "source_document_id": doc["source_document_id"],
                "source_name": doc["source_name"],
                "source_type": doc["source_type"],
                "source_url": doc.get("source_url"),
                "verified_fields": list(doc["verified_fields"]),
            })

    return matched


def filter_verified_course_sources(
    sources: list[dict],
    requested_fields: list[str],
) -> list[dict]:
    """
    Lọc chỉ giữ các nguồn có `verified_fields` bao phủ toàn bộ các trường thực sự
    được dùng để trả lời câu hỏi (giống cơ chế `filter_verified_sources` của Lecturer).
    """
    normalized_fields = {
        field.strip()
        for field in (requested_fields or [])
        if isinstance(field, str) and field.strip()
    }
    if not normalized_fields:
        return []

    return [
        source
        for source in (sources or [])
        if isinstance(source, dict)
        and normalized_fields.issubset(set(source.get("verified_fields") or []))
    ]


def format_course_citation_labels(
    courses: list[dict],
    requested_fields: list[str],
) -> list[str]:
    """
    Tạo danh sách nhãn trích dẫn duy nhất từ các bản ghi môn học đã gắn `sources`.
    - Chỉ trích dẫn nguồn đã xác thực đúng `requested_fields`.
    - Nếu nguồn có URL HTTPS hợp lệ thì hiển thị `Tên tài liệu (URL)`, nếu không chỉ hiển thị `Tên tài liệu`.
    - Tuyệt đối không bịa URL hoặc tên tài liệu.
    """
    labels: list[str] = []

    for course in (courses or []):
        if not isinstance(course, dict):
            continue
        verified = filter_verified_course_sources(
            course.get("sources") or [],
            requested_fields,
        )
        for source in verified:
            name = (source.get("source_name") or "").strip()
            if not name:
                continue
            url = source.get("source_url")
            if isinstance(url, str) and url.strip().lower().startswith("https://"):
                label = f"{name} ({url.strip()})"
            else:
                label = name

            if label not in labels:
                labels.append(label)

    return labels


def build_citation_footer(labels: list[str], language: str = "vi") -> str:
    """Tạo đoạn chân trang trích dẫn đồng nhất với hệ thống Lecturer; trả chuỗi rỗng nếu không có nguồn."""
    unique_labels = list(dict.fromkeys(label for label in (labels or []) if label))
    if not unique_labels:
        return ""

    heading = "Sources" if language == "en" else "Nguồn tham khảo"
    return f"\n\n{heading}:\n" + "\n".join(unique_labels)
