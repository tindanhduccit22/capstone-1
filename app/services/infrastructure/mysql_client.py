"""
Tầng kết nối và truy vấn trực tiếp MySQL (chỉ đọc - SELECT) cho dữ liệu có cấu trúc.

Chức năng chính:
- Khởi tạo SQLAlchemy engine khi cần dùng (lazy init) từ biến môi trường DATABASE_URL.
- Cung cấp các hàm đọc chính xác thông tin Môn học, Tiên quyết, Chương trình đào tạo K13,
  và liên kết Đồ án <-> Giảng viên từ 12 bảng trong database `chatbot_db`.
- Toàn bộ câu SQL đều chỉ đọc (SELECT) và dùng tham số ràng buộc (:param) để an toàn.
"""

import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.services.common import logger
from app.services.conversation.query_normalizer import normalize_text

# Lưu lại engine dùng chung để tái sử dụng connection pool, tránh tạo mới mỗi lần gọi
_ENGINE: Engine | None = None


def _get_database_url() -> str:
    """Đọc chuỗi kết nối DATABASE_URL từ biến môi trường."""
    url = (os.getenv("DATABASE_URL") or "").strip()
    if not url:
        raise RuntimeError(
            "Chưa cấu hình biến môi trường DATABASE_URL để kết nối MySQL."
        )
    return url


def get_engine() -> Engine:
    """
    Lấy SQLAlchemy Engine dùng chung (tạo ở lần gọi đầu tiên).
    Dùng pool_pre_ping=True để tự kiểm tra kết nối sống trước khi truy vấn.
    """
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = create_engine(
            _get_database_url(),
            pool_pre_ping=True,
        )
    return _ENGINE


# 1. CÁC HÀM PHỤ LẤY CHI TIẾT CTĐT VÀ TIÊN QUYẾT CỦA MỘT MÔN HỌC

def _fetch_curricula_for_codes(conn, course_codes: list[str]) -> dict[str, list[dict]]:
    """
    Lấy danh sách chương trình đào tạo (curricula) của một hoặc nhiều mã môn học.
    Mỗi môn có thể thuộc nhiều ngành khác nhau với trạng thái bắt buộc/tự chọn khác nhau.
    """
    if not course_codes:
        return {}

    # Tạo danh sách tham số :c0, :c1... an toàn thay vì nối chuỗi trực tiếp
    placeholders = ", ".join(f":c{i}" for i in range(len(course_codes)))
    params = {f"c{i}": code for i, code in enumerate(course_codes)}

    sql = text(f"""
        SELECT
            cc.course_code,
            cu.cohort,
            m.major_id,
            m.major_name,
            cg.block,
            cg.group_id,
            cg.group_name,
            cg.is_elective,
            cg.min_credits,
            cg.rule_note
        FROM CurriculumCourse cc
        JOIN CurriculumGroup cg ON cc.group_id = cg.group_id
        JOIN Curriculum cu ON cg.curriculum_id = cu.curriculum_id
        JOIN Major m ON cu.major_id = m.major_id
        WHERE cc.course_code IN ({placeholders})
        ORDER BY cc.course_code, cu.cohort, m.major_id, cg.display_order, cg.group_id
    """)

    grouped: dict[str, list[dict]] = {code: [] for code in course_codes}
    rows = conn.execute(sql, params).mappings().all()

    for row in rows:
        grouped[row["course_code"]].append({
            "cohort": row["cohort"],
            "major_id": int(row["major_id"]),
            "major": row["major_name"],
            "block": row["block"],
            "group_id": int(row["group_id"]),
            "group_name": row["group_name"],
            "is_elective": bool(row["is_elective"]),
            "min_credits": int(row["min_credits"]) if row["min_credits"] is not None else None,
            "rule_note": row["rule_note"],
        })

    return grouped


