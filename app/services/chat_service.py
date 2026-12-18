"""
Lớp điều phối mỏng (Thin Facade) cho dịch vụ chat (Phase 8).

Toàn bộ nghiệp vụ đã được tách rõ ràng:
- Điều phối hội thoại : app/services/conversation/orchestrator.py
- Nghiệp vụ Giảng viên: app/services/modules/lecturer_service.py
- Truy xuất Môn học   : app/services/retrieval/course_retriever.py
- Sinh câu trả lời    : app/services/generation/course_answer_generator.py & answer_generator.py

File này giữ nguyên chữ ký hàm `generate_answer_stream` và các helper cũ để
`app/services/rag_service.py` và `app/api/chat_router.py` không bị vỡ tương thích.
"""

from collections.abc import Iterator

from app.services.common import DEFAULT_TOP_K, logger
from app.services.conversation.orchestrator import handle_chat_stream
from app.services.modules.lecturer_service import (
    get_lecturer_display_type,
    is_compare_lecturer_question,
)


def generate_answer_stream(
    query: str,
    filters: dict | None = None,
    top_k: int = DEFAULT_TOP_K,
    session_id: str | None = None,
) -> Iterator[str]:
    """Điểm vào chính cho /api/chat: ủy quyền xử lý cho Conversation Orchestrator."""
    try:
        yield from handle_chat_stream(
            query=query,
            filters=filters,
            top_k=top_k,
            session_id=session_id,
        )
    except Exception:
        # Để chat_router.py trả về HTTP 500 nếu lỗi xảy ra trước khi bắt đầu stream
        logger.exception("Answer generation failed.")
        raise


__all__ = [
    "generate_answer_stream",
    "get_lecturer_display_type",
    "is_compare_lecturer_question",
]
