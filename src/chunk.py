"""Split extracted PDF page text into deterministic character-based chunks."""

import argparse
import hashlib
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_DIR = PROJECT_ROOT / "data" / "extracted"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "chunks"
DEFAULT_CHUNK_SIZE = 1000
DEFAULT_OVERLAP = 150


@dataclass
class DocumentStats:
    output_path: Path
    page_count: int
    skipped_pages: list[int]
    chunk_count: int
    source_characters: int
    chunk_characters: int


def validate_document(payload: Any, source_path: Path) -> tuple[str, list[dict[str, Any]]]:
    """Validate the extraction JSON structure and its derived page metadata."""
    if not isinstance(payload, dict):
        raise ValueError(f"{source_path.name}: top-level JSON value must be an object.")

    document_name = payload.get("document_name")
    if not isinstance(document_name, str) or not document_name.strip():
        raise ValueError(
            f"{source_path.name}: 'document_name' must be a non-empty string."
        )

    minimum_text_characters = payload.get("minimum_text_characters")
    if (
        type(minimum_text_characters) is not int
        or minimum_text_characters < 0
    ):
        raise ValueError(
            f"{source_path.name}: 'minimum_text_characters' must be a "
            "non-negative integer."
        )

    pages = payload.get("pages")
    if not isinstance(pages, list):
        raise ValueError(f"{source_path.name}: 'pages' must be a list.")

    previous_page_number = 0
    for index, page in enumerate(pages, start=1):
        context = f"{source_path.name}: page entry {index}"
        if not isinstance(page, dict):
            raise ValueError(f"{context} must be an object.")

        page_number = page.get("page_number")
        if type(page_number) is not int or page_number < 1:
            raise ValueError(f"{context} needs a positive integer 'page_number'.")
        if page_number <= previous_page_number:
            raise ValueError(
                f"{context} has page_number {page_number}; page numbers must "
                "be strictly increasing."
            )
        previous_page_number = page_number

        text = page.get("text")
        if not isinstance(text, str):
            raise ValueError(
                f"{source_path.name}: page {page_number} field 'text' must be a string."
            )

        non_whitespace_characters = page.get("non_whitespace_characters")
        if (
            type(non_whitespace_characters) is not int
            or non_whitespace_characters < 0
        ):
            raise ValueError(
                f"{source_path.name}: page {page_number} field "
                "'non_whitespace_characters' must be a non-negative integer."
            )

        actual_non_whitespace_characters = sum(
            not character.isspace() for character in text
        )
        if non_whitespace_characters != actual_non_whitespace_characters:
            raise ValueError(
                f"{source_path.name}: page {page_number} records "
                f"{non_whitespace_characters} non-whitespace characters, but its "
                f"text contains {actual_non_whitespace_characters}."
            )

        low_text = page.get("low_text")
        if type(low_text) is not bool:
            raise ValueError(
                f"{source_path.name}: page {page_number} field 'low_text' "
                "must be a boolean."
            )
        expected_low_text = (
            non_whitespace_characters < minimum_text_characters
        )
        if low_text != expected_low_text:
            raise ValueError(
                f"{source_path.name}: page {page_number} has low_text={low_text}, "
                f"but the recorded threshold implies {expected_low_text}."
            )

    return document_name, pages


def clean_text(text: str) -> str:
    """Apply conservative normalization without changing line or list structure."""
    return text.replace("\u00a0", " ")


def iter_page_spans(
    text: str, chunk_size: int, overlap: int
) -> Iterator[tuple[int, int]]:
    """Yield page-local [start, end) spans that cover all source characters."""
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        yield start, end
        if end == len(text):
            break
        start = end - overlap


def make_document_key(document_name: str) -> str:
    stem = Path(document_name).stem
    readable_stem = re.sub(r"[^A-Za-z0-9]+", "-", stem).strip("-").lower()
    if not readable_stem:
        readable_stem = "document"
    digest = hashlib.sha256(document_name.encode("utf-8")).hexdigest()[:10]
    return f"{readable_stem}-{digest}"


def build_chunks(
    document_name: str,
    pages: list[dict[str, Any]],
    chunk_size: int,
    overlap: int,
    include_cleaned_text: bool,
    source_json: str,
) -> tuple[list[dict[str, Any]], list[int], int]:
    document_key = make_document_key(document_name)
    chunks = []
    skipped_pages = []
    source_characters = 0

    for page in pages:
        page_number = page["page_number"]
        page_text = page["text"]
        if page_text == "":
            skipped_pages.append(page_number)
            continue

        source_characters += len(page_text)
        page_metadata = {
            key: value for key, value in page.items() if key != "text"
        }
        for start, end in iter_page_spans(page_text, chunk_size, overlap):
            chunk_text = page_text[start:end]
            chunk = {
                "chunk_id": (
                    f"{document_key}:p{page_number:04d}:"
                    f"o{start:06d}-{end:06d}"
                ),
                "doc": document_name,
                "page_start": page_number,
                "page_end": page_number,
                "source_start_char": start,
                "source_end_char": end,
                "source_json": source_json,
                "page_metadata": page_metadata,
                "text": chunk_text,
                "char_count": len(chunk_text),
            }
            if include_cleaned_text:
                chunk["cleaned_text"] = clean_text(chunk_text)
            chunks.append(chunk)

    return chunks, skipped_pages, source_characters


