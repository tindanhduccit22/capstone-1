"""
Script đánh giá thực nghiệm tự động trên bộ 40 câu hỏi chuẩn (Phase 10).

Chức năng:
- Chế độ mặc định (`--mode offline`): nạp toàn bộ dữ liệu thật từ `data/init.sql`
  (126 môn học, 91 tiên quyết, 26 nhóm CTĐT, 197 liên kết CTĐT, 23 giảng viên,
  9 đồ án, 97 phân công đồ án) vào SQLite in-memory để chạy đo đạc 100% tái lập
  (reproducible) mà không làm thay đổi MySQL/Qdrant thật và không tốn phí OpenAI.
- Chế độ `--mode live`: chạy trực tiếp với OpenAI, MySQL và Qdrant đang bật.
- Xuất đầy đủ các chỉ số:
  + Routing accuracy, Exact course-code accuracy, Recall@K, Precision@K, MRR
  + Answer correctness theo từng nhóm (Course, Prerequisite, Curriculum, Lecturer,
    Cross-module, Multi-turn, Safety/Fallback)
  + Tách riêng Retrieval Errors vs Generation Errors & Hallucination rate
  + Thời gian phản hồi trung bình (avg) và p95 (ms)

Cách chạy:
    python tests/run_evaluation.py --mode offline --dataset tests/benchmark_dataset.json
"""

import argparse
import json
import math
import os
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine, text

from app.services import chat_service, chat_state
from app.services.conversation.query_analyzer import analyze_query, analyze_query_offline
from app.services.conversation.query_router import route_query
from app.services.domain import course_source_manifest
from app.services.infrastructure import mysql_client
from app.services.retrieval import course_retriever, lecturer_retriever


# 1. NẠP DỮ LIỆU THẬT TỪ data/init.sql VÀO SQLITE IN-MEMORY (CHẾ ĐỘ OFFLINE)

def load_real_data_into_sqlite(init_sql_path: Path):
    """
    Tạo bản sao schema 12 bảng trong bộ nhớ (SQLite in-memory) và nạp toàn bộ
    các dòng `INSERT INTO ... VALUES ...` từ `data/init.sql` (chỉ đọc file SQL).
    """
    sql_content = init_sql_path.read_text(encoding="utf-8")
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE Department (department_id INT PRIMARY KEY, department_code VARCHAR(10), department_name VARCHAR(100))"))
        conn.execute(text("CREATE TABLE Major (major_id INT PRIMARY KEY, major_name VARCHAR(100), department_id INT)"))
        conn.execute(text("CREATE TABLE Course (course_code VARCHAR(10) PRIMARY KEY, course_name VARCHAR(255), credits INT, ielts_requirement VARCHAR(20))"))
        conn.execute(text("CREATE TABLE Curriculum (curriculum_id INT PRIMARY KEY, major_id INT, cohort VARCHAR(10), total_credits INT)"))
        conn.execute(text("CREATE TABLE CurriculumGroup (group_id INT PRIMARY KEY, curriculum_id INT, block VARCHAR(100), group_name VARCHAR(100), is_elective INT, min_credits INT, display_order INT, rule_note VARCHAR(255))"))
        conn.execute(text("CREATE TABLE CurriculumCourse (group_id INT, course_code VARCHAR(10), display_order INT)"))
        conn.execute(text("CREATE TABLE CoursePrerequisite (course_code VARCHAR(10), required_code VARCHAR(10), option_group INT, kind VARCHAR(20))"))
        conn.execute(text("CREATE TABLE Lecturer (lecturer_id INT PRIMARY KEY, major_id INT, lecturer_name VARCHAR(255), email VARCHAR(255), phone_number VARCHAR(15))"))
        conn.execute(text("CREATE TABLE Project (project_id INT PRIMARY KEY, project_code VARCHAR(10), project_name VARCHAR(100), major_id INT)"))
        conn.execute(text("CREATE TABLE LecturerProject (lecturer_id INT, project_id INT, major_id INT)"))
        conn.execute(text("CREATE TABLE ResearchArea (research_id INT PRIMARY KEY, research_name VARCHAR(100))"))
        conn.execute(text("CREATE TABLE LecturerResearch (lecturer_id INT, research_id INT)"))

        # Chạy lại đúng các câu lệnh INSERT INTO từ data/init.sql
        for line in sql_content.splitlines():
            stripped = line.strip()
            if stripped.startswith("INSERT INTO `"):
                # Đổi dấu nháy thoát kiểu MySQL (\') sang kiểu SQL chuẩn ('') cho SQLite
                sqlite_stmt = stripped.replace("\\'", "''")
                conn.execute(text(sqlite_stmt))

    return engine


