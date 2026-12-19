"""
Bộ điều phối hội thoại trung tâm (Conversation Orchestrator - Phase 8).

Nhiệm vụ:
1. Nhận câu hỏi và kết quả phân tích từ Phase 2 (query_analyzer.py).
2. Lấy ngữ cảnh phiên hiện tại (giảng viên đang hỏi, lựa chọn trùng tên đang chờ,
   và môn học đang hỏi khi mở rộng ở Phase 9).
3. Gọi Phase 3 (route_query) để chọn đúng tuyến xử lý:
   - out_of_scope : trả lời cố định (chào hỏi, Capstone 2, prompt injection, ngoài phạm vi).
   - clarify      : hỏi làm rõ lại sinh viên (không gọi DB).
   - course       : gọi Phase 4 (course_retriever) -> Phase 7 (stream_course_answer).
   - cross_module : gọi đối chiếu đồ án <-> giảng viên từ MySQL -> Phase 7 (stream_cross_module_answer).
   - lecturer     : gọi Lecturer Module (lecturer_service.handle_lecturer_query).
4. Xử lý lỗi độc lập giữa các module và không gọi trùng Retriever.
"""

from collections.abc import Iterator

from app.services.answer_generator import (
    format_course_answer,
    format_out_of_scope_answer,
    stream_course_answer,
    stream_cross_module_answer,
)
from app.services.chat_state import (
    clear_pending_selection,
    get_active_course,
    get_active_lecturer,
    get_pending_selection,
    remember_active_course,
    remember_active_lecturer,
)
from app.services.common import DEFAULT_TOP_K, logger
from app.services.conversation.query_analyzer import analyze_query_offline
from app.services.conversation.query_normalizer import normalize_text
from app.services.conversation.query_router import (
    ROUTE_CLARIFY,
    ROUTE_COURSE,
    ROUTE_CROSS_MODULE,
    ROUTE_LECTURER,
    ROUTE_OUT_OF_SCOPE,
    route_query,
)
from app.services.conversation.query_schema import DOMAIN_LECTURER
from app.services.domain.course_source_manifest import (
    build_citation_footer,
    format_course_citation_labels,
)
from app.services.modules.lecturer_service import (
    handle_lecturer_query,
    is_compare_lecturer_question,
)
from app.services.retrieval.course_retriever import (
    retrieve_course_data,
    retrieve_course_supervisors,
    retrieve_courses_by_filters,
    retrieve_courses_by_name,
)


def _ensure_analysis_structure(query: str, filters: dict | None) -> dict:
    """
    Đảm bảo `filters` luôn có cấu trúc chuẩn của Phase 2 (có trường `domain`, `intent`, `language`).
    Hỗ trợ tương thích ngược nếu caller cũ truyền dict Lecturer chưa có trường `domain`.
    """
    if not filters:
        return analyze_query_offline(query)

    analysis = dict(filters)

    # Nếu câu hỏi là so sánh số lượng giảng viên 2 ngành -> luôn thuộc miền lecturer
    if is_compare_lecturer_question(query):
        analysis["domain"] = DOMAIN_LECTURER
        analysis.setdefault("intent", "lecturer_compare")
        analysis.setdefault("query_type", "other")
        analysis.setdefault("language", "vi")
        return analysis

    # Nếu caller mới (Phase 2) đã có sẵn domain -> dùng luôn
    if analysis.get("domain"):
        return analysis

    # Tương thích ngược với caller cũ chỉ truyền các trường Lecturer
    lecturer_keys = ("lecturer_name", "lecturer_id", "email", "phone_number", "research_areas")
    if any(analysis.get(k) for k in lecturer_keys) or analysis.get("query_type") in ("list", "list_all"):
        analysis["domain"] = DOMAIN_LECTURER
        analysis.setdefault("intent", "lecturer_info")
        analysis.setdefault("language", "vi")
        return analysis

    # Trường hợp còn lại: kết hợp phân tích offline để bổ sung domain/course_code
    offline = analyze_query_offline(query)
    offline.update(analysis)
    return offline


def _asks_same_group_courses(query: str) -> bool:
    """Kiểm tra người dùng có đang hỏi các môn khác cùng nhóm với môn vừa nêu không."""
    text = normalize_text(query)
    patterns = (
        "cung nhom",
        "nhom nay con mon nao",
        "nhom do con mon nao",
        "same group",
        "other courses in",
    )
    return any(phrase in text for phrase in patterns)


