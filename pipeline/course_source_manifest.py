"""
Điểm truy cập tương thích trong thư mục `pipeline/` (song song với `lecturer_source_manifest.py`).
Logic thực tế nằm trong `app/services/domain/course_source_manifest.py` để cả pipeline
lẫn backend FastAPI trong Docker đều dùng chung một nguồn.
"""

from app.services.domain.course_source_manifest import (
    COURSE_FIELDS,
    DEFAULT_COURSE_MANIFEST_PATH,
    MANIFEST_VERSION,
    SUPPORTED_SOURCE_TYPES,
    CourseManifestValidationError,
    build_citation_footer,
    filter_verified_course_sources,
    format_course_citation_labels,
    get_sources_for_course,
    load_course_manifest,
    load_course_manifest_safe,
    resolve_course_manifest_path,
    validate_course_manifest,
)

__all__ = [
    "COURSE_FIELDS",
    "CourseManifestValidationError",
    "DEFAULT_COURSE_MANIFEST_PATH",
    "MANIFEST_VERSION",
    "SUPPORTED_SOURCE_TYPES",
    "build_citation_footer",
    "filter_verified_course_sources",
    "format_course_citation_labels",
    "get_sources_for_course",
    "load_course_manifest",
    "load_course_manifest_safe",
    "resolve_course_manifest_path",
    "validate_course_manifest",
]
