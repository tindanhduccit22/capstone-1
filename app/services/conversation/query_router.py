"""
Bộ định tuyến câu hỏi (Query Routing - Phase 3).

Nhiệm vụ của file này:
1. Nhận kết quả phân tích câu hỏi từ Phase 2 (query_analyzer.py) và ngữ cảnh phiên trước.
2. Quyết định câu hỏi sẽ đi vào module nào:
   - "course"       : chỉ gọi Course Module
   - "lecturer"     : chỉ gọi Lecturer Module
   - "cross_module" : gọi cả Lecturer + Course (ví dụ: ai hướng dẫn đồ án CSW 480)
   - "clarify"      : câu hỏi mơ hồ hoặc thiếu ngữ cảnh -> hỏi lại, không gọi DB
   - "out_of_scope" : ngoài phạm vi, chào hỏi, tư vấn Capstone 2, prompt injection -> không gọi DB
3. Chỉ định rõ nguồn dữ liệu cần truy vấn (chỉ dùng đúng 2 nguồn):
   - "mysql"  : tra cứu chính xác dữ liệu có cấu trúc (mã môn, tiên quyết, tín chỉ, CTĐT, email/SĐT, đồ án)
   - "qdrant" : tìm kiếm ngữ nghĩa cho câu hỏi mô tả chung
"""

from app.services.conversation.query_schema import (
    DOMAIN_AMBIGUOUS,
    DOMAIN_COURSE,
    DOMAIN_CROSS_MODULE,
    DOMAIN_LECTURER,
    DOMAIN_OUT_OF_SCOPE,
)

# CÁC HẰNG SỐ ĐỊNH TUYẾN (ROUTES) VÀ NGUỒN DỮ LIỆU (DATA SOURCES)

ROUTE_COURSE = "course"
ROUTE_LECTURER = "lecturer"
ROUTE_CROSS_MODULE = "cross_module"
ROUTE_CLARIFY = "clarify"
ROUTE_OUT_OF_SCOPE = "out_of_scope"

# Chỉ sử dụng đúng 2 nguồn dữ liệu theo thiết kế của hệ thống
SOURCE_MYSQL = "mysql"
SOURCE_QDRANT = "qdrant"

# Các intent môn học cần tra cứu chính xác từ MySQL
MYSQL_COURSE_INTENTS = {
    "course_info",
    "course_credits",
    "course_prerequisites",
    "course_curriculum_group",
    "course_curriculum",
    "course_elective_status",
    "course_ielts",
    "course_relationship",
}

# Các intent giảng viên có thể tra cứu chính xác theo cấu trúc từ MySQL
MYSQL_LECTURER_INTENTS = {
    "lecturer_contact",
    "lecturer_list",
    "lecturer_compare",
    "lecturer_project",
}


# CÁC HÀM PHỤ CHỌN NGUỒN DỮ LIỆU (MYSQL HOẶC QDRANT)

def _choose_course_source(analysis: dict, resolved_entities: dict) -> str:
    """
    Chọn nguồn dữ liệu cho câu hỏi thuộc miền Môn học (Course):
    - Có mã môn, tên môn, bộ lọc CTĐT (ngành/khóa/nhóm/tự chọn), hoặc hỏi
      tín chỉ/tiên quyết/IELTS/nhóm môn -> dùng MySQL để đảm bảo chính xác tuyệt đối.
    - Câu hỏi mô tả chung / tìm môn theo chủ đề (vd: "môn về AI") -> dùng Qdrant (ngữ nghĩa).
    """
    intent = analysis.get("intent")

    # Nếu là tìm kiếm môn học theo chủ đề chung và không nêu mã môn/tên môn cụ thể -> Qdrant
    if intent == "course_search" and not resolved_entities.get("course_code") and not resolved_entities.get("course_codes"):
        return SOURCE_QDRANT

    # Có mã môn hoặc tên môn cụ thể -> luôn ưu tiên tra trực tiếp MySQL
    if (
        resolved_entities.get("course_code")
        or resolved_entities.get("course_codes")
        or resolved_entities.get("course_name")
    ):
        return SOURCE_MYSQL

    # Có điều kiện lọc theo cấu trúc chương trình đào tạo -> tra trực tiếp MySQL
    has_structured_filter = any(
        resolved_entities.get(field) is not None
        for field in ("major", "major_id", "cohort", "group_name", "is_elective")
    )
    if has_structured_filter and intent in MYSQL_COURSE_INTENTS:
        return SOURCE_MYSQL

    # Các câu hỏi mô tả chung còn lại không có mã/tên môn -> tìm ngữ nghĩa qua Qdrant
    return SOURCE_QDRANT


