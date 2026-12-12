import argparse
import json
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from qdrant_client import QdrantClient, models


load_dotenv()

COLLECTION_NAME = "cit_chatbot_collection"
EMBEDDING_MODEL = "text-embedding-3-small"
VECTOR_SIZE = 1536
BATCH_SIZE = 100

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

qdrant = QdrantClient(
    url=QDRANT_URL,
    api_key=QDRANT_API_KEY,
)

openai_client = (
    OpenAI(api_key=OPENAI_API_KEY)
    if OPENAI_API_KEY
    else None
)


def load_course_chunks(input_file):
    """Read and validate the entire Course JSONL file."""

    input_path = Path(input_file)

    if not input_path.is_file():
        raise FileNotFoundError(
            f"Course chunk file not found: {input_path}"
        )

    chunks = []
    seen_chunk_ids = set()

    with input_path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                data = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON at line {line_number}: {exc}"
                ) from exc

            if not isinstance(data, dict):
                raise ValueError(
                    f"Line {line_number} must contain a JSON object."
                )

            source_id = data.get("source_id")
            chunk_id = data.get("chunk_id")
            content = data.get("content")
            metadata = data.get("metadata")

            if not isinstance(source_id, str) or not source_id.startswith("course:"):
                raise ValueError(
                    f"Invalid Course source_id at line {line_number}."
                )

            if not isinstance(chunk_id, str) or not chunk_id.strip():
                raise ValueError(
                    f"Invalid chunk_id at line {line_number}."
                )

            if chunk_id in seen_chunk_ids:
                raise ValueError(
                    f"Duplicate chunk_id: {chunk_id}"
                )

            if not isinstance(content, str) or not content.strip():
                raise ValueError(
                    f"Empty content at line {line_number}."
                )

            if not isinstance(metadata, dict):
                raise ValueError(
                    f"Invalid metadata at line {line_number}."
                )

            if metadata.get("doc_type") != "course":
                raise ValueError(
                    f"doc_type must be 'course': {chunk_id}"
                )

            for field in ("course_code", "course_name"):
                if not isinstance(metadata.get(field), str) or not metadata[field].strip():
                    raise ValueError(
                        f"Missing or invalid {field}: {chunk_id}"
                    )

            # Prevent Course data from overwriting Lecturer identifiers.
            forbidden_fields = {
                "parent_doc_id",
                "source_id",
                "chunk_id",
                "content",
            }

            conflicts = forbidden_fields.intersection(metadata)

            if conflicts:
                raise ValueError(
                    f"Reserved metadata fields found in {chunk_id}: {conflicts}"
                )

            seen_chunk_ids.add(chunk_id)
            chunks.append(data)

    if not chunks:
        raise ValueError("No Course chunks found.")

    return chunks


def check_collection():
    """Verify the existing collection without creating or modifying it."""

    collections = qdrant.get_collections().collections
    collection_names = {item.name for item in collections}

    if COLLECTION_NAME not in collection_names:
        raise RuntimeError(
            f"Collection '{COLLECTION_NAME}' does not exist. "
            "Loader will not create it."
        )

    info = qdrant.get_collection(COLLECTION_NAME)

    vectors = info.config.params.vectors

    if isinstance(vectors, dict):
        raise RuntimeError(
            "Named vectors detected. Manual configuration review required."
        )

    if vectors.size != VECTOR_SIZE:
        raise RuntimeError(
            f"Unexpected vector size: {vectors.size}"
        )

    if vectors.distance != models.Distance.COSINE:
        raise RuntimeError(
            f"Unexpected distance metric: {vectors.distance}"
        )

    if info.points_count is None:
        raise RuntimeError("Cannot verify collection point count.")

    return info


def get_existing_course_point_ids():
    """Read existing Course point IDs only."""

    course_filter = models.Filter(
        must=[
            models.FieldCondition(
                key="doc_type",
                match=models.MatchValue(value="course"),
            )
        ]
    )

    existing_ids = set()
    offset = None

    while True:
        points, offset = qdrant.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=course_filter,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )

        existing_ids.update(str(point.id) for point in points)

        if offset is None:
            break

    return existing_ids


