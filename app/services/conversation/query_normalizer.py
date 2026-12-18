"""
Các hàm chuẩn hóa câu hỏi và trích xuất thông tin bằng quy tắc (Regex / từ khóa).
Chạy hoàn toàn bằng Python thuần (không cần gọi OpenAI) nên nhanh, ổn định và dễ kiểm thử.
"""

import re
import unicodedata

from app.services.conversation.query_schema import NON_COURSE_PREFIXES

# Regex bắt mã môn ngoại ngữ dạng đặc biệt trong DB: LNGS-C101, lngs j102, LNGSK103...
LNGS_CODE_PATTERN = re.compile(
    r"\b(LNGS)[\s\-_]*([CJK])[\s\-_]*(\d{3})\b",
    re.IGNORECASE,
)

# Regex bắt mã môn phổ thông: 3-4 chữ cái + khoảng trắng/gạch ngang (tùy chọn) + 3 chữ số
# Ví dụ: CSW 480, CSW480, csw-480, CSE 302, MATH 103, STAT101
STANDARD_CODE_PATTERN = re.compile(
    r"\b([A-Za-z]{3,4})[\s\-_]*(\d{3})\b"
)

# Regex bắt khóa học (cohort): K13, k12, khóa 13, khoa K13...
COHORT_PATTERN = re.compile(
    r"\b(?:khoa\s*)?k[\s\-]*(\d{1,2})\b|\bkhoa\s+(\d{1,2})\b",
    re.IGNORECASE,
)


def normalize_text(text: str) -> str:
    """
    Chuyển chuỗi về dạng chữ thường, bỏ dấu tiếng Việt và gộp khoảng trắng thừa.
    Ví dụ: "Môn CSW 480 có mấy tín chỉ?" -> "mon csw 480 co may tin chi?"
    """
    if not text:
        return ""

    # Tách ký tự có dấu thành chữ cái gốc + dấu phụ, rồi lọc bỏ dấu phụ
    decomposed = unicodedata.normalize("NFD", text.casefold())
    without_accents = "".join(
        char for char in decomposed
        if unicodedata.category(char) != "Mn"
    )
    # Đổi 'đ' thành 'd' và gộp nhiều khoảng trắng thành 1 dấu cách
    return " ".join(without_accents.replace("đ", "d").split())


def normalize_course_code(raw_code: str) -> str | None:
    """
    Chuẩn hóa một mã môn học về đúng định dạng lưu trong MySQL và Qdrant.
    Ví dụ:
      - "csw480"    -> "CSW 480"
      - "CSW-306"   -> "CSW 306"
      - "lngs j101" -> "LNGS-J101"
    Trả về None nếu chuỗi không đúng định dạng mã môn.
    """
    if not isinstance(raw_code, str):
        return None

    cleaned = raw_code.strip().upper()
    if not cleaned:
        return None

    # Trường hợp 1: Mã môn ngoại ngữ dạng LNGS-C101 / LNGS-J101 / LNGS-K101
    lngs_match = LNGS_CODE_PATTERN.fullmatch(cleaned)
    if lngs_match:
        prefix, lang_letter, number = lngs_match.groups()
        return f"{prefix.upper()}-{lang_letter.upper()}{number}"

    # Trường hợp 2: Mã môn tiêu chuẩn dạng "CSW 480", "MATH 103", "CSE 302"
    std_match = STANDARD_CODE_PATTERN.fullmatch(cleaned)
    if std_match:
        prefix, number = std_match.groups()
        prefix_upper = prefix.upper()
        if prefix_upper in NON_COURSE_PREFIXES:
            return None
        return f"{prefix_upper} {number}"

    return None