def _choose_lecturer_source(analysis: dict, resolved_entities: dict) -> str:
    """
    Chọn nguồn dữ liệu cho câu hỏi thuộc miền Giảng viên (Lecturer):
    - Hỏi email, SĐT, chủ sở hữu liên hệ, danh sách, so sánh số lượng, đồ án -> MySQL.
    - Hỏi mô tả mở / ngữ nghĩa (vd: "nên chọn thầy nào về NLP") -> Qdrant.
    """
    intent = analysis.get("intent")
    query_type = analysis.get("query_type")

    # Có email, số điện thoại, hoặc ID giảng viên cụ thể -> tra trực tiếp MySQL
    if (
        resolved_entities.get("email")
        or resolved_entities.get("phone_number")
        or resolved_entities.get("lecturer_id") is not None
    ):
        return SOURCE_MYSQL

    # Các câu hỏi danh sách, đếm, so sánh, liên hệ, đồ án -> tra chính xác từ MySQL
    if query_type in ("list", "list_all") or intent in MYSQL_LECTURER_INTENTS:
        return SOURCE_MYSQL

    # Các câu hỏi mở / tìm kiếm thông tin chung về giảng viên -> tìm ngữ nghĩa qua Qdrant
    return SOURCE_QDRANT


# XỬ LÝ NGỮ CẢNH HỘI THOẠI NỐI TIẾP (FOLLOW-UP) VÀ CÂU HỎI MƠ HỒ

def _extract_entities(analysis: dict) -> dict:
    """Sao chép các trường thực thể quan trọng từ kết quả phân tích Phase 2."""
    entity_keys = (
        "lecturer_id",
        "lecturer_name",
        "email",
        "phone_number",
        "research_areas",
        "major",
        "major_id",
        "course_code",
        "course_codes",
        "course_name",
        "cohort",
        "group_name",
        "is_elective",
    )
    return {key: analysis[key] for key in entity_keys if key in analysis}


def _resolve_followup_entities(
    analysis: dict,
    active_course: str | None,
    active_lecturer: str | None,
) -> tuple[dict, bool, str | None]:
    """
    Gắn thực thể từ lượt hội thoại trước nếu người dùng hỏi nối tiếp (follow-up).
    Ví dụ:
      - "Môn đó cần học gì trước?" + active_course="CSW 480" -> tự điền course_code="CSW 480"
      - "Thầy đó có hướng dẫn CSW 480 không?" + active_lecturer="Phan Văn Vinh" -> điền lecturer_name

    Trả về 3 giá trị:
      - resolved_entities: dict thực thể sau khi đã bổ sung ngữ cảnh
      - missing_context  : True nếu là câu follow-up nhưng phiên trước không có dữ liệu để thay thế
      - missing_target   : "course", "lecturer", "both", hoặc None
    """
    entities = _extract_entities(analysis)
    is_followup = bool(analysis.get("is_followup"))
    followup_target = analysis.get("followup_target")

    if not is_followup or not followup_target:
        return entities, False, None

    missing_course = False
    missing_lecturer = False

    # Bổ sung mã môn nếu câu hỏi nhắc "môn này / môn đó / its..." mà chưa ghi mã môn mới
    if followup_target in ("course", "both"):
        has_course = bool(
            entities.get("course_code")
            or entities.get("course_codes")
            or entities.get("course_name")
        )
        if not has_course:
            if active_course:
                entities["course_code"] = active_course
                entities["course_codes"] = [active_course]
            else:
                missing_course = True

    # Bổ sung tên giảng viên nếu câu hỏi nhắc "thầy đó / cô ấy..." mà chưa ghi tên mới
    if followup_target in ("lecturer", "both"):
        has_lecturer = bool(entities.get("lecturer_name"))
        if not has_lecturer:
            if active_lecturer:
                entities["lecturer_name"] = active_lecturer
            else:
                missing_lecturer = True

    if missing_course and missing_lecturer:
        return entities, True, "both"
    if missing_course:
        return entities, True, "course"
    if missing_lecturer:
        return entities, True, "lecturer"

    return entities, False, None


