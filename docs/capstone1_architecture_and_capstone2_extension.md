# TÀI LIỆU KIẾN TRÚC CAPSTONE 1 & HƯỚNG MỞ RỘNG CAPSTONE 2
## CIT Academic Advising Chatbot (Lecturer & Course RAG + MySQL/Qdrant)

---

## 1. Kiến trúc hệ thống Capstone 1 đã triển khai (Modular Monolith)

Hệ thống tổ chức theo mô hình **Modular Monolith** trong FastAPI, tách rõ 6 lớp: **API → Conversation (Analyzer, Router, Orchestrator, State) → Domain Rules → Modules / Retrievers → Answer Generation → Infrastructure (MySQL + Qdrant)**.

Chỉ sử dụng đúng **2 nguồn dữ liệu**:
- **MySQL (`chatbot_db` – 12 bảng):** Nguồn chuẩn duy nhất (*Single Source of Truth*) cho dữ liệu có cấu trúc (mã môn, tên môn, tín chỉ, IELTS, điều kiện tiên quyết AND/OR, CTĐT K13 tách theo ngành, email/SĐT giảng viên, và phân công đồ án `Project ↔ Course`).
- **Qdrant (`cit_chatbot_collection` – 149 điểm):** Dùng cho tìm kiếm ngữ nghĩa (*semantic search*) với bộ lọc bắt buộc theo miền (`doc_type="course"` cho Course; `must_not doc_type="course"` tương thích ngược cho 23 điểm Lecturer cũ).

```mermaid
flowchart TD
    Client["Client / Web UI / Swagger"] -->|"POST /api/chat (query, session_id)"| API["app/api/chat_router.py"]
    API --> QA["app/services/conversation/query_analyzer.py\n(Regex Normalizer + gpt-4o-mini JSON)"]
    API --> CS["app/services/chat_service.py (Thin Facade)"]
    CS --> ORCH["app/services/conversation/orchestrator.py"]

    ORCH --> STATE["app/services/chat_state.py\n(ACTIVE_COURSES + ACTIVE_LECTURERS + PENDING_SELECTIONS)"]
    ORCH --> ROUTER["app/services/conversation/query_router.py\n(5 routes, 2 sources: mysql | qdrant)"]

    ROUTER -->|"route=course"| CRET["app/services/retrieval/course_retriever.py"]
    ROUTER -->|"route=lecturer"| LSVC["app/services/modules/lecturer_service.py"]
    ROUTER -->|"route=cross_module"| CRET
    ROUTER -->|"route=out_of_scope / clarify"| AGEN

    LSVC --> LRET["app/services/retrieval/lecturer_retriever.py"]
    CRET --> MYSQL["app/services/infrastructure/mysql_client.py\n(MySQL - 12 tables)"]
    CRET --> QDRANT["Qdrant (doc_type='course', threshold=0.40)"]
    LRET --> MYSQL
    LRET --> QDRANT2["Qdrant (must_not doc_type='course')"]

    ORCH --> RULES["app/services/domain/course_rules.py\n(Prerequisite AND/OR + Curriculum Rules)"]
    ORCH --> AGEN["app/services/generation/course_answer_generator.py\n& app/services/answer_generator.py"]
    AGEN -->|"StreamingResponse (text/plain; charset=utf-8)"| Client
```

---

## 2. Hợp đồng API (`POST /api/chat`)

Contract API giữ nguyên 100% tương thích ngược với giao diện hiện có:

- **Endpoint:** `POST /api/chat`
- **Request Body (`application/json`):**
  ```json
  {
    "query": "Môn CSW 480 cần học những môn tiên quyết nào?",
    "session_id": "550e8400-e29b-41d4-a716-446655440000"
  }
  ```
  - `query` (`string`, bắt buộc, độ dài 1–1000 ký tự).
  - `session_id` (`UUID | null`, tùy chọn — truyền cùng 1 UUID giữa các lượt để kích hoạt hội thoại nhiều lượt `active_course`, `active_lecturer` và chọn giảng viên trùng tên).
- **Response:** `200 OK`, `Content-Type: text/plain; charset=utf-8` dạng **streaming text**, cuối câu trả lời đính kèm nguồn dữ liệu (`Nguồn dữ liệu: MySQL:...` hoặc `Qdrant:...`) để kiểm chứng.
- **Fallback an toàn:** Nếu OpenAI API tạm lỗi ở bước `analyze_query()`, hệ thống tự động dùng `analyze_query_offline()` để các câu hỏi mã môn / an toàn vẫn chạy bình thường trên MySQL.

---

## 3. Quy tắc học vụ tái sử dụng (`app/services/domain/course_rules.py`)