def _fetch_prerequisites_for_codes(conn, course_codes: list[str]) -> dict[str, list[dict]]:
    """
    Lấy danh sách điều kiện tiên quyết của một hoặc nhiều mã môn học,
    gom theo đúng cấu trúc `prerequisite_groups`:
      - Cùng `option_group`: các môn thay thế nhau (HOẶC - OR).
      - Khác `option_group`: phải thỏa mãn tất cả các nhóm (VÀ - AND).
    """
    if not course_codes:
        return {}

    placeholders = ", ".join(f":c{i}" for i in range(len(course_codes)))
    params = {f"c{i}": code for i, code in enumerate(course_codes)}

    sql = text(f"""
        SELECT
            cp.course_code,
            cp.required_code,
            req.course_name AS required_name,
            cp.option_group,
            cp.kind
        FROM CoursePrerequisite cp
        JOIN Course req ON cp.required_code = req.course_code
        WHERE cp.course_code IN ({placeholders})
        ORDER BY cp.course_code, cp.option_group, cp.required_code ASC
    """)

    # Gom tạm theo cấu trúc: course_code -> {option_group -> [required_courses]}
    raw_groups: dict[str, dict[int, list[dict]]] = {code: {} for code in course_codes}
    rows = conn.execute(sql, params).mappings().all()

    for row in rows:
        code = row["course_code"]
        group_num = int(row["option_group"])
        raw_groups[code].setdefault(group_num, []).append({
            "required_code": row["required_code"],
            "required_name": row["required_name"],
            "kind": row["kind"],
        })

    # Chuyển về danh sách prerequisite_groups chuẩn khớp với schema của hệ thống
    result: dict[str, list[dict]] = {}
    for code in course_codes:
        groups = []
        for group_num in sorted(raw_groups[code].keys()):
            groups.append({
                "option_group": group_num,
                "required_courses": raw_groups[code][group_num],
            })
        result[code] = groups

    return result


def _build_course_record(
    course_row: dict,
    curricula: list[dict],
    prerequisite_groups: list[dict],
) -> dict:
    """Đóng gói một bản ghi môn học đầy đủ chuẩn hóa từ MySQL."""
    code = course_row["course_code"]
    return {
        "course_code": code,
        "course_name": course_row["course_name"],
        "credits": int(course_row["credits"]),
        "ielts_requirement": course_row["ielts_requirement"],
        "curricula": curricula,
        "prerequisite_groups": prerequisite_groups,
        "source": "mysql",
        "source_id": f"course:{code}",
        "citation": f"MySQL:Course:{code}",
    }


# 2. CÁC HÀM TRUY VẤN MÔN HỌC CHÍNH (COURSE QUERIES)

def get_course_by_code(course_code: str) -> dict | None:
    """
    Tra cứu chính xác 1 môn học theo mã môn (vd: "CSW 480") trực tiếp từ MySQL.
    Trả về None nếu mã môn không tồn tại trong bảng Course.
    """
    if not course_code:
        return None

    sql = text("""
        SELECT course_code, course_name, credits, ielts_requirement
        FROM Course
        WHERE course_code = :code
        LIMIT 1
    """)

    try:
        with get_engine().connect() as conn:
            row = conn.execute(sql, {"code": course_code}).mappings().first()
            if not row:
                return None

            code = row["course_code"]
            curricula_map = _fetch_curricula_for_codes(conn, [code])
            prereq_map = _fetch_prerequisites_for_codes(conn, [code])
            return _build_course_record(
                dict(row),
                curricula_map.get(code, []),
                prereq_map.get(code, []),
            )
    except Exception:
        logger.exception("Lỗi truy vấn MySQL get_course_by_code(%s)", course_code)
        raise


