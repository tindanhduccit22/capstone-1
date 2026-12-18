"""
Quy tắc diễn giải dữ liệu học vụ cho Môn học (Phase 5).

File này viết bằng Python thuần, không phụ thuộc MySQL, Qdrant hay OpenAI
để có thể tái sử dụng trực tiếp ở tầng sinh câu trả lời và các module sau này.

Gồm 2 phần chính:
1. Diễn giải điều kiện tiên quyết (Prerequisite interpretation):
   - Các môn trong cùng `option_group` có quan hệ HOẶC (OR).
   - Các `option_group` khác nhau có quan hệ VÀ (AND).
   - Giữ nguyên ý nghĩa trường `kind` (PREREQUISITE / PRIOR_STUDY).
   - Phân biệt rõ "không có tiên quyết" ([]) với "thiếu dữ liệu tiên quyết" (None).
2. Diễn giải chương trình đào tạo (Curriculum interpretation):
   - Tách rõ theo từng cặp (ngành, khóa) để không trộn lẫn trạng thái bắt buộc/tự chọn.
"""

from app.services.conversation.query_normalizer import normalize_text

# Nhãn hiển thị cho cột `kind` trong bảng CoursePrerequisite
KIND_LABELS = {
    "vi": {
        "PREREQUISITE": "tiên quyết",
        "PRIOR_STUDY": "học trước",
    },
    "en": {
        "PREREQUISITE": "prerequisite",
        "PRIOR_STUDY": "prior study",
    },
}


# PHẦN 1: DIỄN GIẢI ĐIỀU KIỆN TIÊN QUYẾT (PREREQUISITE LOGIC - AND / OR)

def _format_kind_label(kind: str | None, language: str) -> str:
    """Đổi mã `kind` (PREREQUISITE / PRIOR_STUDY) sang nhãn đọc hiểu theo ngôn ngữ."""
    lang = "en" if language == "en" else "vi"
    normalized_kind = (kind or "PREREQUISITE").strip().upper()
    return KIND_LABELS[lang].get(normalized_kind, normalized_kind)


def interpret_prerequisites(
    prerequisite_groups: list[dict] | None,
    language: str = "vi",
) -> dict:
    """
    Diễn giải cấu trúc `prerequisite_groups` thành dữ liệu chuẩn và câu mô tả rõ ràng.

    Quy tắc:
    - `prerequisite_groups is None` -> thiếu dữ liệu ("unknown"), KHÔNG suy diễn là không có tiên quyết.
    - `prerequisite_groups == []`   -> môn học không có điều kiện tiên quyết ("none").
    - Cùng `option_group`           -> quan hệ OR (chỉ cần thỏa 1 môn trong nhóm).
    - Khác `option_group`           -> quan hệ AND (phải thỏa tất cả các nhóm).
    """
    lang = "en" if language == "en" else "vi"

    # Trường hợp 1: Thiếu dữ liệu tiên quyết (None) -> không được khẳng định là không có tiên quyết
    if prerequisite_groups is None:
        return {
            "status": "unknown",
            "has_prerequisites": None,
            "groups": [],
            "expression": "",
            "summary": (
                "Prerequisite data is unavailable for this course."
                if lang == "en"
                else "Chưa có dữ liệu điều kiện tiên quyết cho môn học này."
            ),
        }

    # Trường hợp 2: Danh sách rỗng -> bản ghi đầy đủ và xác nhận không có môn tiên quyết
    if len(prerequisite_groups) == 0:
        return {
            "status": "none",
            "has_prerequisites": False,
            "groups": [],
            "expression": "",
            "summary": (
                "This course has no prerequisites."
                if lang == "en"
                else "Môn học này không có môn tiên quyết."
            ),
        }

    # Trường hợp 3: Có 1 hoặc nhiều option_group -> chuẩn hóa và sắp xếp theo option_group tăng dần
    sorted_groups = sorted(
        prerequisite_groups,
        key=lambda item: int(item.get("option_group", 0)),
    )

    or_joiner = " OR " if lang == "en" else " HOẶC "
    and_joiner = " AND " if lang == "en" else " VÀ "

    parsed_groups: list[dict] = []
    expression_parts: list[str] = []
    summary_parts: list[str] = []

    for group in sorted_groups:
        group_id = int(group.get("option_group", 0))
        raw_courses = group.get("required_courses") or []

        # Lọc các phần tử hợp lệ có mã môn
        valid_courses = []
        for item in raw_courses:
            req_code = (item.get("required_code") or "").strip()
            if not req_code:
                continue
            req_name = (item.get("required_name") or "").strip()
            kind = (item.get("kind") or "PREREQUISITE").strip().upper()
            valid_courses.append({
                "required_code": req_code,
                "required_name": req_name,
                "kind": kind,
                "kind_label": _format_kind_label(kind, lang),
            })

        if not valid_courses:
            continue

        # Biểu thức ngắn theo mã môn: vd "(MATH 103 OR MATH 111)"
        code_expr = or_joiner.join(c["required_code"] for c in valid_courses)
        if len(valid_courses) > 1 and len(sorted_groups) > 1:
            code_expr = f"({code_expr})"
        expression_parts.append(code_expr)

        # Mô tả đầy đủ kèm tên môn và nhãn `kind` (nếu khác mặc định PREREQUISITE thì ghi rõ)
        detail_items = []
        for c in valid_courses:
            text = f"{c['required_code']} ({c['required_name']})" if c["required_name"] else c["required_code"]
            if c["kind"] != "PREREQUISITE":
                text = f"{text} [{c['kind_label']}]"
            detail_items.append(text)

        group_summary = or_joiner.join(detail_items)
        if len(detail_items) > 1 and len(sorted_groups) > 1:
            group_summary = f"({group_summary})"
        summary_parts.append(group_summary)

        parsed_groups.append({
            "option_group": group_id,
            "operator": "OR" if len(valid_courses) > 1 else "SINGLE",
            "required_courses": valid_courses,
        })

    # Nếu dữ liệu đầu vào bị rỗng hoàn toàn sau khi lọc các dòng không hợp lệ
    if not parsed_groups:
        return {
            "status": "unknown",
            "has_prerequisites": None,
            "groups": [],
            "expression": "",
            "summary": (
                "Prerequisite data is incomplete for this course."
                if lang == "en"
                else "Dữ liệu điều kiện tiên quyết của môn học này chưa đầy đủ."
            ),
        }

    return {
        "status": "has_prerequisites",
        "has_prerequisites": True,
        "groups": parsed_groups,
        "expression": and_joiner.join(expression_parts),
        "summary": and_joiner.join(summary_parts),
    }