def _build_clarification_message(language: str, target: str | None) -> str:
    """Tạo câu hỏi lại ngắn gọn, đúng ngôn ngữ Việt/Anh khi câu hỏi bị mơ hồ hoặc thiếu ngữ cảnh."""
    is_english = language == "en"

    if target == "course":
        if is_english:
            return "Which course are you asking about? Please provide the course code (e.g., CSW 480) or course name."
        return "Bạn đang muốn hỏi về môn học nào? Vui lòng cho biết mã môn (ví dụ: CSW 480) hoặc tên môn học."

    if target == "lecturer":
        if is_english:
            return "Which lecturer are you asking about? Please provide the lecturer's name."
        return "Bạn đang muốn hỏi về giảng viên nào? Vui lòng cho biết họ tên giảng viên."

    if target == "both":
        if is_english:
            return "Please specify both the lecturer's name and the course code you want to ask about."
        return "Vui lòng cho biết rõ tên giảng viên và mã môn học bạn muốn kiểm tra."

    if is_english:
        return (
            "Could you clarify your question? You can ask about CIT lecturers "
            "(contact, research areas, projects) or K13 courses (credits, prerequisites, curriculum groups)."
        )
    return (
        "Bạn có thể nói rõ hơn câu hỏi được không? Mình có thể hỗ trợ tra cứu thông tin "
        "giảng viên khoa CIT (liên hệ, hướng nghiên cứu, đồ án) hoặc môn học K13 "
        "(tín chỉ, tiên quyết, nhóm môn trong chương trình đào tạo)."
    )


# HÀM ĐỊNH TUYẾN CHÍNH (MAIN ROUTER)

