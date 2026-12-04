"""Search embedded policy chunks with cosine similarity."""

import argparse
import json
import logging
import math
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EMBEDDINGS_PATH = (
    PROJECT_ROOT
    / "data"
    / "embeddings"
    / "10050-medicare-and-you.chars-1000.overlap-150.raw."
    "model-bge-small-en-v1.5.embeddings.jsonl"
)
MODEL_NAME = "BAAI/bge-small-en-v1.5"
VECTOR_DIMENSIONS = 384
RESULT_LIMIT = 5


def load_embeddings(path: Path) -> list[dict[str, Any]]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        raise

    records = []
    seen_chunk_ids = set()
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            raise ValueError(
                f"{path.name}: line {line_number} is blank; "
                "expected one JSON object per line."
            )
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(
                f"{path.name}: invalid JSON on line {line_number}: "
                f"{error.msg}."
            ) from error

        if not isinstance(record, dict):
            raise ValueError(
                f"{path.name}: line {line_number} must be a JSON object."
            )

        for field in (
            "chunk_id",
            "doc",
            "page_start",
            "page_end",
            "text",
            "embedding_model",
            "embedding_dimensions",
            "embedding",
        ):
            if field not in record:
                raise ValueError(
                    f"{path.name}: line {line_number} is missing "
                    f"required field {field!r}."
                )

        chunk_id = record["chunk_id"]
        if not isinstance(chunk_id, str) or not chunk_id:
            raise ValueError(
                f"{path.name}: line {line_number} has an invalid chunk_id."
            )
        if chunk_id in seen_chunk_ids:
            raise ValueError(f"{path.name}: duplicate chunk_id {chunk_id!r}.")
        seen_chunk_ids.add(chunk_id)

        if not isinstance(record["doc"], str) or not record["doc"]:
            raise ValueError(f"{path.name}: line {line_number} has an invalid doc.")
        if (
            type(record["page_start"]) is not int
            or type(record["page_end"]) is not int
            or record["page_start"] < 1
            or record["page_end"] < record["page_start"]
        ):
            raise ValueError(
                f"{path.name}: line {line_number} has an invalid page range."
            )
        if not isinstance(record["text"], str) or not record["text"].strip():
            raise ValueError(
                f"{path.name}: line {line_number} has no searchable text."
            )
        if record["embedding_model"] != MODEL_NAME:
            raise ValueError(
                f"{path.name}: line {line_number} uses model "
                f"{record['embedding_model']!r}; expected {MODEL_NAME!r}."
            )
        if (
            type(record["embedding_dimensions"]) is not int
            or record["embedding_dimensions"] != VECTOR_DIMENSIONS
        ):
            raise ValueError(
                f"{path.name}: line {line_number} must contain a "
                f"{VECTOR_DIMENSIONS}-dimension embedding."
            )

        vector = record["embedding"]
        if not isinstance(vector, list) or len(vector) != VECTOR_DIMENSIONS:
            raise ValueError(
                f"{path.name}: line {line_number} embedding must be a list "
                f"of {VECTOR_DIMENSIONS} numbers."
            )
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in vector
        ):
            raise ValueError(
                f"{path.name}: line {line_number} embedding contains "
                "a non-numeric or non-finite value."
            )
        if math.sqrt(sum(value * value for value in vector)) == 0:
            raise ValueError(
                f"{path.name}: line {line_number} embedding has zero length."
            )

        records.append(record)

    if not records:
        raise ValueError(f"{path.name}: no embeddings found.")
    return records


def cosine_similarity(left: list[float], right: list[float]) -> float:
    dot_product = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        raise ValueError("Cosine similarity is undefined for a zero-length vector.")
    return dot_product / (left_norm * right_norm)


def search(
    query: str, records: list[dict[str, Any]], model: Any
) -> list[tuple[float, dict[str, Any]]]:
    query_vectors = list(model.query_embed(query))
    if len(query_vectors) != 1:
        raise RuntimeError(
            f"FastEmbed returned {len(query_vectors)} vectors for one query."
        )

    query_vector = [float(value) for value in query_vectors[0]]
    if len(query_vector) != VECTOR_DIMENSIONS:
        raise RuntimeError(
            f"Query embedding has {len(query_vector)} dimensions; "
            f"expected {VECTOR_DIMENSIONS}."
        )
    if not all(math.isfinite(value) for value in query_vector):
        raise RuntimeError("Query embedding contains a non-finite value.")

    scored_records = [
        (cosine_similarity(query_vector, record["embedding"]), record)
        for record in records
    ]
    scored_records.sort(key=lambda result: result[0], reverse=True)
    return scored_records[:RESULT_LIMIT]


def display_results(
    results: list[tuple[float, dict[str, Any]]], query: str
) -> None:
    print(f'\nTop {len(results)} matches for: "{query}"')
    for rank, (score, record) in enumerate(results, start=1):
        if record["page_start"] == record["page_end"]:
            page_label = str(record["page_start"])
        else:
            page_label = f"{record['page_start']}-{record['page_end']}"
        print(f"\n{rank}. {record['chunk_id']}")
        print(f"   Page: {page_label} | Cosine similarity: {score:.4f}")
        print(record["text"].strip())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Find the five most similar handbook passages for a query."
    )
    parser.add_argument(
        "query",
        nargs="+",
        help="Natural-language question or search phrase.",
    )
    parser.add_argument(
        "--embeddings",
        type=Path,
        default=DEFAULT_EMBEDDINGS_PATH,
        help="Embedding JSONL file (defaults to the Medicare handbook embeddings).",
    )
    args = parser.parse_args(argv)
    query = " ".join(args.query).strip()
    if not query:
        parser.error("query must not be empty or whitespace.")

    if not args.embeddings.is_file():
        LOGGER.error("Embedding file not found: %s", args.embeddings)
        return 1
    try:
        records = load_embeddings(args.embeddings)
    except (OSError, ValueError) as error:
        LOGGER.error("Could not load embeddings: %s", error)
        return 1

    try:
        from fastembed import TextEmbedding

        model = TextEmbedding(model_name=MODEL_NAME, local_files_only=True)
        results = search(query, records, model)
    except ImportError as error:
        LOGGER.error("FastEmbed is unavailable in this Python environment: %s", error)
        return 1
    except (OSError, RuntimeError, ValueError) as error:
        LOGGER.error("Could not search with the cached embedding model: %s", error)
        return 1

    display_results(results, query)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    raise SystemExit(main())