# PHẦN 2: DIỄN GIẢI CHƯƠNG TRÌNH ĐÀO TẠO (CURRICULUM INTERPRETATION)

def filter_curricula(
    curricula: list[dict] | None,
    major: str | None = None,
    major_id: int | None = None,
    cohort: str | None = None,
) -> list[dict]:
    """
    Lọc danh sách `curricula` của 1 môn học theo ngành (`major` / `major_id`) và khóa (`cohort`).
    Giúp không trộn lẫn thông tin giữa các ngành hoặc các khóa khác nhau.
    """
    if not curricula:
        return []

    norm_major = normalize_text(major) if major else ""
    norm_cohort = cohort.strip().upper() if isinstance(cohort, str) and cohort.strip() else ""

    matched = []
    for item in curricula:
        if major_id is not None and item.get("major_id") != major_id:
            continue

        if norm_major and normalize_text(item.get("major") or "") != norm_major:
            continue

        if norm_cohort and (item.get("cohort") or "").strip().upper() != norm_cohort:
            continue

        matched.append(item)

    return matched


def interpret_curriculum(
    curricula: list[dict] | None,
    major: str | None = None,
    major_id: int | None = None,
    cohort: str | None = None,
    language: str = "vi",
) -> dict:
    """
    Diễn giải thông tin chương trình đào tạo của một môn học, tách rõ từng cặp (ngành, khóa).

    Không gộp chung trạng thái bắt buộc/tự chọn (is_elective) giữa 2 ngành thành một câu chung,
    vì cùng 1 môn có thể là bắt buộc ở ngành SE nhưng là tự chọn ở ngành CNDC.
    """
    lang = "en" if language == "en" else "vi"

    # Trường hợp thiếu dữ liệu CTĐT
    if curricula is None:
        return {
            "status": "unknown",
            "entries": [],
            "lines": [],
            "summary": (
                "Curriculum data is unavailable for this course."
                if lang == "en"
                else "Chưa có dữ liệu chương trình đào tạo cho môn học này."
            ),
        }

    filtered = filter_curricula(curricula, major=major, major_id=major_id, cohort=cohort)

    if not filtered:
        if major or cohort:
            msg = (
                "This course does not appear in the requested major/cohort curriculum."
                if lang == "en"
                else "Môn học này không thuộc chương trình đào tạo của ngành/khóa được hỏi."
            )
        else:
            msg = (
                "No curriculum membership recorded for this course."
                if lang == "en"
                else "Môn học này chưa được gắn vào chương trình đào tạo nào."
            )
        return {
            "status": "not_found",
            "entries": [],
            "lines": [],
            "summary": msg,
        }

    entries: list[dict] = []
    lines: list[str] = []

    for item in filtered:
        item_cohort = (item.get("cohort") or "").strip()
        item_major = (item.get("major") or "").strip()
        group_name = (item.get("group_name") or "").strip()
        is_elective = bool(item.get("is_elective"))

        if lang == "en":
            status_label = "elective" if is_elective else "compulsory"
            line = (
                f"Cohort {item_cohort}, Major {item_major}: "
                f"group '{group_name}' ({status_label})."
            )
        else:
            status_label = "tự chọn" if is_elective else "bắt buộc"
            line = (
                f"Khóa {item_cohort}, ngành {item_major}: "
                f"thuộc nhóm {group_name} (môn {status_label})."
            )

        entries.append({
            "cohort": item_cohort,
            "major_id": item.get("major_id"),
            "major": item_major,
            "block": item.get("block"),
            "group_id": item.get("group_id"),
            "group_name": group_name,
            "is_elective": is_elective,
            "status_label": status_label,
            "min_credits": item.get("min_credits"),
            "rule_note": item.get("rule_note"),
        })
        lines.append(line)

    return {
        "status": "found",
        "entries": entries,
        "lines": lines,
        "summary": "\n".join(lines),
    }