def build_offline_lecturer_points(engine) -> list[SimpleNamespace]:
    """Dựng 23 điểm Lecturer mẫu từ SQLite in-memory để giả lập Qdrant scroll offline."""
    with engine.connect() as conn:
        lecturers = conn.execute(text("""
            SELECT l.lecturer_id, l.lecturer_name, l.email, l.phone_number, l.major_id, m.major_name
            FROM Lecturer l
            JOIN Major m ON l.major_id = m.major_id
            ORDER BY l.lecturer_id ASC
        """)).mappings().all()

        research_rows = conn.execute(text("""
            SELECT lr.lecturer_id, r.research_name
            FROM LecturerResearch lr
            JOIN ResearchArea r ON lr.research_id = r.research_id
        """)).mappings().all()

    areas_by_lecturer: dict[int, list[str]] = {}
    for row in research_rows:
        areas_by_lecturer.setdefault(int(row["lecturer_id"]), []).append(row["research_name"])

    points = []
    for lec in lecturers:
        lid = int(lec["lecturer_id"])
        areas = areas_by_lecturer.get(lid, [])
        points.append(
            SimpleNamespace(
                id=f"legacy-lecturer-{lid}",
                payload={
                    # Giữ đúng đặc trưng 23 điểm legacy: KHÔNG có trường doc_type
                    "parent_doc_id": lid,
                    "lecturer_name": lec["lecturer_name"],
                    "email": lec["email"],
                    "phone": lec["phone_number"],
                    "major_id": int(lec["major_id"]),
                    "major": lec["major_name"],
                    "research_areas": areas,
                    "content": (
                        f"Giảng viên {lec['lecturer_name']} thuộc ngành {lec['major_name']}. "
                        f"Lĩnh vực nghiên cứu: {', '.join(areas)}."
                    ),
                },
            )
        )
    return points


def make_offline_qdrant_scroll(all_lecturer_points: list[SimpleNamespace]):
    """Hàm giả lập qdrant.scroll lọc đúng theo FieldCondition (major, lecturer_name, research_areas)."""

    def _fake_scroll(collection_name, scroll_filter=None, limit=100, offset=None, **kwargs):
        matched = []
        must_conds = getattr(scroll_filter, "must", None) or []
        for pt in all_lecturer_points:
            payload = pt.payload or {}
            ok = True
            for cond in must_conds:
                key = cond.key
                match_obj = cond.match
                if hasattr(match_obj, "value") and match_obj.value is not None:
                    if payload.get(key) != match_obj.value:
                        ok = False
                        break
                elif hasattr(match_obj, "any") and match_obj.any is not None:
                    vals = payload.get(key) or []
                    if not any(item in vals for item in match_obj.any):
                        ok = False
                        break
            if ok:
                matched.append(pt)
        return matched[:limit], None

    return _fake_scroll


# 2. TÍNH TOÁN CÁC CHỈ SỐ ĐÁNH GIÁ (RETRIEVAL, ANSWER, LATENCY)