def get_courses_by_codes(course_codes: list[str]) -> list[dict]:
    """
    Tra cứu danh sách nhiều môn học theo danh sách mã môn chuẩn (giữ nguyên thứ tự đầu vào).
    """
    if not course_codes:
        return []

    placeholders = ", ".join(f":c{i}" for i in range(len(course_codes)))
    params = {f"c{i}": code for i, code in enumerate(course_codes)}

    sql = text(f"""
        SELECT course_code, course_name, credits, ielts_requirement
        FROM Course
        WHERE course_code IN ({placeholders})
    """)

    try:
        with get_engine().connect() as conn:
            rows = conn.execute(sql, params).mappings().all()
            if not rows:
                return []

            rows_by_code = {row["course_code"]: dict(row) for row in rows}
            found_codes = [code for code in course_codes if code in rows_by_code]

            curricula_map = _fetch_curricula_for_codes(conn, found_codes)
            prereq_map = _fetch_prerequisites_for_codes(conn, found_codes)

            return [
                _build_course_record(
                    rows_by_code[code],
                    curricula_map.get(code, []),
                    prereq_map.get(code, []),
                )
                for code in found_codes
            ]
    except Exception:
        logger.exception("Lỗi truy vấn MySQL get_courses_by_codes(%s)", course_codes)
        raise


def search_courses_by_name(course_name: str, limit: int = 10) -> list[dict]:
    """
    Tìm môn học theo tên trong bảng Course (hỗ trợ cả tiếng Việt có dấu và không dấu).
    Ưu tiên khớp chính xác tên trước, sau đó mới đến khớp chứa chuỗi con.
    """
    target = normalize_text(course_name)
    if not target:
        return []

    sql = text("""
        SELECT course_code, course_name, credits, ielts_requirement
        FROM Course
        ORDER BY course_code ASC
    """)

    try:
        with get_engine().connect() as conn:
            rows = conn.execute(sql).mappings().all()

            exact_rows = []
            partial_rows = []

            for row in rows:
                normalized_name = normalize_text(row["course_name"])
                if normalized_name == target:
                    exact_rows.append(dict(row))
                elif target in normalized_name or normalized_name in target:
                    partial_rows.append(dict(row))

            # Nếu có khớp chính xác hoàn toàn thì ưu tiên trả về khớp chính xác
            matched_rows = (exact_rows or partial_rows)[:limit]
            if not matched_rows:
                return []

            found_codes = [row["course_code"] for row in matched_rows]
            curricula_map = _fetch_curricula_for_codes(conn, found_codes)
            prereq_map = _fetch_prerequisites_for_codes(conn, found_codes)

            return [
                _build_course_record(
                    row,
                    curricula_map.get(row["course_code"], []),
                    prereq_map.get(row["course_code"], []),
                )
                for row in matched_rows
            ]
    except Exception:
        logger.exception("Lỗi truy vấn MySQL search_courses_by_name(%s)", course_name)
        raise


