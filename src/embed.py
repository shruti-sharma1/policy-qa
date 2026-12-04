"""Generate local text embeddings for JSONL chunks with FastEmbed."""

import argparse
import json
import logging
import math
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_DIR = PROJECT_ROOT / "data" / "chunks"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "embeddings"
DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"
MODEL_FILE_TAG = "bge-small-en-v1.5"
DEFAULT_BATCH_SIZE = 32
SAFE_CHUNK_TOKEN_LIMIT = 480
SUBCHUNK_OVERLAP_CHARACTERS = 150


def load_chunks(source_path: Path) -> list[dict[str, Any]]:
    chunks = []
    seen_ids = set()

    try:
        lines = source_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        raise

    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            raise ValueError(
                f"{source_path.name}: line {line_number} is blank; "
                "expected one JSON object per line."
            )
        try:
            chunk = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(
                f"{source_path.name}: invalid JSON on line {line_number}: "
                f"{error.msg}."
            ) from error

        if not isinstance(chunk, dict):
            raise ValueError(
                f"{source_path.name}: line {line_number} must be a JSON object."
            )

        required_fields = {
            "chunk_id",
            "doc",
            "page_start",
            "page_end",
            "source_start_char",
            "source_end_char",
            "page_metadata",
            "text",
            "char_count",
        }
        missing_fields = required_fields.difference(chunk)
        if missing_fields:
            missing = ", ".join(sorted(missing_fields))
            raise ValueError(
                f"{source_path.name}: line {line_number} is missing "
                f"required field(s): {missing}."
            )

        if not isinstance(chunk["chunk_id"], str) or not chunk["chunk_id"]:
            raise ValueError(
                f"{source_path.name}: line {line_number} has an invalid chunk_id."
            )
        if chunk["chunk_id"] in seen_ids:
            raise ValueError(
                f"{source_path.name}: duplicate chunk_id "
                f"{chunk['chunk_id']!r}."
            )
        seen_ids.add(chunk["chunk_id"])

        if not isinstance(chunk["doc"], str) or not chunk["doc"]:
            raise ValueError(
                f"{source_path.name}: line {line_number} has an invalid doc field."
            )
        for field in (
            "page_start",
            "page_end",
            "source_start_char",
            "source_end_char",
            "char_count",
        ):
            if type(chunk[field]) is not int or chunk[field] < 0:
                raise ValueError(
                    f"{source_path.name}: line {line_number} field "
                    f"{field!r} must be a non-negative integer."
                )
        if chunk["page_start"] < 1 or chunk["page_end"] < chunk["page_start"]:
            raise ValueError(
                f"{source_path.name}: line {line_number} has an invalid page range."
            )
        if chunk["source_end_char"] < chunk["source_start_char"]:
            raise ValueError(
                f"{source_path.name}: line {line_number} has reversed source offsets."
            )
        if not isinstance(chunk["page_metadata"], dict):
            raise ValueError(
                f"{source_path.name}: line {line_number} field "
                "'page_metadata' must be an object."
            )
        if not isinstance(chunk["text"], str):
            raise ValueError(
                f"{source_path.name}: line {line_number} field 'text' must be a string."
            )
        if chunk["char_count"] != len(chunk["text"]):
            raise ValueError(
                f"{source_path.name}: line {line_number} char_count does not "
                "match the text length."
            )
        if (
            chunk["source_end_char"] - chunk["source_start_char"]
            != chunk["char_count"]
        ):
            raise ValueError(
                f"{source_path.name}: line {line_number} source offsets do not "
                "match char_count."
            )
        if "embedding" in chunk:
            raise ValueError(
                f"{source_path.name}: line {line_number} already contains an "
                "'embedding' field; expected original chunk JSONL."
            )

        chunks.append(chunk)

    if not chunks:
        raise ValueError(f"{source_path.name}: no chunks found.")
    return chunks


def make_untruncated_tokenizer(model: Any) -> tuple[Any, int]:
    from tokenizers import Tokenizer

    model_tokenizer = model.model.tokenizer
    truncation = model_tokenizer.truncation
    if (
        not isinstance(truncation, dict)
        or type(truncation.get("max_length")) is not int
    ):
        raise RuntimeError("FastEmbed's tokenizer has no configured token limit.")

    tokenizer = Tokenizer.from_str(model_tokenizer.to_str())
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return tokenizer, truncation["max_length"]