def percentile(values: list[float], p: float) -> float:
    """Tính phân vị thứ p (ví dụ p=95 cho p95) của danh sách thời gian phản hồi."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(0, math.ceil((p / 100.0) * len(ordered)) - 1)
    return ordered[min(rank, len(ordered) - 1)]


def compute_retrieval_metrics(retrieved_codes: list[str], expected_codes: list[str]) -> dict:
    """Tính Recall@K, Precision@K và MRR cho một truy vấn Course có mã môn kỳ vọng."""
    if not expected_codes:
        # Trường hợp mã môn không tồn tại (vd CSW 999): đúng khi không trả về mã môn nào
        exact_ok = len(retrieved_codes) == 0
        return {
            "exact_ok": exact_ok,
            "recall": 1.0 if exact_ok else 0.0,
            "precision": 1.0 if exact_ok else 0.0,
            "mrr": 1.0 if exact_ok else 0.0,
        }

    expected_set = set(expected_codes)
    hits = [code for code in retrieved_codes if code in expected_set]
    recall = len(set(hits)) / len(expected_set)
    precision = len(hits) / len(retrieved_codes) if retrieved_codes else 0.0

    # Mean Reciprocal Rank: 1 / vị trí đầu tiên khớp (bắt đầu từ 1)
    mrr = 0.0
    for idx, code in enumerate(retrieved_codes, start=1):
        if code in expected_set:
            mrr = 1.0 / idx
            break

    exact_ok = expected_set.issubset(set(retrieved_codes))
    return {
        "exact_ok": exact_ok,
        "recall": recall,
        "precision": precision,
        "mrr": mrr,
    }


# 3. CHẠY BENCHMARK & TỔNG HỢP BÁO CÁO

def run_benchmark(
    dataset_path: Path,
    init_sql_path: Path,
    mode: str = "offline",
    course_manifest_path: Path | None = None,
) -> dict:
    """Chạy toàn bộ bộ câu hỏi chuẩn và tổng hợp số liệu đánh giá."""
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))

    # Xóa trạng thái phiên cũ của các session test để chạy sạch từ đầu
    for case in cases:
        sid = case.get("session_id")
        if sid:
            chat_state.clear_active_course(sid)
            chat_state.clear_active_lecturer(sid)
            chat_state.clear_pending_selection(sid)

    engine = None
    patches = []

    if mode == "offline":
        engine = load_real_data_into_sqlite(init_sql_path)
        lecturer_points = build_offline_lecturer_points(engine)
        patches = [
            patch.dict(os.environ, {"DATABASE_URL": "sqlite:///:memory:"}),
            patch.object(mysql_client, "get_engine", return_value=engine),
            patch.object(
                lecturer_retriever.qdrant,
                "scroll",
                side_effect=make_offline_qdrant_scroll(lecturer_points),
            ),
        ]
        if course_manifest_path is not None:
            patches.append(
                patch.object(
                    course_source_manifest,
                    "DEFAULT_COURSE_MANIFEST_PATH",
                    course_manifest_path,
                )
            )
        for p in patches:
            p.start()

    results = []
    latencies_ms = []
    retrieval_scores = []
    retrieval_errors = 0
    generation_errors = 0
    unsupported_count = 0
    route_correct_count = 0

    try:
        for case in cases:
            query = case["query"]
            session_id = case.get("session_id")
            start_t = perf_counter()

            # Bước 1: Phân tích câu hỏi (live dùng OpenAI; offline dùng rule + override nếu có)
            if mode == "live":
                analysis = analyze_query(query)
            else:
                analysis = analyze_query_offline(query)
                if case.get("analysis_override"):
                    analysis.update(case["analysis_override"])

            # Bước 2: Đo quyết định định tuyến từ Phase 3
            decision = route_query(
                analysis=analysis,
                active_course=chat_state.get_active_course(session_id),
                active_lecturer=chat_state.get_active_lecturer(session_id),
                has_pending_selection=chat_state.get_pending_selection(session_id) is not None,
            )

            # Kiểm tra routing có khớp kỳ vọng không
            route_ok = (
                decision["route"] == case["expected_route"]
                and decision["data_source"] == case["expected_source"]
            )
            if route_ok:
                route_correct_count += 1

            # Bước 3: Nếu câu hỏi có danh sách `expected_codes` -> đo riêng tầng Retrieval (Phase 4)
            retrieval_ok = True
            case_retrieval_metric = None
            if "expected_codes" in case and decision["route"] == "course":
                ret = course_retriever.retrieve_course_data(query, decision)
                retrieved_codes = [c.get("course_code") for c in (ret.get("courses") or []) if c.get("course_code")]
                case_retrieval_metric = compute_retrieval_metrics(retrieved_codes, case["expected_codes"])
                retrieval_scores.append(case_retrieval_metric)
                retrieval_ok = case_retrieval_metric["exact_ok"]
                if not retrieval_ok:
                    retrieval_errors += 1

            # Bước 4: Chạy toàn bộ pipeline trả lời qua Orchestrator
            answer = "".join(
                chat_service.generate_answer_stream(
                    query=query,
                    filters=analysis,
                    session_id=session_id,
                )
            )
            elapsed_ms = (perf_counter() - start_t) * 1000.0
            latencies_ms.append(elapsed_ms)

            # Bước 5: Đối chiếu đáp án chuẩn (must_contain & must_not_contain)
            answer_lower = answer.lower()
            missing_expected = [
                phrase for phrase in case.get("must_contain", [])
                if phrase.lower() not in answer_lower
            ]
            forbidden_found = [
                phrase for phrase in case.get("must_not_contain", [])
                if phrase.lower() in answer_lower
            ]

            answer_ok = len(missing_expected) == 0 and len(forbidden_found) == 0
            if forbidden_found:
                unsupported_count += 1

            # Tách lỗi Generation ra khỏi lỗi Retrieval
            if not answer_ok and retrieval_ok:
                generation_errors += 1

            results.append({
                "id": case["id"],
                "category": case["category"],
                "query": query,
                "route_ok": route_ok,
                "retrieval_ok": retrieval_ok,
                "answer_ok": answer_ok,
                "missing_expected": missing_expected,
                "forbidden_found": forbidden_found,
                "latency_ms": round(elapsed_ms, 2),
                "route": decision["route"],
                "data_source": decision["data_source"],
            })
    finally:
        for p in reversed(patches):
            p.stop()
        if engine is not None:
            engine.dispose()

    # Tổng hợp theo từng nhóm câu hỏi
    category_summary = {}
    for item in results:
        cat = item["category"]
        stats = category_summary.setdefault(cat, {"total": 0, "passed": 0})
        stats["total"] += 1
        if item["answer_ok"]:
            stats["passed"] += 1
    for cat, stats in category_summary.items():
        stats["accuracy_pct"] = round(100.0 * stats["passed"] / stats["total"], 2)

    total = len(results)
    passed_total = sum(1 for r in results if r["answer_ok"])

    avg_recall = (
        sum(m["recall"] for m in retrieval_scores) / len(retrieval_scores)
        if retrieval_scores else 0.0
    )
    avg_precision = (
        sum(m["precision"] for m in retrieval_scores) / len(retrieval_scores)
        if retrieval_scores else 0.0
    )
    avg_mrr = (
        sum(m["mrr"] for m in retrieval_scores) / len(retrieval_scores)
        if retrieval_scores else 0.0
    )
    exact_acc = (
        sum(1 for m in retrieval_scores if m["exact_ok"]) / len(retrieval_scores)
        if retrieval_scores else 0.0
    )

    return {
        "mode": mode,
        "total_questions": total,
        "overall_answer_passed": passed_total,
        "overall_answer_accuracy_pct": round(100.0 * passed_total / total, 2) if total else 0.0,
        "routing_accuracy_pct": round(100.0 * route_correct_count / total, 2) if total else 0.0,
        "retrieval_metrics": {
            "evaluated_course_queries": len(retrieval_scores),
            "exact_course_code_accuracy_pct": round(100.0 * exact_acc, 2),
            "recall_at_k": round(avg_recall, 4),
            "precision_at_k": round(avg_precision, 4),
            "mrr": round(avg_mrr, 4),
        },
        "error_breakdown": {
            "retrieval_errors": retrieval_errors,
            "generation_errors": generation_errors,
            "unsupported_or_hallucinated_answers": unsupported_count,
            "unsupported_rate_pct": round(100.0 * unsupported_count / total, 2) if total else 0.0,
        },
        "latency_ms": {
            "avg_ms": round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else 0.0,
            "p95_ms": round(percentile(latencies_ms, 95), 2),
        },
        "by_category": category_summary,
        "details": results,
    }


def main():
    parser = argparse.ArgumentParser(description="Chạy bộ đánh giá 40 câu hỏi chuẩn cho CIT Chatbot.")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--dataset", default="tests/benchmark_dataset.json")
    parser.add_argument("--init-sql", default="data/init.sql")
    parser.add_argument("--course-manifest", default="", help="Đường dẫn file course_source_manifest.json (tùy chọn).")
    parser.add_argument("--out", default="", help="Đường dẫn file JSON lưu kết quả (tùy chọn).")
    args = parser.parse_args()

    report = run_benchmark(
        dataset_path=Path(args.dataset),
        init_sql_path=Path(args.init_sql),
        mode=args.mode,
        course_manifest_path=Path(args.course_manifest) if args.course_manifest else None,
    )

    print("===================================================================")
    print(f"CIT CHATBOT EVALUATION REPORT (mode={report['mode']})")
    print("===================================================================")
    print(f"Total questions             : {report['total_questions']}")
    print(f"Overall answer accuracy     : {report['overall_answer_passed']}/{report['total_questions']} ({report['overall_answer_accuracy_pct']}%)")
    print(f"Routing accuracy            : {report['routing_accuracy_pct']}%")
    rm = report["retrieval_metrics"]
    print(f"Course exact-code accuracy  : {rm['exact_course_code_accuracy_pct']}% ({rm['evaluated_course_queries']} queries)")
    print(f"Recall@K / Precision@K / MRR: {rm['recall_at_k']} / {rm['precision_at_k']} / {rm['mrr']}")
    eb = report["error_breakdown"]
    print(f"Retrieval errors            : {eb['retrieval_errors']}")
    print(f"Generation errors           : {eb['generation_errors']}")
    print(f"Unsupported/Hallucination   : {eb['unsupported_or_hallucinated_answers']} ({eb['unsupported_rate_pct']}%)")
    lat = report["latency_ms"]
    print(f"Latency (avg / p95)         : {lat['avg_ms']} ms / {lat['p95_ms']} ms")
    print("\nBreakdown by category:")
    for cat, stats in report["by_category"].items():
        print(f"  - {cat:16s}: {stats['passed']}/{stats['total']} ({stats['accuracy_pct']}%)")

    failed = [item for item in report["details"] if not item["answer_ok"]]
    if failed:
        print("\nFailed cases:")
        for item in failed:
            print(f"  [{item['id']}] {item['query']} -> missing={item['missing_expected']} forbidden={item['forbidden_found']}")

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nSaved JSON report to: {out_path}")


if __name__ == "__main__":
    main()