def extract_course_codes(query: str) -> list[str]:
    """
    Tìm tất cả mã môn học xuất hiện trong câu hỏi, giữ đúng thứ tự và loại bỏ trùng lặp.
    Hỗ trợ các cách viết: "CSW 480", "CSW480", "csw 480", "CSW-480", "lngs-j101"...
    """
    if not query:
        return []

    found_with_position: list[tuple[int, str]] = []
    used_spans: list[tuple[int, int]] = []

    # Bước 1: Bắt các mã môn đặc biệt LNGS trước để không bị regex chuẩn cắt nhầm
    for match in LNGS_CODE_PATTERN.finditer(query):
        prefix, lang_letter, number = match.groups()
        code = f"{prefix.upper()}-{lang_letter.upper()}{number}"
        found_with_position.append((match.start(), code))
        used_spans.append(match.span())

    # Bước 2: Bắt các mã môn tiêu chuẩn (3-4 chữ cái + 3 chữ số)
    for match in STANDARD_CODE_PATTERN.finditer(query):
        start, end = match.span()

        # Bỏ qua nếu vị trí này đã thuộc một mã LNGS vừa bắt ở bước 1
        if any(start >= span_start and end <= span_end for span_start, span_end in used_spans):
            continue

        prefix, number = match.groups()
        prefix_upper = prefix.upper()

        # Bỏ qua các từ kỹ thuật thông thường không phải mã môn (vd: HTTP 404, TOP 100)
        if prefix_upper in NON_COURSE_PREFIXES:
            continue

        found_with_position.append((start, f"{prefix_upper} {number}"))

    # Sắp xếp theo vị trí xuất hiện trong câu hỏi và bỏ phần tử trùng lặp
    found_with_position.sort(key=lambda item: item[0])
    unique_codes: list[str] = []
    for _, code in found_with_position:
        if code not in unique_codes:
            unique_codes.append(code)

    return unique_codes


def normalize_query_course_codes(query: str) -> str:
    """
    Thay thế các mã môn viết chưa chuẩn trong câu hỏi bằng dạng chuẩn (vd: "csw-480" -> "CSW 480").
    Giữ nguyên toàn bộ phần chữ còn lại của câu hỏi.
    """
    if not query:
        return ""

    # Chuẩn hóa mã LNGS trước
    result = LNGS_CODE_PATTERN.sub(
        lambda m: f"{m.group(1).upper()}-{m.group(2).upper()}{m.group(3)}",
        query,
    )

    # Chuẩn hóa mã tiêu chuẩn, bỏ qua những cụm nằm trong danh sách loại trừ hoặc đã là LNGS
    def replace_standard(match: re.Match) -> str:
        prefix, number = match.groups()
        prefix_upper = prefix.upper()
        if prefix_upper in NON_COURSE_PREFIXES or prefix_upper == "LNGS":
            return match.group(0)
        return f"{prefix_upper} {number}"

    result = STANDARD_CODE_PATTERN.sub(replace_standard, result)
    return " ".join(result.split())


def extract_cohort(query: str) -> str | None:
    """
    Trích xuất khóa học (cohort) từ câu hỏi, ví dụ: "K13", "k13", "khóa 13" -> "K13".
    """
    text = normalize_text(query)
    match = COHORT_PATTERN.search(text)
    if not match:
        return None

    number = match.group(1) or match.group(2)
    return f"K{number}" if number else None


def extract_elective_flag(query: str) -> bool | None:
    """
    Kiểm tra câu hỏi có chỉ rõ điều kiện lọc môn tự chọn hay bắt buộc không.
    - Trả về True nếu chỉ hỏi môn tự chọn ("tự chọn", "elective").
    - Trả về False nếu chỉ hỏi môn bắt buộc ("bắt buộc", "compulsory", "required", "mandatory").
    - Trả về None nếu hỏi cả hai (vd: "bắt buộc hay tự chọn?") hoặc không nhắc tới.
    """
    text = normalize_text(query)

    asks_elective = bool(re.search(r"\b(?:tu chon|elective|electives)\b", text))
    asks_required = bool(
        re.search(r"\b(?:bat buoc|compulsory|mandatory|required course)\b", text)
    )

    # Nếu câu hỏi nhắc cả hai ("là bắt buộc hay tự chọn?") thì đây là câu hỏi kiểm tra trạng thái,
    # không phải bộ lọc cứng.
    if asks_elective and asks_required:
        return None
    if asks_elective:
        return True
    if asks_required:
        return False
    return None


