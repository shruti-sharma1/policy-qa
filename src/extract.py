"""Extract searchable text from PDFs into one JSON file per document."""

import argparse
import json
import logging
from pathlib import Path
from typing import Sequence

import pymupdf


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_DIR = PROJECT_ROOT / "data" / "pdfs"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "extracted"
DEFAULT_MIN_TEXT_CHARS = 100


def extract_pdf(
    pdf_path: Path, output_dir: Path, min_text_chars: int
) -> Path:
    """Extract pages from one PDF and write the result as UTF-8 JSON."""
    pages = []
    with pymupdf.open(pdf_path) as document:
        if document.needs_pass:
            raise ValueError("PDF is password-protected")

        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text")
            non_whitespace_characters = sum(
                not character.isspace() for character in text
            )
            pages.append(
                {
                    "page_number": page_number,
                    "text": text,
                    "non_whitespace_characters": non_whitespace_characters,
                    "low_text": non_whitespace_characters < min_text_chars,
                }
            )

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / (pdf_path.stem + ".json")
    result = {
        "document_name": pdf_path.name,
        "minimum_text_characters": min_text_chars,
        "pages": pages,
    }
    output_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return output_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract text from PDFs and save one JSON file per PDF."
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DEFAULT_INPUT_DIR,
        help="Folder containing PDFs (default: data/pdfs)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Folder for JSON output (default: data/extracted)",
    )
    parser.add_argument(
        "--min-text-chars",
        type=int,
        default=DEFAULT_MIN_TEXT_CHARS,
        help="Flag pages with fewer non-whitespace characters (default: 100)",
    )
    args = parser.parse_args(argv)
    if args.min_text_chars < 0:
        parser.error("--min-text-chars must be zero or greater")

    if not args.input_dir.is_dir():
        LOGGER.error("Input folder does not exist: %s", args.input_dir)
        return 1

    pdf_paths = sorted(
        (
            path
            for path in args.input_dir.iterdir()
            if path.is_file() and path.suffix.lower() == ".pdf"
        ),
        key=lambda path: path.name.lower(),
    )
    if not pdf_paths:
        LOGGER.warning("No PDF files found in %s", args.input_dir)
        return 1

    failures = 0
    for pdf_path in pdf_paths:
        try:
            output_path = extract_pdf(
                pdf_path, args.output_dir, args.min_text_chars
            )
            LOGGER.info("Extracted %s -> %s", pdf_path.name, output_path)
        except (
            OSError,
            RuntimeError,
            ValueError,
            pymupdf.FileDataError,
        ) as error:
            failures += 1
            LOGGER.error("Could not extract %s: %s", pdf_path.name, error)

    if failures:
        LOGGER.error("Extraction finished with %d failed PDF(s).", failures)
        return 1

    LOGGER.info("Successfully extracted %d PDF(s).", len(pdf_paths))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    raise SystemExit(main())