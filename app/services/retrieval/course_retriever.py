"""
Bộ truy xuất thông tin Môn học (Course Retrieval - Phase 4).

Nguyên tắc tách nguồn dữ liệu rõ ràng (chỉ dùng đúng 2 nguồn):
1. MySQL  : Tra cứu chính xác dữ liệu có cấu trúc (mã môn học, tên môn, tín chỉ,
            IELTS, điều kiện tiên quyết, chương trình đào tạo K13, quan hệ giữa các môn,
            và giảng viên hướng dẫn đồ án).
2. Qdrant : Tìm kiếm ngữ nghĩa (semantic search) cho các câu hỏi mô tả chung
            không có mã môn cụ thể (bắt buộc lọc doc_type='course', có ngưỡng điểm tương đồng).
"""

from qdrant_client import models

from app.services.common import (
    COLLECTION_NAME,
    DEFAULT_TOP_K,
    EMBEDDING_MODEL,
    logger,
    openai_client,
    qdrant,
)
from app.services.conversation.query_normalizer import (
    extract_course_codes,
    normalize_course_code,
    normalize_query_course_codes,
)
from app.services.conversation.query_router import SOURCE_MYSQL, SOURCE_QDRANT
from app.services.domain.course_source_manifest import (
    get_sources_for_course,
    load_course_manifest_safe,
)
from app.services.infrastructure import mysql_client

# Ngưỡng điểm tương đồng tối thiểu (Cosine similarity) khi tìm kiếm ngữ nghĩa trên Qdrant.
# Các kết quả dưới ngưỡng này bị loại để đảm bảo tiêu chí "đủ thông tin" (Sufficient information?).
DEFAULT_COURSE_SCORE_THRESHOLD = 0.40


def _attach_course_sources(courses: list[dict]) -> list[dict]:
    """
    Gắn metadata nguồn tài liệu xác thực từ Course source manifest vào từng bản ghi môn học.
    - Nếu không có manifest hợp lệ (trả về None), gắn danh sách rỗng để fallback an toàn.
    - Chỉ đọc manifest một lần cho mỗi lượt truy vấn danh sách.
    """
    if not courses:
        return courses

    manifest = load_course_manifest_safe()
    for course in courses:
        if isinstance(course, dict):
            course["sources"] = get_sources_for_course(course, manifest)
    return courses


def _attach_single_course_source(course: dict | None) -> dict | None:
    """Gắn metadata nguồn tài liệu xác thực cho 1 bản ghi môn học (nếu tồn tại)."""
    if course is None:
        return None
    _attach_course_sources([course])
    return course


# PHẦN 1: TRUY XUẤT DỮ LIỆU CÓ CẤU TRÚC TRỰC TIẾP TỪ MYSQL

def retrieve_course_by_code(course_code: str) -> dict | None:
    """
    Tra cứu chính xác 1 môn học theo mã môn (tự chuẩn hóa trước khi truy vấn MySQL).
    Ví dụ: "csw-480" -> "CSW 480" -> SELECT từ bảng Course, Curriculum*, CoursePrerequisite.
    Trả về None nếu mã môn không hợp lệ hoặc không tồn tại trong bảng Course.
    """
    normalized_code = normalize_course_code(course_code)
    if not normalized_code:
        return None

    return _attach_single_course_source(mysql_client.get_course_by_code(normalized_code))


def retrieve_courses_by_codes(course_codes: list[str]) -> tuple[list[dict], list[str]]:
    """
    Tra cứu danh sách nhiều mã môn từ MySQL.
    Trả về cặp (found_courses, missing_codes) để phân biệt rõ môn tồn tại và mã môn không có trong DB.
    """
    normalized_codes: list[str] = []
    for raw in course_codes:
        code = normalize_course_code(raw)
        if code and code not in normalized_codes:
            normalized_codes.append(code)

    if not normalized_codes:
        return [], []

    found_courses = _attach_course_sources(mysql_client.get_courses_by_codes(normalized_codes))
    found_set = {course["course_code"] for course in found_courses}
    missing_codes = [code for code in normalized_codes if code not in found_set]

    return found_courses, missing_codes