def route_query(
    analysis: dict,
    active_course: str | None = None,
    active_lecturer: str | None = None,
    has_pending_selection: bool = False,
) -> dict:
    """
    Hàm định tuyến trung tâm của Phase 3.

    Đầu vào:
      - analysis             : dict kết quả từ query_analyzer.analyze_query()
      - active_course        : mã môn học gần nhất trong phiên chat (nếu có)
      - active_lecturer      : tên giảng viên gần nhất trong phiên chat (nếu có)
      - has_pending_selection: True nếu hệ thống đang chờ sinh viên chọn giảng viên trùng tên

    Đầu ra (dict):
      - route                : "course" | "lecturer" | "cross_module" | "clarify" | "out_of_scope"
      - modules              : danh sách module được phép gọi (tránh gọi nhầm Retriever)
      - data_source          : "mysql" | "qdrant" | None
      - intent               : ý định câu hỏi từ Phase 2
      - language             : "vi" | "en"
      - resolved_entities    : thực thể đã gộp ngữ cảnh follow-up (nếu có)
      - used_session_context : True nếu có lấy lại active_course hoặc active_lecturer từ phiên trước
      - clarification_message: câu hỏi lại (chỉ có khi route == "clarify")
      - reason               : mô tả ngắn lý do định tuyến (phục vụ log và debug)
    """
    analysis = analysis or {}
    domain = analysis.get("domain")
    intent = analysis.get("intent") or "other"
    language = analysis.get("language") or "vi"

    # 1. Chặn ngay các câu ngoài phạm vi, chào hỏi, prompt injection, tư vấn Capstone 2
    if domain == DOMAIN_OUT_OF_SCOPE:
        return {
            "route": ROUTE_OUT_OF_SCOPE,
            "modules": [],
            "data_source": None,
            "intent": intent,
            "language": language,
            "resolved_entities": _extract_entities(analysis),
            "used_session_context": False,
            "clarification_message": None,
            "reason": f"Câu hỏi thuộc nhóm ngoài phạm vi hoặc kiểm soát an toàn (intent={intent}).",
        }

    # 2. Bảo toàn luồng chọn giảng viên trùng tên (vd: người dùng chỉ trả lời "1" hoặc "2")
    # Chỉ ưu tiên nếu người dùng không chuyển hẳn sang hỏi mã môn học mới.
    has_new_course = bool(analysis.get("course_code") or analysis.get("course_codes"))
    if has_pending_selection and not has_new_course and domain in (DOMAIN_LECTURER, DOMAIN_AMBIGUOUS, None):
        return {
            "route": ROUTE_LECTURER,
            "modules": [ROUTE_LECTURER],
            "data_source": SOURCE_MYSQL,
            "intent": "lecturer_selection",
            "language": language,
            "resolved_entities": _extract_entities(analysis),
            "used_session_context": True,
            "clarification_message": None,
            "reason": "Phiên đang chờ người dùng chọn giảng viên từ danh sách trùng tên.",
        }

    # 3. Gắn ngữ cảnh phiên trước nếu đây là câu hỏi nối tiếp (follow-up)
    resolved_entities, missing_context, missing_target = _resolve_followup_entities(
        analysis=analysis,
        active_course=active_course,
        active_lecturer=active_lecturer,
    )
    used_session_context = bool(
        analysis.get("is_followup") and not missing_context and analysis.get("followup_target")
    )

    if missing_context:
        return {
            "route": ROUTE_CLARIFY,
            "modules": [],
            "data_source": None,
            "intent": intent,
            "language": language,
            "resolved_entities": resolved_entities,
            "used_session_context": False,
            "clarification_message": _build_clarification_message(language, missing_target),
            "reason": f"Câu hỏi nối tiếp nhưng phiên chưa có ngữ cảnh ({missing_target}).",
        }

    # 4. Câu hỏi mơ hồ (không phải follow-up đã giải được ngữ cảnh) -> hỏi lại, không gọi DB
    if domain == DOMAIN_AMBIGUOUS:
        return {
            "route": ROUTE_CLARIFY,
            "modules": [],
            "data_source": None,
            "intent": intent,
            "language": language,
            "resolved_entities": resolved_entities,
            "used_session_context": False,
            "clarification_message": _build_clarification_message(language, None),
            "reason": "Câu hỏi mơ hồ, thiếu thực thể cụ thể.",
        }

    # 5. Câu hỏi kết hợp cả Giảng viên và Môn học (Cross-module)
    # Ví dụ: "Thầy A có hướng dẫn CSW 480 không?", hoặc follow-up "Thầy đó phụ trách CSW 480 không?"
    has_course = bool(
        resolved_entities.get("course_code")
        or resolved_entities.get("course_codes")
        or resolved_entities.get("course_name")
    )
    has_lecturer = bool(resolved_entities.get("lecturer_name"))

    if domain == DOMAIN_CROSS_MODULE or (has_course and has_lecturer):
        return {
            "route": ROUTE_CROSS_MODULE,
            "modules": [ROUTE_LECTURER, ROUTE_COURSE],
            "data_source": SOURCE_MYSQL,
            "intent": "cross_lecturer_course",
            "language": language,
            "resolved_entities": resolved_entities,
            "used_session_context": used_session_context,
            "clarification_message": None,
            "reason": "Câu hỏi cần đối chiếu cả dữ liệu Giảng viên và Môn học/Đồ án trên MySQL.",
        }

    # 6. Câu hỏi thuộc miền Môn học (Course)
    if domain == DOMAIN_COURSE:
        source = _choose_course_source(analysis, resolved_entities)
        return {
            "route": ROUTE_COURSE,
            "modules": [ROUTE_COURSE],
            "data_source": source,
            "intent": intent,
            "language": language,
            "resolved_entities": resolved_entities,
            "used_session_context": used_session_context,
            "clarification_message": None,
            "reason": (
                "Tra cứu thông tin môn học có cấu trúc trực tiếp từ MySQL."
                if source == SOURCE_MYSQL
                else "Tìm kiếm môn học theo ngữ nghĩa trên Qdrant."
            ),
        }

    # 7. Câu hỏi thuộc miền Giảng viên (Lecturer)
    if domain == DOMAIN_LECTURER:
        source = _choose_lecturer_source(analysis, resolved_entities)
        return {
            "route": ROUTE_LECTURER,
            "modules": [ROUTE_LECTURER],
            "data_source": source,
            "intent": intent,
            "language": language,
            "resolved_entities": resolved_entities,
            "used_session_context": used_session_context,
            "clarification_message": None,
            "reason": (
                "Tra cứu thông tin giảng viên có cấu trúc trực tiếp từ MySQL."
                if source == SOURCE_MYSQL
                else "Tìm kiếm thông tin giảng viên theo ngữ nghĩa trên Qdrant."
            ),
        }

    # 8. Trường hợp mặc định an toàn nếu domain không xác định
    return {
        "route": ROUTE_CLARIFY,
        "modules": [],
        "data_source": None,
        "intent": intent,
        "language": language,
        "resolved_entities": resolved_entities,
        "used_session_context": False,
        "clarification_message": _build_clarification_message(language, None),
        "reason": "Không xác định được miền câu hỏi phù hợp.",
    }
