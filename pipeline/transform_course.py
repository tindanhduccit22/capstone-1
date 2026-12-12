import json
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter


def transform_course_to_chunks(
    input_file="course_data_raw.jsonl",
    output_file="course_data_chunked.jsonl",
):
    input_path = Path(input_file)
    output_path = Path(output_file)

    if not input_path.is_file():
        raise FileNotFoundError(
            f"Không tìm thấy Course Extract file: {input_path}"
        )

    if input_path.resolve() == output_path.resolve():
        raise ValueError(
            "Input và output không được trỏ đến cùng một file."
        )

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=["\n\n", "\n", ".", " ", ""],
    )

    # Đọc và validate toàn bộ dữ liệu trước khi tạo output.
    documents = []
    seen_doc_ids = set()

    with input_path.open("r", encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue

            try:
                data = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"JSON không hợp lệ tại dòng {line_number}: {exc}"
                ) from exc

            if not isinstance(data, dict):
                raise ValueError(
                    f"Dữ liệu tại dòng {line_number} phải là JSON object."
                )

            doc_id = data.get("doc_id")
            context_text = data.get("context_text")
            metadata = data.get("metadata")

            if not isinstance(doc_id, str) or not doc_id.strip():
                raise ValueError(
                    f"doc_id không hợp lệ tại dòng {line_number}."
                )

            if doc_id in seen_doc_ids:
                raise ValueError(
                    f"Phát hiện doc_id trùng lặp: {doc_id}"
                )

            if not isinstance(context_text, str) or not context_text.strip():
                raise ValueError(
                    f"context_text rỗng hoặc không hợp lệ: {doc_id}"
                )

            if not isinstance(metadata, dict):
                raise ValueError(
                    f"metadata không hợp lệ: {doc_id}"
                )

            if metadata.get("doc_type") != "course":
                raise ValueError(
                    f"doc_type phải là 'course': {doc_id}"
                )

            if not isinstance(metadata.get("course_code"), str):
                raise ValueError(
                    f"Thiếu course_code hợp lệ: {doc_id}"
                )

            if not isinstance(metadata.get("course_name"), str):
                raise ValueError(
                    f"Thiếu course_name hợp lệ: {doc_id}"
                )

            seen_doc_ids.add(doc_id)
            documents.append(data)

    if not documents:
        raise ValueError("Course Extract file không có dữ liệu.")

    # Chia tài liệu thành chunks.
    processed_chunks = []

    for document in documents:
        doc_id = document["doc_id"]
        chunks = text_splitter.split_text(document["context_text"])

        if not chunks:
            raise ValueError(f"Không tạo được chunk cho {doc_id}")

        for index, chunk_content in enumerate(chunks):
            processed_chunks.append(
                {
                    "source_id": doc_id,
                    "chunk_id": f"{doc_id}_chunk_{index}",
                    "content": chunk_content,
                    "metadata": document["metadata"],
                }
            )

    # Ghi ra file output sau khi toàn bộ dữ liệu đã được xử lý.
    with output_path.open("w", encoding="utf-8") as destination:
        for chunk in processed_chunks:
            destination.write(
                json.dumps(chunk, ensure_ascii=False) + "\n"
            )

    print("Course Transform completed successfully.")
    print(f"Documents: {len(documents)}")
    print(f"Chunks: {len(processed_chunks)}")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    transform_course_to_chunks()