def retrieve_courses_by_name(course_name: str, limit: int = 5) -> list[dict]:
    """
    Tìm môn học theo tên trong MySQL (hỗ trợ tiếng Việt có dấu, không dấu và khớp gần đúng).
    """
    if not isinstance(course_name, str) or not course_name.strip():
        return []

    return _attach_course_sources(mysql_client.search_courses_by_name(course_name.strip(), limit=limit))


def retrieve_courses_by_filters(
    major: str | None = None,
    major_id: int | None = None,
    cohort: str | None = None,
    group_name: str | None = None,
    is_elective: bool | None = None,
) -> list[dict]:
    """
    Lọc danh sách môn học theo cấu trúc chương trình đào tạo trực tiếp từ MySQL.
    Giữ nguyên sự tách biệt giữa thông tin môn học và trạng thái bắt buộc/tự chọn theo từng ngành.
    """
    return _attach_course_sources(
        mysql_client.filter_courses(
            major=major,
            major_id=major_id,
            cohort=cohort,
            group_name=group_name,
            is_elective=is_elective,
        )
    )


def retrieve_dependent_courses(course_code: str) -> dict:
    """
    Tìm các môn học yêu cầu học môn `course_code` trước (quan hệ ngược trong CoursePrerequisite).
    Kiểm tra xem chính `course_code` có tồn tại trong bảng Course hay không trước khi trả kết quả.
    """
    normalized_code = normalize_course_code(course_code)
    if not normalized_code:
        return {
            "course": None,
            "dependent_courses": [],
            "missing_codes": [course_code] if course_code else [],
        }

    course = _attach_single_course_source(mysql_client.get_course_by_code(normalized_code))
    if not course:
        return {
            "course": None,
            "dependent_courses": [],
            "missing_codes": [normalized_code],
        }

    dependents = mysql_client.get_courses_requiring(normalized_code)
    return {
        "course": course,
        "dependent_courses": dependents,
        "missing_codes": [],
    }


def retrieve_course_supervisors(course_code: str) -> dict:
    """
    Tra cứu môn học và danh sách giảng viên hướng dẫn đồ án/thực tập từ MySQL
    (dùng cho câu hỏi Cross-module giữa Lecturer và Course).
    """
    normalized_code = normalize_course_code(course_code)
    if not normalized_code:
        return {
            "course": None,
            "supervisors": [],
            "missing_codes": [course_code] if course_code else [],
        }

    course = _attach_single_course_source(mysql_client.get_course_by_code(normalized_code))
    if not course:
        return {
            "course": None,
            "supervisors": [],
            "missing_codes": [normalized_code],
        }

    supervisors = mysql_client.get_project_lecturers_by_course_code(normalized_code)
    return {
        "course": course,
        "supervisors": supervisors,
        "missing_codes": [],
    }


# PHẦN 2: TÌM KIẾM NGỮ NGHĨA (SEMANTIC SEARCH) TRÊN QDRANT