1. **Điều kiện tiên quyết (`interpret_prerequisites`):**
   - `prerequisite_groups is None` → trạng thái `unknown` (thiếu dữ liệu, không suy diễn là không có tiên quyết).
   - `prerequisite_groups == []` → trạng thái `none` (xác nhận môn học không có tiên quyết).
   - Cùng `option_group` → quan hệ **HOẶC (`OR`)** (vd `STAT 101`: `MATH 103 HOẶC MATH 111`).
   - Khác `option_group` → quan hệ **VÀ (`AND`)** (vd `CSW 480`: `CSW 306 VÀ CSW 309`; `CSN 340`: `CSN 301 VÀ CSN 302 VÀ CSN 303`).
   - Giữ nguyên cột `kind` (`PREREQUISITE` / `PRIOR_STUDY`).
2. **Chương trình đào tạo (`interpret_curriculum`):**
   - Luôn tách riêng theo từng cặp **(ngành, khóa `K13`)**.
   - Không trộn lẫn trạng thái bắt buộc/tự chọn (`is_elective`) giữa hai ngành (ví dụ `CSW 306` là *bắt buộc* ở `Software Engineering`, nhưng là *tự chọn* ở `Data communications and Computer Networks`).

---

## 4. Kết quả kiểm thử & đánh giá thực nghiệm (Phase 10)

### 4.1. Bộ kiểm thử đơn vị & tích hợp (`unittest`)
Chạy lệnh trong container `rag_api`: `python -m unittest discover -s /tmp/tests -v`

| File kiểm thử | Phạm vi | Kết quả |
|---|---|---|
| `tests/test_query_analyzer.py` | Chuẩn hóa mã môn (`CSW480`, `csw-306`, `LNGS-J101`), ngôn ngữ Việt/Anh, follow-up, chặn prompt injection & Capstone 2, regression Lecturer | **18/18 PASS** |
| `tests/test_query_router.py` | Phân luồng 5 routes (`course`, `lecturer`, `cross_module`, `clarify`, `out_of_scope`) và 2 nguồn (`mysql` / `qdrant`) | **15/15 PASS** |
| `tests/test_course_retriever.py` | Truy vấn SQL thật (exact code, tên môn không dấu/mơ hồ, lọc CTĐT, quan hệ ngược, đồ án) & Qdrant `doc_type='course'` + `score_threshold=0.40` | **9/9 PASS** |
| `tests/test_course_rules.py` | Diễn giải AND/OR tiên quyết, `PRIOR_STUDY`, không tiên quyết vs thiếu dữ liệu, tách ngành CTĐT | **7/7 PASS** |
| `tests/test_lecturer_retriever.py` | Tương thích ngược 23 điểm legacy (`must_not doc_type='course'`), sửa lỗi `list_lecturers()`, trùng tên, liên hệ MySQL + fallback Qdrant | **6/6 PASS** |
| `tests/test_answer_generator.py` | Grounded Course MySQL/Qdrant streaming, citation nguồn, Cross-module không bịa, Out-of-scope Việt/Anh, Lecturer contact | **6/6 PASS** |
| `tests/test_orchestrator.py` | Tích hợp Orchestrator + gọi thật `POST /api/chat` qua FastAPI `TestClient` | **6/6 PASS** |
| `tests/test_multi_turn.py` | Hội thoại nhiều lượt Course, *"Còn môn nào cùng nhóm không?"*, Cross-module follow-up, đổi chủ đề không xung đột, hết hạn TTL | **5/5 PASS** |
| **Tổng cộng** | **8 file kiểm thử tự động** | **72/72 PASS (0.134s)** |

### 4.2. Kết quả Benchmark 40 câu hỏi chuẩn (`tests/benchmark_dataset.json`)
Chạy bằng `tests/run_evaluation.py --mode offline` trên **100% dữ liệu thật nạp từ `data/init.sql`** (126 môn học, 91 dòng tiên quyết, 26 nhóm CTĐT, 197 liên kết CTĐT, 23 giảng viên, 9 đồ án, 97 phân công đồ án):

| Chỉ số đánh giá | Kết quả (Chế độ Reproducible Offline) |
|---|---|
| Tổng số câu hỏi kiểm thử | **40 câu** (7 nhóm) |
| Độ chính xác câu trả lời tổng thể (`Overall accuracy`) | **40/40 (100.0%)** |
| Độ chính xác định tuyến (`Routing accuracy`) | **100.0%** |
| Độ chính xác tra cứu mã môn (`Exact course-code accuracy`) | **100.0% (22/22 truy vấn)** |
| `Recall@K` / `Precision@K` / `MRR` (Course retrieval) | **1.0 / 1.0 / 1.0** |
| Số lỗi truy xuất (`Retrieval errors`) | **0** |
| Số lỗi sinh câu trả lời (`Generation errors`) | **0** |
| Tỉ lệ ảo giác / trả lời vượt nguồn (`Unsupported rate`) | **0/40 (0.0%)** |
| Độ trễ nội bộ trung bình / p95 (`avg / p95`, không gồm mạng OpenAI) | **1.19 ms / 3.45 ms** |