def create_point_ids(chunks):
    """Generate stable IDs from chunk_id."""

    return [
        str(uuid.uuid5(uuid.NAMESPACE_DNS, chunk["chunk_id"]))
        for chunk in chunks
    ]


def generate_embeddings(chunks):
    """Generate all embeddings before any Qdrant upsert."""

    if openai_client is None:
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    all_vectors = []

    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start:start + BATCH_SIZE]

        response = openai_client.embeddings.create(
            input=[item["content"] for item in batch],
            model=EMBEDDING_MODEL,
        )

        ordered_items = sorted(
            response.data,
            key=lambda item: item.index,
        )

        if len(ordered_items) != len(batch):
            raise RuntimeError("Embedding response count mismatch.")

        vectors = [item.embedding for item in ordered_items]

        if any(len(vector) != VECTOR_SIZE for vector in vectors):
            raise RuntimeError("Unexpected embedding dimensions.")

        all_vectors.extend(vectors)

    if len(all_vectors) != len(chunks):
        raise RuntimeError("Total embedding count mismatch.")

    return all_vectors


def load_course_to_qdrant(input_file, confirm_upsert=False):
    print("Step 1: Validating Course chunks...")
    chunks = load_course_chunks(input_file)

    print(f"Validated chunks: {len(chunks)}")

    print("\nStep 2: Checking existing Qdrant collection...")
    info = check_collection()

    print(f"Collection: {COLLECTION_NAME}")
    print(f"Collection status: {info.status}")
    print(f"Existing total points: {info.points_count}")

    point_ids = create_point_ids(chunks)
    expected_ids = set(point_ids)

    print("\nStep 3: Checking existing Course points...")
    existing_ids = get_existing_course_point_ids()

    unexpected_ids = existing_ids - expected_ids

    if unexpected_ids:
        raise RuntimeError(
            f"Found {len(unexpected_ids)} existing Course points "
            "whose IDs are not present in the current input. "
            "Refusing to upsert to avoid leaving stale data."
        )

    print(f"Existing Course points: {len(existing_ids)}")
    print(f"New Course point IDs: {len(expected_ids - existing_ids)}")

    if not confirm_upsert:
        print("\nDRY RUN completed successfully.")
        print("No embeddings generated. No Qdrant points modified.")
        return

    print("\nStep 4: Generating embeddings...")
    vectors = generate_embeddings(chunks)

    print(f"Generated embeddings: {len(vectors)}")

    print("\nStep 5: Preparing Qdrant points...")
    points = []

    for data, vector, point_id in zip(
        chunks,
        vectors,
        point_ids,
        strict=True,
    ):
        payload = {
            **data["metadata"],
            "doc_type": "course",
            "source_id": data["source_id"],
            "chunk_id": data["chunk_id"],
            "content": data["content"],
        }

        points.append(
            models.PointStruct(
                id=point_id,
                vector=vector,
                payload=payload,
            )
        )

    print("\nStep 6: Upserting Course points...")
    qdrant.upsert(
        collection_name=COLLECTION_NAME,
        points=points,
        wait=True,
    )

    print("\nCourse Load completed successfully.")
    print(f"Upserted points: {len(points)}")

    final_info = qdrant.get_collection(COLLECTION_NAME)
    print(f"Total collection points: {final_info.points_count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Load Course chunks into the existing Qdrant collection."
    )

    parser.add_argument(
        "--input",
        default="/app/course_data_chunked.jsonl",
        help="Path to Course chunk JSONL file.",
    )

    parser.add_argument(
        "--confirm-upsert",
        action="store_true",
        help="Explicitly allow embedding and Qdrant upsert.",
    )

    args = parser.parse_args()

    load_course_to_qdrant(
        input_file=args.input,
        confirm_upsert=args.confirm_upsert,
    )