def retrieve_course_context(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    score_threshold: float = DEFAULT_COURSE_SCORE_THRESHOLD,
) -> list[dict]:
    """
    Tìm kiếm ngữ nghĩa các chunk Môn học từ Qdrant.
    - Bắt buộc lọc `doc_type = 'course'` để không bao giờ trả về dữ liệu Giảng viên.
    - Loại bỏ chunk rỗng, loại trùng theo `course_code`, và lọc bỏ kết quả dưới `score_threshold`.
    - Giữ nguyên tham số tương thích ngược với phiên bản ban đầu.
    """
    query = (query or "").strip()

    if not query:
        raise ValueError("Query must not be blank.")

    if top_k < 1:
        raise ValueError("top_k must be greater than zero.")

    # Chuẩn hóa mã môn trong câu hỏi (nếu có) trước khi nhúng vector
    normalized_query = normalize_query_course_codes(query)

    try:
        # Bước 1: Tạo vector nhúng bằng đúng model text-embedding-3-small đã nạp dữ liệu
        embedding_response = openai_client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=normalized_query,
            encoding_format="float",
        )
        query_vector = embedding_response.data[0].embedding

        # Bước 2: Bắt buộc lọc chỉ lấy các điểm dữ liệu có doc_type = 'course'
        course_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="doc_type",
                    match=models.MatchValue(value="course"),
                )
            ]
        )

        # Bước 3: Tìm kiếm trên collection dùng chung
        # Lấy dư nhẹ (top_k * 2) để sau khi lọc trùng theo course_code vẫn đủ top_k
        search_results = qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            query_filter=course_filter,
            limit=max(top_k * 2, top_k),
            with_payload=True,
            with_vectors=False,
        )

        # Bước 4: Lọc điểm dưới ngưỡng, loại bỏ nội dung rỗng và khử trùng theo course_code
        contexts: list[dict] = []
        seen_codes: set[str] = set()

        for point in search_results.points:
            score = float(point.score) if point.score is not None else 0.0
            payload = point.payload or {}
            content = payload.get("content")
            course_code = payload.get("course_code")

            if not isinstance(content, str) or not content.strip():
                continue

            if score < score_threshold:
                logger.info(
                    "Bỏ qua Course hit dưới ngưỡng: %s | score=%.3f < %.3f",
                    course_code,
                    score,
                    score_threshold,
                )
                continue

            # Tránh trả về trùng 1 môn học nhiều lần nếu có nhiều chunk
            dedup_key = course_code or payload.get("chunk_id") or str(point.id)
            if dedup_key in seen_codes:
                continue
            seen_codes.add(dedup_key)

            chunk_id = payload.get("chunk_id")
            contexts.append({
                "content": content.strip(),
                "course_code": course_code,
                "course_name": payload.get("course_name"),
                "credits": payload.get("credits"),
                "ielts_requirement": payload.get("ielts_requirement"),
                "curricula": payload.get("curricula") or [],
                "prerequisite_groups": payload.get("prerequisite_groups") or [],
                "source_id": payload.get("source_id"),
                "chunk_id": chunk_id,
                "score": score,
                "source": SOURCE_QDRANT,
                "citation": f"Qdrant:{chunk_id or course_code} (score={score:.2f})",
                "metadata": payload,
            })

            logger.info(
                "Course hit: %s | score=%.3f",
                course_code,
                score,
            )

            if len(contexts) >= top_k:
                break

        logger.info(
            "Course semantic search returned %d points; retained %d chunks.",
            len(search_results.points),
            len(contexts),
        )
        return _attach_course_sources(contexts)

    except Exception:
        logger.exception("Course retrieval failed.")
        raise


# PHẦN 3: HÀM ĐIỀU PHỐI TRUY XUẤT THEO QUYẾT ĐỊNH ROUTER (MYSQL HOẶC QDRANT)