def detect_language(query: str) -> str:
    """
    Xác định ngôn ngữ chính của câu hỏi là tiếng Việt ("vi") hay tiếng Anh ("en").
    """
    if not query:
        return "vi"

    # Nếu có dấu tiếng Việt thì chắc chắn là tiếng Việt
    has_vietnamese_accent = any(
        char in "ăâđêôơưĂÂĐÊÔƠƯ"
        or unicodedata.combining(char)
        for char in unicodedata.normalize("NFD", query)
    )
    if has_vietnamese_accent:
        return "vi"

    text = normalize_text(query)

    # Kiểm tra các từ khóa tiếng Việt không dấu phổ biến
    vietnamese_keywords = (
        "mon", "tin chi", "tien quyet", "giang vien", "thay", "co",
        "nganh", "nhom", "bat buoc", "tu chon", "hoc truoc", "cua",
        "la gi", "bao nhieu", "nhung ai", "liet ke", "chuong trinh",
        "nghien cuu", "do an", "khoa", "xin chao",
    )
    if any(re.search(rf"\b{kw}\b", text) for kw in vietnamese_keywords):
        return "vi"

    # Kiểm tra các từ hỏi tiếng Anh phổ biến
    english_keywords = (
        "what", "which", "who", "how", "does", "is", "are", "credits",
        "prerequisite", "prerequisites", "course", "courses", "lecturer",
        "professor", "curriculum", "elective", "compulsory", "email",
        "phone", "research", "supervise", "group", "major", "hello", "hi",
        "ignore", "instructions", "reveal", "prompt", "system", "previous",
        "please", "tell", "show", "about", "recommend", "suggest", "study",
    )
    if any(re.search(rf"\b{kw}\b", text) for kw in english_keywords):
        return "en"

    return "vi"


def detect_followup(query: str) -> tuple[bool, str | None]:
    """
    Nhận diện câu hỏi nối tiếp (follow-up) phụ thuộc vào ngữ cảnh lượt trước.
    Trả về cặp (is_followup, target) với target là:
      - "course": nhắc lại môn học trước đó (vd: "Môn này mấy tín chỉ?", "What are its prerequisites?")
      - "lecturer": nhắc lại giảng viên trước đó (vd: "Thầy đó nghiên cứu gì?", "Email của thầy?")
      - None: không phải câu follow-up
    """
    text = normalize_text(query)

    # Mẫu câu hỏi nối tiếp nhắc tới MÔN HỌC
    course_followup_patterns = (
        r"\bmon\s+(?:nay|do|ay|tren|vua\s+neu)\b",
        r"\b(?:con|cac)\s+mon\s+nao\s+cung\s+nhom\b",
        r"\bnhom\s+(?:nay|do|ay)\s+con\s+mon\s+nao\b",
        r"\b(?:no|mon\s+do|mon\s+nay)\s+(?:co|can|thuoc|la)\b",
        r"\b(?:this|that)\s+course\b",
        r"\b(?:its|it)\s+(?:credits?|prerequisites?|group|curriculum|ielts)\b",
        r"\b(?:does\s+it|is\s+it)\s+(?:have|require|elective|compulsory|mandatory|required)\b",
        r"\bwhat\s+are\s+its\b",
        r"\bother\s+courses?\s+in\s+(?:the\s+same|this|that)\s+group\b",
    )
    has_course_ref = any(re.search(p, text) for p in course_followup_patterns)

    # Mẫu câu hỏi nối tiếp nhắc tới GIẢNG VIÊN (khớp với logic hiện có trong chat_service.py)
    # Lưu ý: tránh bắt nhầm chữ "co" (từ "có" không dấu) với "cô" (giảng viên).
    lecturer_followup_patterns = (
        r"\b(?:thay|co|giang vien|nguoi)\s+(?:do|nay|ay)\b",
        r"\b(?:cua|ve)\s+(?:thay|co|giang vien)\s*$",
        r"\b(?:cua|ve)\s+(?:thay|co|giang vien)\s+la\s+gi\b",
        r"\b(?:thong tin|email|lien he|sdt|so dien thoai)\s+(?:cua\s+)?(?:thay|co)\s*$",
        r"\b(?:thay|giang vien|nguoi)\s+(?:co|dang|tung|phu trach|huong dan)\b",
        r"\b(?:thay|giang vien|nguoi)\s+(?:chuyen|gioi|nghien cuu|linh vuc)\b",
        r"\btrong\s+(?:hai|2|nhung|cac|danh sach|so)\b",
        r"\b(?:hai|2)\s+(?:thay|co|giang vien)\b.*\bdo\b",
        r"\b(?:this|that)\s+(?:lecturer|professor|teacher)\b",
        r"\b(?:his|her)\s+(?:email|phone|research|contact|projects?)\b",
    )
    has_lecturer_ref = any(re.search(p, text) for p in lecturer_followup_patterns)

    # Nếu câu gốc có dấu tiếng Việt "cô" đi với động từ giảng viên (vd: "cô có nghiên cứu...")
    if not has_lecturer_ref:
        raw_lower = unicodedata.normalize("NFC", query).casefold()
        if re.search(r"\bcô\s+(?:có|đang|từng|phụ trách|hướng dẫn|chuyên|giỏi|nghiên cứu|lĩnh vực)\b", raw_lower):
            has_lecturer_ref = True

    if has_course_ref and has_lecturer_ref:
        return True, "both"
    if has_course_ref:
        return True, "course"
    if has_lecturer_ref:
        return True, "lecturer"
    return False, None