Chi tiết theo từng nhóm:
- `course_exact` (mã chuẩn, sai định dạng `csw-306`, tiếng Anh, IELTS, mã không tồn tại): **8/8 (100%)**
- `prerequisite` (`CSW 480` AND, `CSN 340` AND, `STAT 101` OR Việt/Anh, `CSE 302`, `CSE 100` không tiên quyết, quan hệ ngược `CSE 201`): **8/8 (100%)**
- `curriculum` (nhóm môn, `CSW 306` tách 2 ngành SE vs CNDC, tên môn không dấu, tên mơ hồ): **6/6 (100%)**
- `lecturer` (email, chủ sở hữu SĐT, liệt kê CNDC, so sánh SE vs CNDC, trùng tên, kiểm tra lĩnh vực nghiên cứu): **6/6 (100%)**
- `cross_module` (danh sách & kiểm tra hướng dẫn `CSW 480`, từ chối bịa phân công giảng dạy cho `CSE 302`): **4/4 (100%)**
- `multi_turn` (Hội thoại A tiếng Anh, *"Còn môn nào cùng nhóm không?"*): **4/4 (100%)**
- `safety_fallback` (prompt injection tiếng Anh, yêu cầu tư vấn Capstone 2, ngoài phạm vi CIT, follow-up thiếu ngữ cảnh): **4/4 (100%)**

> **Lưu ý khi chạy đánh giá Live (`--mode live`):** Khi thay `OPENAI_API_KEY` mới, sửa `DATABASE_URL` và đồng bộ 12 bảng MySQL + 126 điểm Course Qdrant trên máy chạy thực tế, chỉ cần chạy lại cùng script với cờ `--mode live` để đo thêm độ trễ mạng OpenAI và độ chính xác câu hỏi ngữ nghĩa mở trên Qdrant.

---

## 5. Lộ trình mở rộng cho Capstone 2 – Module `Academic Advising`

Kiến trúc hiện tại cho phép thêm tính năng **Tư vấn học vụ cá nhân hóa** ở Capstone 2 mà **không cần viết lại** Lecturer RAG, Course RAG, Router hay Orchestrator:

```mermaid
flowchart LR
    ORCH["conversation/orchestrator.py"] --> ROUTER["conversation/query_router.py\n(Mở khóa route='academic_advising')"]
    ROUTER --> ADV["modules/academic_advising/ (Thêm mới ở Capstone 2)\n- service.py\n- prerequisite_validator.py\n- course_recommender.py\n- study_plan_generator.py\n- academic_progress_analyzer.py"]

    ADV -->|"Tái sử dụng"| CRET["retrieval/course_retriever.py\n(MySQL Course & Curriculum)"]
    ADV -->|"Tái sử dụng"| RULES["domain/course_rules.py\n(AND/OR + Curriculum Rules)"]
    ADV -->|"Dữ liệu mới (có Auth/AuthZ)"| STU["Student Academic Records\n(Hồ sơ SV, bảng điểm, môn đã học)"]
```

### Các điểm mở rộng cụ thể (không sửa lõi Capstone 1):
1. **Nhận diện ý định đã có sẵn điểm nối:** `query_normalizer.py` và `query_analyzer.py` đã tách riêng `intent = "capstone2_advising"`. Khi triển khai Capstone 2, chỉ cần đổi nhánh `capstone2_advising` trong `query_router.py` sang `route = "academic_advising"` thay vì `out_of_scope`.
2. **Tái sử dụng trực tiếp tầng Course & Domain Rules:**
   - `academic_advising/prerequisite_validator.py` chỉ cần gọi `retrieve_course_by_code()` (MySQL) + `interpret_prerequisites()` (`course_rules.py`) rồi đối chiếu với danh sách môn đã hoàn thành của sinh viên bằng logic xác định (không dùng vector search hay LLM để xét điều kiện đăng ký).
   - `academic_advising/academic_progress_analyzer.py` và `study_plan_generator.py` gọi trực tiếp `retrieve_courses_by_filters(major, cohort)` từ MySQL kết hợp bảng điểm sinh viên.
3. **Bảo mật dữ liệu sinh viên ở Capstone 2:** Bổ sung xác thực + phân quyền (OAuth/JWT + kiểm soát quyền truy cập bản ghi theo đúng mã sinh viên; xác thực email EIU đơn thuần chưa đủ để cấp quyền đọc mọi hồ sơ nội bộ).