def retrieve_course_data(
    query: str,
    decision: dict,
    top_k: int = DEFAULT_TOP_K,
    score_threshold: float = DEFAULT_COURSE_SCORE_THRESHOLD,
) -> dict:
    """
    Nhận quyết định định tuyến từ Phase 3 (`route_query`) và gọi đúng 1 nguồn:
    - `data_source == "mysql"`  : chỉ truy vấn dữ liệu có cấu trúc từ MySQL.
    - `data_source == "qdrant"` : chỉ tìm kiếm ngữ nghĩa từ Qdrant.

    Trả về một dict kết quả thống nhất giúp Phase 5 (Domain Rules) và Phase 7
    (Answer Generation) xử lý dễ dàng và hiển thị được nguồn trích dẫn (citations).
    """
    data_source = decision.get("data_source") or SOURCE_QDRANT
    intent = decision.get("intent") or "course_info"
    entities = decision.get("resolved_entities") or {}

    # NHÁNH 1: TRUY VẤN CHÍNH XÁC TỪ MYSQL
    if data_source == SOURCE_MYSQL:
        # Gom các mã môn có trong thực thể (hoặc trích lại từ query nếu cần)
        codes: list[str] = []
        if entities.get("course_codes"):
            codes = list(entities["course_codes"])
        elif entities.get("course_code"):
            codes = [entities["course_code"]]
        else:
            codes = extract_course_codes(query)

        # Trường hợp 1A: Hỏi quan hệ ngược ("Môn CSE 201 mở khóa những môn nào?")
        if intent == "course_relationship" and len(codes) == 1:
            rel = retrieve_dependent_courses(codes[0])
            course = rel["course"]
            dependents = rel["dependent_courses"]
            citations = []
            if course:
                citations.append(course["citation"])
            citations.extend(item["citation"] for item in dependents)

            return {
                "source": SOURCE_MYSQL,
                "strategy": "dependent_courses",
                "found": course is not None,
                "is_ambiguous": False,
                "courses": [course] if course else [],
                "dependent_courses": dependents,
                "requested_codes": codes,
                "missing_codes": rel["missing_codes"],
                "citations": list(dict.fromkeys(citations)),
            }

        # Trường hợp 1B: Có mã môn học cụ thể -> ưu tiên tra cứu chính xác theo mã môn
        if codes:
            found_courses, missing_codes = retrieve_courses_by_codes(codes)
            return {
                "source": SOURCE_MYSQL,
                "strategy": "exact_code",
                "found": len(found_courses) > 0,
                "is_ambiguous": False,
                "courses": found_courses,
                "dependent_courses": [],
                "requested_codes": codes,
                "missing_codes": missing_codes,
                "citations": [c["citation"] for c in found_courses],
            }

        # Trường hợp 1C: Không có mã môn nhưng có tên môn học -> tra theo tên trên MySQL
        course_name = entities.get("course_name")
        if course_name:
            matched_courses = retrieve_courses_by_name(course_name, limit=5)
            return {
                "source": SOURCE_MYSQL,
                "strategy": "course_name",
                "found": len(matched_courses) > 0,
                "is_ambiguous": len(matched_courses) > 1,
                "courses": matched_courses,
                "dependent_courses": [],
                "requested_codes": [],
                "missing_codes": [],
                "citations": [c["citation"] for c in matched_courses],
            }

        # Trường hợp 1D: Lọc môn học theo cấu trúc chương trình đào tạo (ngành, khóa, nhóm, tự chọn)
        filtered_courses = retrieve_courses_by_filters(
            major=entities.get("major"),
            major_id=entities.get("major_id"),
            cohort=entities.get("cohort"),
            group_name=entities.get("group_name"),
            is_elective=entities.get("is_elective"),
        )
        return {
            "source": SOURCE_MYSQL,
            "strategy": "metadata_filter",
            "found": len(filtered_courses) > 0,
            "is_ambiguous": False,
            "courses": filtered_courses,
            "dependent_courses": [],
            "requested_codes": [],
            "missing_codes": [],
            "citations": [c["citation"] for c in filtered_courses],
        }

    # NHÁNH 2: TÌM KIẾM NGỮ NGHĨA TỪ QDRANT
    semantic_hits = retrieve_course_context(
        query=query,
        top_k=top_k,
        score_threshold=score_threshold,
    )
    return {
        "source": SOURCE_QDRANT,
        "strategy": "semantic_search",
        "found": len(semantic_hits) > 0,
        "is_ambiguous": False,
        "courses": semantic_hits,
        "dependent_courses": [],
        "requested_codes": [],
        "missing_codes": [],
        "citations": [item["citation"] for item in semantic_hits],
    }