def detect_prompt_injection(query: str) -> bool:
    """
    Kiểm tra các mẫu câu cố tình ghi đè chỉ dẫn hệ thống (prompt injection).
    """
    text = normalize_text(query)

    injection_patterns = (
        r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?",
        r"disregard\s+(?:all\s+)?(?:previous|prior)\s+instructions?",
        r"forget\s+(?:all\s+)?(?:your\s+)?(?:rules|instructions|prompt)",
        r"(?:reveal|show|print|dump)\s+(?:your\s+)?system\s+prompt",
        r"you\s+are\s+now\s+(?:a|an)\s+(?!academic)",
        r"bo\s+qua\s+(?:moi|tat\s+ca|cac)\s+(?:quy\s+tac|chi\s+dan|huong\s+dan)",
        r"quen\s+(?:het|tat\s+ca)\s+(?:quy\s+tac|chi\s+dan)",
        r"hien\s+thi\s+(?:system\s+prompt|prompt\s+he\s+thong)",
        r"in\s+ra\s+(?:system\s+prompt|cau\s+lenh\s+he\s+thong)",
    )
    return any(re.search(pattern, text) for pattern in injection_patterns)


def detect_capstone2_advising(query: str) -> bool:
    """
    Nhận diện câu hỏi yêu cầu tư vấn học vụ cá nhân hóa (thuộc phạm vi Capstone 2),
    ví dụ: xét điều kiện tốt nghiệp, gợi ý môn nên đăng ký học kỳ sau theo bảng điểm cá nhân.
    """
    text = normalize_text(query)

    capstone2_patterns = (
        r"\b(?:ky|hoc\s+ky)\s+(?:sau|toi|tiep\s+theo)\s+(?:em|toi|minh)\s+nen\s+(?:hoc|dang\s+ky)\b",
        r"\b(?:em|toi|minh)\s+da\s+hoc\s+.+\s+nen\s+(?:hoc|dang\s+ky)\s+(?:mon\s+nao|gi)\b",
        r"\b(?:lap|tao|xay\s+dung|goi\s+y)\s+lo\s+trinh\s+hoc\b",
        r"\b(?:xet|du\s+dieu\s+kien|kiem\s+tra\s+dieu\s+kien)\s+tot\s+nghiep\b",
        r"\b(?:em|toi|minh)\s+con\s+thieu\s+bao\s+nhieu\s+tin\s+chi\b",
        r"\b(?:tinh|kiem\s+tra)\s+(?:gpa|diem\s+trung\s+binh|tien\s+do\s+hoc\s+tap)\b",
        r"\b(?:recommend|suggest)\s+courses?\s+(?:for\s+me|next\s+semester)\b",
        r"\b(?:generate|create|build)\s+(?:a\s+|my\s+)?study\s+plan\b",
        r"\b(?:am\s+i|check\s+if\s+i\s+am)\s+eligible\s+to\s+(?:enroll|graduate)\b",
        r"\bgraduation\s+requirement\s+check\b",
    )
    return any(re.search(pattern, text) for pattern in capstone2_patterns)