def count_input_tokens(texts: list[str], tokenizer: Any) -> list[int]:
    return [
        len(encoding.ids) for encoding in tokenizer.encode_batch(texts)
    ]


def split_oversized_chunk(
    chunk: dict[str, Any], tokenizer: Any, token_limit: int
) -> list[dict[str, Any]]:
    text = chunk["text"]
    target_tokens = min(SAFE_CHUNK_TOKEN_LIMIT, token_limit)
    spans = []
    start = 0

    while start < len(text):
        if len(tokenizer.encode(text[start:]).ids) <= target_tokens:
            end = len(text)
        else:
            low = start + 1
            high = len(text)
            end = start
            while low <= high:
                middle = (low + high) // 2
                token_count = len(tokenizer.encode(text[start:middle]).ids)
                if token_count <= target_tokens:
                    end = middle
                    low = middle + 1
                else:
                    high = middle - 1

        if end == start:
            raise RuntimeError(
                f"Could not split {chunk['chunk_id']} below "
                f"{target_tokens} tokens."
            )

        if end < len(text):
            minimum_boundary = start + max(1, (end - start) // 2)
            for separator in ("\n", " ", "\t"):
                boundary = text.rfind(separator, start + 1, end)
                candidate_end = boundary + 1
                if boundary >= minimum_boundary and len(
                    tokenizer.encode(text[start:candidate_end]).ids
                ) <= target_tokens:
                    end = candidate_end
                    break

        spans.append((start, end))
        if end == len(text):
            break

        overlap = min(SUBCHUNK_OVERLAP_CHARACTERS, (end - start) // 2)
        next_start = end - overlap
        if next_start <= start:
            raise RuntimeError(
                f"Could not advance while splitting {chunk['chunk_id']}."
            )
        start = next_start

    children = []
    for start, end in spans:
        child = dict(chunk)
        child["chunk_id"] = (
            f"{chunk['chunk_id']}:part{start:06d}-{end:06d}"
        )
        child["parent_chunk_id"] = chunk["chunk_id"]
        child["source_start_char"] = chunk["source_start_char"] + start
        child["source_end_char"] = chunk["source_start_char"] + end
        child["text"] = text[start:end]
        child["char_count"] = len(child["text"])
        children.append(child)

    return children


def embed_chunks(
    chunks: list[dict[str, Any]], model: Any, batch_size: int
) -> tuple[list[dict[str, Any]], int]:
    embedded_chunks = []
    dimensions = None
    tokenizer, model_max_tokens = make_untruncated_tokenizer(model)
    prepared_chunks = []

    for chunk in chunks:
        token_count = len(tokenizer.encode(chunk["text"]).ids)
        if token_count > model_max_tokens:
            children = split_oversized_chunk(
                chunk, tokenizer, model_max_tokens
            )
            LOGGER.warning(
                "%s contains %d tokens; split into %d child chunks.",
                chunk["chunk_id"],
                token_count,
                len(children),
            )
            child_token_counts = count_input_tokens(
                [child["text"] for child in children], tokenizer
            )
            if len(child_token_counts) != len(children):
                raise RuntimeError(
                    f"Tokenizer returned {len(child_token_counts)} counts for "
                    f"{len(children)} child chunks."
                )
            for child, child_token_count in zip(
                children, child_token_counts
            ):
                if child_token_count > model_max_tokens:
                    raise RuntimeError(
                        f"Split chunk {child['chunk_id']} still has "
                        f"{child_token_count} tokens; model limit is "
                        f"{model_max_tokens}."
                    )
                prepared_chunks.append((child, child_token_count))
        else:
            prepared_chunks.append((chunk, token_count))

    for start in range(0, len(prepared_chunks), batch_size):
        batch = prepared_chunks[start : start + batch_size]
        batch_chunks = [chunk for chunk, _ in batch]
        vectors = list(
            model.embed(
                [chunk["text"] for chunk in batch_chunks],
                batch_size=batch_size,
            )
        )
        if len(vectors) != len(batch_chunks):
            raise RuntimeError(
                f"FastEmbed returned {len(vectors)} vectors for "
                f"{len(batch_chunks)} chunks."
            )

        for (chunk, token_count), vector in zip(batch, vectors):
            embedding = [float(value) for value in vector]
            if not embedding:
                raise RuntimeError(
                    f"FastEmbed returned an empty vector for {chunk['chunk_id']}."
                )
            if not all(math.isfinite(value) for value in embedding):
                raise RuntimeError(
                    f"FastEmbed returned a non-finite value for {chunk['chunk_id']}."
                )
            if dimensions is None:
                dimensions = len(embedding)
            elif len(embedding) != dimensions:
                raise RuntimeError(
                    "FastEmbed returned vectors with inconsistent dimensions."
                )

            output_chunk = dict(chunk)
            output_chunk["embedding"] = embedding
            output_chunk["embedding_model"] = DEFAULT_MODEL
            output_chunk["embedding_dimensions"] = len(embedding)
            output_chunk["input_token_count"] = token_count
            output_chunk["model_max_tokens"] = model_max_tokens
            output_chunk["input_truncated"] = False
            embedded_chunks.append(output_chunk)

    if dimensions is None:
        raise RuntimeError("No embedding vectors were generated.")
    return embedded_chunks, dimensions


def output_path_for(
    source_path: Path, output_dir: Path
) -> Path:
    return output_dir / (
        f"{source_path.stem}.model-{MODEL_FILE_TAG}.embeddings.jsonl"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate local embeddings for chunk JSONL files."
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help="Number of chunks to embed at once (default: 32).",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DEFAULT_INPUT_DIR,
        help="Folder containing chunk JSONL files.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Separate folder for embedding JSONL files.",
    )
    args = parser.parse_args(argv)

    if args.batch_size <= 0:
        parser.error("--batch-size must be greater than zero")
    if not args.input_dir.is_dir():
        LOGGER.error("Input folder does not exist: %s", args.input_dir)
        return 1
    if args.input_dir.resolve() == args.output_dir.resolve():
        parser.error("--output-dir must be separate from --input-dir")

    source_paths = sorted(
        args.input_dir.glob("*.jsonl"),
        key=lambda path: path.name.casefold(),
    )
    if not source_paths:
        LOGGER.error("No chunk JSONL files found in %s", args.input_dir)
        return 1

    input_groups = []
    all_chunk_ids = set()
    for source_path in source_paths:
        try:
            chunks = load_chunks(source_path)
        except (OSError, ValueError) as error:
            LOGGER.error("Could not read chunks from %s: %s", source_path.name, error)
            return 1

        for chunk in chunks:
            if chunk["chunk_id"] in all_chunk_ids:
                LOGGER.error(
                    "Duplicate chunk_id across input files: %s",
                    chunk["chunk_id"],
                )
                return 1
            all_chunk_ids.add(chunk["chunk_id"])
        input_groups.append((source_path, chunks))

    try:
        from fastembed import TextEmbedding
    except ImportError as error:
        LOGGER.error(
            "FastEmbed is not available in this Python environment. "
            "No packages were installed: %s",
            error,
        )
        return 1

    LOGGER.info(
        "Loading %s; first use may download model weights to FastEmbed's local cache.",
        DEFAULT_MODEL,
    )
    model = TextEmbedding(model_name=DEFAULT_MODEL)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    total_chunks = 0
    dimensions = None
    for source_path, chunks in input_groups:
        embedded_chunks, file_dimensions = embed_chunks(
            chunks, model, args.batch_size
        )
        if dimensions is None:
            dimensions = file_dimensions
        elif file_dimensions != dimensions:
            raise RuntimeError(
                "The selected model returned different dimensions across files."
            )

        output_path = output_path_for(source_path, args.output_dir)
        output_text = "".join(
            json.dumps(chunk, ensure_ascii=False, allow_nan=False) + "\n"
            for chunk in embedded_chunks
        )
        output_path.write_text(output_text, encoding="utf-8")
        total_chunks += len(embedded_chunks)
        LOGGER.info(
            "%s: embedded %d chunks; dimensions: %d; output: %s",
            source_path.name,
            len(embedded_chunks),
            file_dimensions,
            output_path,
        )

    LOGGER.info(
        "Finished: %d input file(s), %d embedded chunk(s), model %s, "
        "%d dimensions. Original chunk files were not modified.",
        len(input_groups),
        total_chunks,
        DEFAULT_MODEL,
        dimensions,
    )
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    raise SystemExit(main())