def _format_same_group_answer(
    source_course: dict,
    major_filter: str | None,
    cohort_filter: str | None,
    language: str,
) -> str:
    """
    Trả lời câu hỏi nối tiếp "Còn môn nào cùng nhóm không?" bằng dữ liệu thật từ MySQL,
    tách rõ từng ngành/khóa mà môn hiện tại đang thuộc về.
    """
    is_en = language == "en"
    source_code = source_course["course_code"]
    source_name = source_course["course_name"]
    curricula = source_course.get("curricula") or []

    # Lọc theo ngành/khóa nếu câu hỏi có nêu rõ
    if major_filter:
        norm_major = normalize_text(major_filter)
        curricula = [c for c in curricula if normalize_text(c.get("major") or "") == norm_major]
    if cohort_filter:
        norm_cohort = cohort_filter.strip().upper()
        curricula = [c for c in curricula if (c.get("cohort") or "").strip().upper() == norm_cohort]

    if not curricula:
        if is_en:
            return f"No curriculum group data is recorded for {source_code} ({source_name})."
        return f"Chưa có thông tin nhóm môn học cho môn {source_code} ({source_name})."

    sections = []
    cited_courses = [source_course]

    for entry in curricula:
        group_name = entry["group_name"]
        major = entry["major"]
        cohort = entry["cohort"]
        siblings = retrieve_courses_by_filters(
            major=major,
            cohort=cohort,
            group_name=group_name,
        )
        # Lọc các môn khác cùng nhóm (trừ chính môn đang hỏi)
        other_courses = [
            c for c in siblings
            if c["course_code"] != source_code
        ]
        cited_courses.extend(other_courses)

        if not other_courses:
            text = (
                f"In Cohort {cohort}, Major {major}, group '{group_name}', "
                f"{source_code} is the only recorded course."
                if is_en
                else f"Ở khóa {cohort}, ngành {major}, nhóm '{group_name}' chỉ có duy nhất môn {source_code}."
            )
            sections.append(text)
            continue

        header = (
            f"Other courses in the same group as {source_code} ({source_name}) - "
            f"Cohort {cohort}, Major {major}, group '{group_name}' ({len(other_courses)} courses):"
            if is_en
            else f"Các môn khác cùng nhóm với {source_code} ({source_name}) - "
            f"Khóa {cohort}, ngành {major}, nhóm '{group_name}' ({len(other_courses)} môn):"
        )
        lines = [header]
        for idx, item in enumerate(other_courses, start=1):
            unit = "credits" if is_en else "tín chỉ"
            lines.append(f"{idx}. {item['course_code']} - {item['course_name']} ({item['credits']} {unit})")
        sections.append("\n".join(lines))

    body = "\n\n".join(sections)
    labels = format_course_citation_labels(
        cited_courses,
        ["course_code", "course_name", "curricula", "group_name"],
    )
    footer = build_citation_footer(labels, language=language)
    return f"{body}{footer}"


def _handle_course_route(
    query: str,
    decision: dict,
    top_k: int,
    session_id: str | None,
) -> Iterator[str]:
    """Xử lý nhánh Course: gọi đúng 1 lần retrieve_course_data(), cập nhật active_course rồi stream câu trả lời."""
    language = decision.get("language") or "vi"
    entities = decision.get("resolved_entities") or {}

    try:
        retrieval_result = retrieve_course_data(
            query=query,
            decision=decision,
            top_k=top_k,
        )
    except Exception:
        logger.exception("Lỗi truy xuất dữ liệu Course (source=%s).", decision.get("data_source"))
        if language == "en":
            yield "Sorry, I encountered an error while retrieving course data. Please try again later."
        else:
            yield "Xin lỗi, hệ thống gặp lỗi khi tra cứu dữ liệu môn học. Bạn vui lòng thử lại sau."
        return

    # Ghi nhớ môn học đang trao đổi vào phiên nếu tìm được đúng 1 môn học xác định
    courses = retrieval_result.get("courses") or []
    if len(courses) == 1 and courses[0].get("course_code"):
        remember_active_course(session_id, courses[0]["course_code"])

        # Hỗ trợ câu hỏi nối tiếp "Còn môn nào cùng nhóm không?" dựa trên môn đang active
        if decision.get("intent") == "course_curriculum_group" and _asks_same_group_courses(query):
            try:
                yield _format_same_group_answer(
                    source_course=courses[0],
                    major_filter=entities.get("major"),
                    cohort_filter=entities.get("cohort"),
                    language=language,
                )
                return
            except Exception:
                logger.exception("Lỗi truy vấn danh sách môn cùng nhóm cho %s.", courses[0]["course_code"])

    yield from stream_course_answer(
        query=query,
        retrieval_result=retrieval_result,
        decision=decision,
    )