def process_document(
    source_path: Path,
    output_dir: Path,
    chunk_size: int,
    overlap: int,
    include_cleaned_text: bool,
) -> DocumentStats:
    try:
        payload = json.loads(source_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(
            f"{source_path.name}: invalid JSON at line {error.lineno}, "
            f"column {error.colno}: {error.msg}"
        ) from error

    document_name, pages = validate_document(payload, source_path)
    chunks, skipped_pages, source_characters = build_chunks(
        document_name,
        pages,
        chunk_size,
        overlap,
        include_cleaned_text,
        source_path.name,
    )

    mode = "raw-and-cleaned" if include_cleaned_text else "raw"
    output_name = (
        f"{source_path.stem}.chars-{chunk_size}.overlap-{overlap}."
        f"{mode}.jsonl"
    )
    output_path = output_dir / output_name
    output_dir.mkdir(parents=True, exist_ok=True)
    jsonl = "".join(
        json.dumps(chunk, ensure_ascii=False) + "\n" for chunk in chunks
    )
    output_path.write_text(jsonl, encoding="utf-8")

    return DocumentStats(
        output_path=output_path,
        page_count=len(pages),
        skipped_pages=skipped_pages,
        chunk_count=len(chunks),
        source_characters=source_characters,
        chunk_characters=sum(chunk["char_count"] for chunk in chunks),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Create page-local JSONL chunks from extracted PDF text."
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=DEFAULT_CHUNK_SIZE,
        help="Maximum characters per chunk (default: 1000).",
    )
    parser.add_argument(
        "--overlap",
        type=int,
        default=DEFAULT_OVERLAP,
        help="Characters shared between chunks on a page (default: 150).",
    )
    parser.add_argument(
        "--clean-text",
        action="store_true",
        help="Add a conservative cleaned_text field; raw text is always preserved.",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DEFAULT_INPUT_DIR,
        help="Folder containing extraction JSON files.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Folder for JSONL output files.",
    )
    args = parser.parse_args(argv)

    if args.chunk_size <= 0:
        parser.error("--chunk-size must be greater than zero")
    if args.overlap < 0 or args.overlap >= args.chunk_size:
        parser.error("--overlap must be at least zero and smaller than --chunk-size")
    if not args.input_dir.is_dir():
        LOGGER.error("Input folder does not exist: %s", args.input_dir)
        return 1

    source_paths = sorted(
        args.input_dir.glob("*.json"),
        key=lambda path: path.name.casefold(),
    )
    if not source_paths:
        LOGGER.error("No extraction JSON files found in %s", args.input_dir)
        return 1

    failures = 0
    completed = []
    for source_path in source_paths:
        try:
            stats = process_document(
                source_path,
                args.output_dir,
                args.chunk_size,
                args.overlap,
                args.clean_text,
            )
        except (OSError, ValueError) as error:
            failures += 1
            LOGGER.error("Could not chunk %s: %s", source_path.name, error)
            continue

        completed.append(stats)
        skipped = (
            f"{len(stats.skipped_pages)} ({page_numbers(stats.skipped_pages)})"
            if stats.skipped_pages
            else "0 (none)"
        )
        LOGGER.info(
            "%s: wrote %d chunks from %d pages; skipped empty pages: %s; "
            "source characters: %d; chunk characters including overlap: %d; "
            "output: %s",
            source_path.name,
            stats.chunk_count,
            stats.page_count,
            skipped,
            stats.source_characters,
            stats.chunk_characters,
            stats.output_path,
        )

    total_chunks = sum(stats.chunk_count for stats in completed)
    total_pages = sum(stats.page_count for stats in completed)
    total_skipped_pages = sum(len(stats.skipped_pages) for stats in completed)
    total_source_characters = sum(
        stats.source_characters for stats in completed
    )
    total_chunk_characters = sum(
        stats.chunk_characters for stats in completed
    )
    skipped_page_details = "; ".join(
        f"{stats.output_path.name}: {page_numbers(stats.skipped_pages)}"
        for stats in completed
        if stats.skipped_pages
    ) or "none"
    LOGGER.info(
        "Finished: %d document(s), %d chunk(s), %d page(s), "
        "%d empty page(s) skipped (source document/page numbers: %s), "
        "%d source characters preserved, "
        "%d chunk characters including overlap.",
        len(completed),
        total_chunks,
        total_pages,
        total_skipped_pages,
        skipped_page_details,
        total_source_characters,
        total_chunk_characters,
    )

    return 1 if failures else 0


def page_numbers(numbers: list[int]) -> str:
    return ", ".join(str(number) for number in numbers)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    raise SystemExit(main())