def filter_courses(
    major: str | None = None,
    major_id: int | None = None,
    cohort: str | None = None,
    group_name: str | None = None,
    is_elective: bool | None = None,
) -> list[dict]:
    """
    Lọc danh sách môn học theo các điều kiện cấu trúc của chương trình đào tạo
    (ngành, khóa, tên nhóm môn, bắt buộc/tự chọn) trực tiếp từ MySQL.
    Mỗi môn trả về vẫn giữ đúng danh sách `curricula` khớp điều kiện lọc.
    """
    conditions = []
    params = {}

    if major:
        conditions.append("m.major_name = :major")
        params["major"] = major

    if major_id is not None:
        conditions.append("m.major_id = :major_id")
        params["major_id"] = major_id

    if cohort:
        conditions.append("cu.cohort = :cohort")
        params["cohort"] = cohort

    if is_elective is not None:
        conditions.append("cg.is_elective = :is_elective")
        params["is_elective"] = 1 if is_elective else 0

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    sql = text(f"""
        SELECT
            c.course_code,
            c.course_name,
            c.credits,
            c.ielts_requirement,
            cu.cohort,
            m.major_id,
            m.major_name,
            cg.block,
            cg.group_id,
            cg.group_name,
            cg.is_elective,
            cg.min_credits,
            cg.rule_note
        FROM Course c
        JOIN CurriculumCourse cc ON c.course_code = cc.course_code
        JOIN CurriculumGroup cg ON cc.group_id = cg.group_id
        JOIN Curriculum cu ON cg.curriculum_id = cu.curriculum_id
        JOIN Major m ON cu.major_id = m.major_id
        {where_clause}
        ORDER BY m.major_id, cg.display_order, cc.display_order, c.course_code ASC
    """)

    normalized_group_filter = normalize_text(group_name) if group_name else ""

    try:
        with get_engine().connect() as conn:
            rows = conn.execute(sql, params).mappings().all()

            courses_by_code: dict[str, dict] = {}
            curricula_by_code: dict[str, list[dict]] = {}
            ordered_codes: list[str] = []

            for row in rows:
                # Lọc mềm theo tên nhóm môn (hỗ trợ tiếng Việt không dấu / viết tắt tên nhóm)
                if normalized_group_filter:
                    norm_group = normalize_text(row["group_name"])
                    norm_block = normalize_text(row["block"])
                    if (
                        normalized_group_filter not in norm_group
                        and normalized_group_filter not in norm_block
                    ):
                        continue

                code = row["course_code"]
                if code not in courses_by_code:
                    courses_by_code[code] = {
                        "course_code": code,
                        "course_name": row["course_name"],
                        "credits": row["credits"],
                        "ielts_requirement": row["ielts_requirement"],
                    }
                    curricula_by_code[code] = []
                    ordered_codes.append(code)

                curricula_by_code[code].append({
                    "cohort": row["cohort"],
                    "major_id": int(row["major_id"]),
                    "major": row["major_name"],
                    "block": row["block"],
                    "group_id": int(row["group_id"]),
                    "group_name": row["group_name"],
                    "is_elective": bool(row["is_elective"]),
                    "min_credits": int(row["min_credits"]) if row["min_credits"] is not None else None,
                    "rule_note": row["rule_note"],
                })

            if not ordered_codes:
                return []

            prereq_map = _fetch_prerequisites_for_codes(conn, ordered_codes)

            return [
                _build_course_record(
                    courses_by_code[code],
                    curricula_by_code[code],
                    prereq_map.get(code, []),
                )
                for code in ordered_codes
            ]
    except Exception:
        logger.exception("Lỗi truy vấn MySQL filter_courses")
        raise


def get_courses_requiring(required_code: str) -> list[dict]:
    """
    Tìm các môn học có yêu cầu học môn `required_code` trước
    (ví dụ: "Học xong CSE 201 thì mở khóa những môn nào?").
    """
    if not required_code:
        return []

    sql = text("""
        SELECT
            c.course_code,
            c.course_name,
            c.credits,
            cp.option_group,
            cp.kind
        FROM CoursePrerequisite cp
        JOIN Course c ON cp.course_code = c.course_code
        WHERE cp.required_code = :required_code
        ORDER BY c.course_code ASC
    """)

    try:
        with get_engine().connect() as conn:
            rows = conn.execute(sql, {"required_code": required_code}).mappings().all()
            return [
                {
                    "course_code": row["course_code"],
                    "course_name": row["course_name"],
                    "credits": int(row["credits"]),
                    "option_group": int(row["option_group"]),
                    "kind": row["kind"],
                    "source": "mysql",
                    "citation": f"MySQL:CoursePrerequisite:{row['course_code']}",
                }
                for row in rows
            ]
    except Exception:
        logger.exception("Lỗi truy vấn MySQL get_courses_requiring(%s)", required_code)
        raise


# 3. TRUY VẤN LIÊN KẾT ĐỒ ÁN <-> GIẢNG VIÊN (PHỤC VỤ CROSS-MODULE)