def _handle_cross_module_route(
    decision: dict,
    session_id: str | None,
) -> Iterator[str]:
    """
    Xử lý nhánh Cross-module (Giảng viên <-> Môn học / Đồ án) từ MySQL.
    Không gọi trùng Retriever và không để LLM tự bịa liên kết nếu môn không có trong bảng Project.
    """
    language = decision.get("language") or "vi"
    entities = decision.get("resolved_entities") or {}
    lecturer_name = entities.get("lecturer_name")
    course_code = entities.get("course_code")

    if not course_code and entities.get("course_codes"):
        course_code = entities["course_codes"][0]

    # Nếu người dùng nêu tên môn thay vì mã môn -> tìm mã môn từ MySQL trước
    if not course_code and entities.get("course_name"):
        try:
            matched_courses = retrieve_courses_by_name(entities["course_name"], limit=5)
        except Exception:
            logger.exception("Lỗi tìm môn học theo tên trong nhánh Cross-module.")
            if language == "en":
                yield "Sorry, I could not look up the course right now. Please try again later."
            else:
                yield "Xin lỗi, hệ thống gặp lỗi khi tìm môn học. Bạn vui lòng thử lại sau."
            return

        if len(matched_courses) == 1:
            course_code = matched_courses[0]["course_code"]
        elif len(matched_courses) > 1:
            # Tên môn mơ hồ -> hỏi sinh viên chọn đúng mã môn
            ambiguous_result = {
                "source": "mysql",
                "strategy": "course_name",
                "found": True,
                "is_ambiguous": True,
                "courses": matched_courses,
                "dependent_courses": [],
                "missing_codes": [],
                "citations": [c["citation"] for c in matched_courses],
            }
            yield format_course_answer(ambiguous_result, decision)
            return

    # Nếu vẫn chưa xác định được mã môn cụ thể -> hỏi làm rõ
    if not course_code:
        if language == "en":
            yield "Please specify the course code (e.g., CSW 480) to check lecturer supervision."
        else:
            yield "Bạn vui lòng cung cấp mã môn học cụ thể (ví dụ: CSW 480) để mình kiểm tra giảng viên hướng dẫn."
        return

    try:
        supervisor_result = retrieve_course_supervisors(course_code)
    except Exception:
        logger.exception("Lỗi truy vấn Cross-module cho mã môn %s.", course_code)
        if language == "en":
            yield "Sorry, I encountered an error while checking lecturer supervision data. Please try again later."
        else:
            yield "Xin lỗi, hệ thống gặp lỗi khi kiểm tra dữ liệu giảng viên hướng dẫn. Bạn vui lòng thử lại sau."
        return

    # Cập nhật song song cả active_course (nếu môn tồn tại) và active_lecturer (nếu nêu rõ)
    if session_id:
        if supervisor_result.get("course"):
            remember_active_course(session_id, supervisor_result["course"]["course_code"])
        if lecturer_name:
            remember_active_lecturer(session_id, lecturer_name)

    yield from stream_cross_module_answer(
        supervisor_result=supervisor_result,
        lecturer_name=lecturer_name,
        language=language,
    )


def handle_chat_stream(
    query: str,
    filters: dict | None = None,
    top_k: int = DEFAULT_TOP_K,
    session_id: str | None = None,
) -> Iterator[str]:
    """
    Hàm điều phối luồng hội thoại chính cho endpoint POST /api/chat.
    """
    query = (query or "").strip()
    if not query:
        yield "Bạn vui lòng nhập câu hỏi cần hỗ trợ."
        return

    # Bước 1: Chuẩn hóa dữ liệu phân tích câu hỏi từ Phase 2 (giữ tương thích ngược)
    analysis = _ensure_analysis_structure(query, filters)

    # Bước 2: Đọc song song ngữ cảnh phiên hiện tại (môn học & giảng viên tách biệt nhau)
    active_course = get_active_course(session_id)
    active_lecturer = get_active_lecturer(session_id)
    has_pending_selection = get_pending_selection(session_id) is not None

    # Bước 3: Định tuyến câu hỏi bằng Phase 3 (Query Router)
    decision = route_query(
        analysis=analysis,
        active_course=active_course,
        active_lecturer=active_lecturer,
        has_pending_selection=has_pending_selection,
    )

    route = decision["route"]
    logger.info(
        "Orchestrator routed query -> route=%s | source=%s | intent=%s | reason=%s",
        route,
        decision.get("data_source"),
        decision.get("intent"),
        decision.get("reason"),
    )

    # Bước 4: Gọi đúng 1 tuyến xử lý, không gọi thừa Retriever không liên quan
    if route == ROUTE_OUT_OF_SCOPE:
        yield format_out_of_scope_answer(
            intent=decision.get("intent") or "out_of_scope",
            language=decision.get("language") or "vi",
        )
        return

    if route == ROUTE_CLARIFY:
        yield decision.get("clarification_message") or (
            "Bạn có thể nói rõ hơn câu hỏi về giảng viên hoặc môn học K13 khoa CIT được không?"
        )
        return

    if route == ROUTE_COURSE:
        # Người dùng đã chuyển sang hỏi môn học -> xóa trạng thái chờ chọn giảng viên trùng tên (nếu có)
        clear_pending_selection(session_id)
        yield from _handle_course_route(
            query=query,
            decision=decision,
            top_k=top_k,
            session_id=session_id,
        )
        return

    if route == ROUTE_CROSS_MODULE:
        clear_pending_selection(session_id)
        yield from _handle_cross_module_route(decision=decision, session_id=session_id)
        return

    if route == ROUTE_LECTURER:
        # Hợp nhất thực thể đã giải ngữ cảnh (nếu là follow-up) vào bộ lọc truyền cho Lecturer Module
        lecturer_filters = dict(analysis)
        lecturer_filters.update(decision.get("resolved_entities") or {})
        yield from handle_lecturer_query(
            query=query,
            filters=lecturer_filters,
            top_k=top_k,
            session_id=session_id,
        )
        return

    # Fallback an toàn cuối cùng
    yield decision.get("clarification_message") or (
        "Bạn có thể nói rõ hơn câu hỏi về giảng viên hoặc môn học K13 khoa CIT được không?"
    )
