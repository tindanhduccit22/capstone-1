"""
File tương thích ngược cho các module cũ đang import từ app.services.query_analyzer
(ví dụ: app/services/rag_service.py).

Toàn bộ logic phân tích câu hỏi Phase 2 được đặt gọn trong:
- app/services/conversation/query_schema.py
- app/services/conversation/query_normalizer.py
- app/services/conversation/query_analyzer.py
"""

from app.services.conversation.query_analyzer import (
    ANALYZER_PROMPT,
    MAJORS,
    RESEARCH_AREAS,
    analyze_query,
    analyze_query_offline,
    clean_cohort,
    clean_domain,
    clean_email,
    clean_intent,
    clean_major,
    clean_phone_number,
    clean_query_type,
    clean_research_areas,
)

__all__ = [
    "ANALYZER_PROMPT",
    "MAJORS",
    "RESEARCH_AREAS",
    "analyze_query",
    "analyze_query_offline",
    "clean_cohort",
    "clean_domain",
    "clean_email",
    "clean_intent",
    "clean_major",
    "clean_phone_number",
    "clean_query_type",
    "clean_research_areas",
]