def get_project_lecturers_by_course_code(course_code: str) -> list[dict]:
    """
    Lấy danh sách giảng viên có liên kết hướng dẫn đồ án/thực tập của mã môn `course_code`
    dựa trên khóa ngoại thật `Project.project_code -> Course.course_code`.
    Trả về danh sách rỗng nếu môn học không có dữ liệu phân công trong bảng Project.
    """
    if not course_code:
        return []

    sql = text("""
        SELECT
            p.project_code,
            p.project_name,
            l.lecturer_id,
            l.lecturer_name,
            l.email,
            l.phone_number,
            m.major_name
        FROM Project p
        JOIN LecturerProject lp
            ON p.project_id = lp.project_id AND p.major_id = lp.major_id
        JOIN Lecturer l
            ON lp.lecturer_id = l.lecturer_id AND lp.major_id = l.major_id
        JOIN Major m ON l.major_id = m.major_id
        WHERE p.project_code = :course_code
        ORDER BY l.lecturer_name ASC
    """)

    try:
        with get_engine().connect() as conn:
            rows = conn.execute(sql, {"course_code": course_code}).mappings().all()
            return [
                {
                    "project_code": row["project_code"],
                    "project_name": row["project_name"],
                    "lecturer_id": int(row["lecturer_id"]),
                    "lecturer_name": row["lecturer_name"],
                    "email": row["email"],
                    "phone_number": row["phone_number"],
                    "major": row["major_name"],
                    "source": "mysql",
                    "citation": f"MySQL:LecturerProject:{row['project_code']}:{row['lecturer_id']}",
                }
                for row in rows
            ]
    except Exception:
        logger.exception(
            "Lỗi truy vấn MySQL get_project_lecturers_by_course_code(%s)",
            course_code,
        )
        raise


# 4. TRUY VẤN THÔNG TIN LIÊN HỆ GIẢNG VIÊN TRỰC TIẾP TỪ MYSQL (PHASE 6)

def get_lecturer_contact_by_name(lecturer_name: str) -> dict | None:
    """
    Tra cứu trực tiếp email, số điện thoại và chuyên ngành của 1 giảng viên từ MySQL.
    Hỗ trợ so khớp tên có dấu hoặc không dấu bằng normalize_text().
    """
    target = normalize_text(lecturer_name)
    if not target:
        return None

    sql = text("""
        SELECT
            l.lecturer_id,
            l.lecturer_name,
            l.email,
            l.phone_number,
            m.major_id,
            m.major_name
        FROM Lecturer l
        JOIN Major m ON l.major_id = m.major_id
        ORDER BY l.lecturer_id ASC
    """)

    try:
        with get_engine().connect() as conn:
            rows = conn.execute(sql).mappings().all()
            for row in rows:
                if normalize_text(row["lecturer_name"]) == target:
                    return {
                        "lecturer_id": int(row["lecturer_id"]),
                        "lecturer_name": row["lecturer_name"],
                        "email": row["email"],
                        "phone": row["phone_number"],
                        "major_id": int(row["major_id"]),
                        "major": row["major_name"],
                        "source": "mysql",
                        "citation": f"MySQL:Lecturer:{row['lecturer_id']}",
                    }
            return None
    except Exception:
        logger.exception(
            "Lỗi truy vấn MySQL get_lecturer_contact_by_name(%s)",
            lecturer_name,
        )
        raise


def find_lecturer_names_by_contact(
    email: str = "",
    phone_number: str = "",
) -> list[str]:
    """
    Tìm tên giảng viên sở hữu email và/hoặc số điện thoại trực tiếp từ bảng Lecturer trong MySQL.
    """
    conditions = []
    params = {}

    if email:
        conditions.append("LOWER(l.email) = :email")
        params["email"] = email.strip().lower()

    if phone_number:
        conditions.append("l.phone_number = :phone_number")
        params["phone_number"] = phone_number.strip()

    if not conditions:
        return []

    sql = text(f"""
        SELECT l.lecturer_name
        FROM Lecturer l
        WHERE {' AND '.join(conditions)}
        ORDER BY l.lecturer_name ASC
    """)

    try:
        with get_engine().connect() as conn:
            rows = conn.execute(sql, params).mappings().all()
            return [row["lecturer_name"] for row in rows if row.get("lecturer_name")]
    except Exception:
        logger.exception("Lỗi truy vấn MySQL find_lecturer_names_by_contact")
        raise
