"""
Định nghĩa các hằng số chuẩn dùng trong bước phân tích câu hỏi (Phase 2).
Tách riêng file này để Query Analyzer, Query Router và các bài test dùng chung một chuẩn.
"""

# 1. CÁC MIỀN CÂU HỎI (DOMAINS)
DOMAIN_LECTURER = "lecturer"          # Câu hỏi về giảng viên
DOMAIN_COURSE = "course"              # Câu hỏi về môn học / chương trình đào tạo
DOMAIN_CROSS_MODULE = "cross_module"  # Câu hỏi liên quan cả giảng viên và môn học (vd: đồ án)
DOMAIN_OUT_OF_SCOPE = "out_of_scope"  # Ngoài phạm vi CIT, tư vấn Capstone 2, hoặc prompt injection
DOMAIN_AMBIGUOUS = "ambiguous"        # Câu hỏi mơ hồ, thiếu thông tin cần hỏi lại

VALID_DOMAINS = {
    DOMAIN_LECTURER,
    DOMAIN_COURSE,
    DOMAIN_CROSS_MODULE,
    DOMAIN_OUT_OF_SCOPE,
    DOMAIN_AMBIGUOUS,
}

# 2. CÁC Ý ĐỊNH CÂU HỎI (INTENTS)

# Ý định thuộc miền Giảng viên (Lecturer)
LECTURER_INTENTS = {
    "lecturer_info",      # Hỏi thông tin chung của 1 giảng viên
    "lecturer_contact",   # Hỏi email, SĐT hoặc chủ sở hữu email/SĐT
    "lecturer_research",  # Hỏi lĩnh vực nghiên cứu của giảng viên
    "lecturer_project",   # Hỏi đồ án / dự án giảng viên hướng dẫn
    "lecturer_list",      # Liệt kê hoặc đếm danh sách giảng viên
    "lecturer_compare",   # So sánh / thống kê số lượng giảng viên giữa các ngành
}

# Ý định thuộc miền Môn học (Course)
COURSE_INTENTS = {
    "course_info",              # Hỏi thông tin tổng quan về môn học
    "course_credits",           # Hỏi số tín chỉ của môn học
    "course_prerequisites",     # Hỏi môn tiên quyết / học trước
    "course_curriculum_group",  # Hỏi môn thuộc nhóm môn học nào / danh sách môn cùng nhóm
    "course_curriculum",        # Hỏi chương trình đào tạo theo ngành / khóa
    "course_elective_status",   # Hỏi môn là bắt buộc hay tự chọn
    "course_ielts",             # Hỏi yêu cầu IELTS của môn học
    "course_relationship",      # Hỏi quan hệ giữa các môn (môn nào cần môn X, mở khóa môn nào...)
    "course_search",            # Tìm môn học theo chủ đề/mô tả chung (vd: môn về AI, database)
}

# Ý định kết hợp cả Giảng viên và Môn học (Cross-module)
CROSS_MODULE_INTENTS = {
    "cross_lecturer_course",    # Hỏi giảng viên nào hướng dẫn/phụ trách môn học hoặc đồ án cụ thể
}

# Ý định khác / kiểm soát an toàn / mơ hồ
OTHER_INTENTS = {
    "out_of_scope",        # Câu hỏi ngoài khoa CIT hoặc ngoài dữ liệu hỗ trợ
    "capstone2_advising",  # Hỏi tư vấn cá nhân, lập lộ trình học kỳ sau, xét tốt nghiệp (Capstone 2)
    "prompt_injection",    # Cố tình thay đổi vai trò/chỉ dẫn hệ thống
    "ambiguous",           # Câu hỏi thiếu chủ thể cần làm rõ
    "greeting",            # Chào hỏi xã giao (vd: "Xin chào", "Hello")
    "other",               # Các câu hỏi chung khác
}

VALID_INTENTS = (
    LECTURER_INTENTS
    | COURSE_INTENTS
    | CROSS_MODULE_INTENTS
    | OTHER_INTENTS
)

# 3. DANH SÁCH GIÁ TRỊ CHUẨN TRONG CƠ SỞ DỮ LIỆU CIT

# Danh sách chuyên ngành chuẩn (khớp bảng Major trong data/init.sql)
MAJORS = [
    "Software Engineering",
    "Data communications and Computer Networks",
]

# Danh sách lĩnh vực nghiên cứu chuẩn (khớp bảng ResearchArea trong data/init.sql)
RESEARCH_AREAS = [
    "Application Development",
    "Artificial Intelligence",
    "Computer Networks",
    "Computer Vision",
    "Control Systems",
    "Cyber Security",
    "Data Analytics",
    "Data Management",
    "Data Science",
    "Data Visualisation",
    "Deep Learning",
    "Game Development",
    "Human Behavior Analysis",
    "Image Processing",
    "Internet of Things (IoT)",
    "Java Desktop Applications",
    "Java Software Development",
    "Knowledge Graph",
    "Knowledge Management",
    "Machine Learning",
    "Mobile Application Development",
    "Natural Language Processing",
    "Network Security",
    "Pattern Recognition",
    "Power Electronics",
    "Robotics",
    "Social Network Analysis",
    "Software Development",
    "Software Engineering",
    "Software Testing",
    "Speech-to-Text (STT)",
    "System Administration",
    "Text-to-Speech (TTS)",
    "Web Back-end",
    "Web Development",
    "Web Front-end",
    "Wireless Sensor Networks",
]

# Các tiền tố mã môn hợp lệ trong bảng Course (data/init.sql)
# Giúp nhận diện chính xác mã môn và tránh bắt nhầm các cụm như "TOP 100", "HTTP 404".
KNOWN_COURSE_PREFIXES = {
    "ANT", "ART", "BIO", "BUS", "CHEM", "CIVI", "COMS",
    "CSE", "CSN", "CSW", "DSCI", "EBS", "ECE", "ECO",
    "FIN", "HLTH", "ICPC", "IEPS", "INFO", "IREL", "LAWS",
    "LNGS", "MATH", "MGMT", "MTH", "MUSI", "PHL", "PHYS",
    "POLS", "PSYC", "SOC", "STAT", "UNIV", "WRT",
}

# Các mã môn đồ án / thực tập có liên kết với bảng Project & LecturerProject
PROJECT_COURSE_CODES = {
    "CSN 340", "CSN 341", "CSN 494", "CSN 495", "CSN 496",
    "CSW 400", "CSW 480", "CSW 481", "CSW 482",
}

# Các từ tiếng Anh/kỹ thuật 3-4 chữ dễ bị nhầm với mã môn khi đi kèm 3 chữ số
NON_COURSE_PREFIXES = {
    "TOP", "HTTP", "ERR", "PORT", "CODE", "YEAR", "ROOM",
    "TEST", "STEP", "PART", "PAGE", "LINE", "ITEM", "NUM",
}
