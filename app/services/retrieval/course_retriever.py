"""Course retrieval from the shared Qdrant collection."""

from qdrant_client import models

from app.services.common import (
    COLLECTION_NAME,
    DEFAULT_TOP_K,
    EMBEDDING_MODEL,
    logger,
    openai_client,
    qdrant,
)


def retrieve_course_context(
    query: str,
    top_k: int = DEFAULT_TOP_K,
) -> list[dict]:
    """
    Retrieve relevant Course chunks from Qdrant.

    Only points with doc_type='course' are eligible.
    Lecturer points are excluded by the mandatory filter.
    """
    query = query.strip()

    if not query:
        raise ValueError("Query must not be blank.")

    if top_k < 1:
        raise ValueError("top_k must be greater than zero.")

    try:
        # Step 1: Convert the question into an embedding vector.
        embedding_response = openai_client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=query,
            encoding_format="float",
        )

        query_vector = embedding_response.data[0].embedding

        # Step 2: Restrict vector search to Course points only.
        course_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="doc_type",
                    match=models.MatchValue(value="course"),
                )
            ]
        )

        # Step 3: Search the existing shared collection.
        search_results = qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            query_filter=course_filter,
            limit=top_k,
            with_payload=True,
            with_vectors=False,
        )

        # Step 4: Return relevant content and metadata.
        contexts = []

        for point in search_results.points:
            payload = point.payload or {}
            content = payload.get("content")

            if not isinstance(content, str) or not content.strip():
                continue

            contexts.append({
                "content": content.strip(),
                "course_code": payload.get("course_code"),
                "course_name": payload.get("course_name"),
                "source_id": payload.get("source_id"),
                "chunk_id": payload.get("chunk_id"),
                "score": point.score,
                "metadata": payload,
            })

            logger.info(
                "Course hit: %s | score=%.3f",
                payload.get("course_code"),
                point.score,
            )

        logger.info(
            "Course retrieval returned %d points; retained %d chunks.",
            len(search_results.points),
            len(contexts),
        )

        return contexts

    except Exception:
        logger.exception("Course retrieval failed.")
        raise
