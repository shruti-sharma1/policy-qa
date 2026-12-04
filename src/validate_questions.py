"""Validate evaluation question structure and gold evidence against extraction."""

import argparse
import json
import logging
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUESTIONS_PATH = PROJECT_ROOT / "evals" / "questions.json"
DEFAULT_EXTRACTED_PATH = (
    PROJECT_ROOT / "data" / "extracted" / "10050-medicare-and-you.json"
)


def load_questions(path: Path) -> list[dict[str, Any]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(
            f"{path.name}: invalid JSON at line {error.lineno}, "
            f"column {error.colno}: {error.msg}."
        ) from error

    if isinstance(payload, dict):
        questions = payload.get("questions")
    elif isinstance(payload, list):
        questions = payload
    else:
        questions = None
    if not isinstance(questions, list):
        raise ValueError(
            f"{path.name}: expected a JSON object with a 'questions' list "
            "or a JSON list of question objects."
        )
    if not questions:
        raise ValueError(f"{path.name}: no questions found.")

    errors = []
    seen_question_ids = set()
    for index, question in enumerate(questions, start=1):
        if not isinstance(question, dict):
            errors.append(f"question #{index}: expected a JSON object.")
            continue

        question_id = question.get("question_id")
        label = (
            question_id
            if isinstance(question_id, str) and question_id.strip()
            else f"question #{index}"
        )
        if not isinstance(question_id, str) or not question_id.strip():
            errors.append(f"{label}: 'question_id' must be a non-empty string.")
        elif question_id in seen_question_ids:
            errors.append(f"{label}: duplicate question_id.")
        else:
            seen_question_ids.add(question_id)

        for field in ("question", "question_type", "split"):
            value = question.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{label}: '{field}' must be a non-empty string.")

        gold_pages = question.get("gold_pages")
        if not isinstance(gold_pages, list) or not gold_pages:
            errors.append(f"{label}: 'gold_pages' must be a non-empty list.")
        else:
            if any(type(page) is not int or page < 1 for page in gold_pages):
                errors.append(
                    f"{label}: every 'gold_pages' entry must be a positive integer."
                )
            if len(set(page for page in gold_pages if type(page) is int)) != len(
                [page for page in gold_pages if type(page) is int]
            ):
                errors.append(f"{label}: 'gold_pages' must not contain duplicates.")

        evidence_quotes = question.get("evidence_quotes")
        if not isinstance(evidence_quotes, list) or not evidence_quotes:
            errors.append(
                f"{label}: 'evidence_quotes' must be a non-empty list."
            )
        elif any(
            not isinstance(quote, str) or not quote.strip()
            for quote in evidence_quotes
        ):
            errors.append(
                f"{label}: every 'evidence_quotes' entry must be a "
                "non-empty string."
            )

    if errors:
        raise ValueError("Invalid questions:\n- " + "\n- ".join(errors))
    return questions


def load_extracted_pages(path: Path) -> dict[int, str]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(
            f"{path.name}: invalid JSON at line {error.lineno}, "
            f"column {error.colno}: {error.msg}."
        ) from error

    if not isinstance(payload, dict) or not isinstance(payload.get("pages"), list):
        raise ValueError(f"{path.name}: expected an object containing a 'pages' list.")

    pages = {}
    for index, page in enumerate(payload["pages"], start=1):
        if not isinstance(page, dict):
            raise ValueError(f"{path.name}: page entry {index} must be an object.")
        page_number = page.get("page_number")
        text = page.get("text")
        if type(page_number) is not int or page_number < 1:
            raise ValueError(
                f"{path.name}: page entry {index} has an invalid page_number."
            )
        if page_number in pages:
            raise ValueError(
                f"{path.name}: duplicate extracted page number {page_number}."
            )
        if not isinstance(text, str):
            raise ValueError(
                f"{path.name}: page {page_number} text must be a string."
            )
        pages[page_number] = text

    if not pages:
        raise ValueError(f"{path.name}: no extracted pages found.")
    return pages


def normalize_whitespace(text: str) -> str:
    return " ".join(text.split())


def validate_gold_data(
    questions: list[dict[str, Any]], extracted_path: Path
) -> list[str]:
    pages = load_extracted_pages(extracted_path)
    normalized_pages = {
        page_number: normalize_whitespace(text)
        for page_number, text in pages.items()
    }
    errors = []

    for question in questions:
        question_id = question["question_id"]
        gold_pages = question["gold_pages"]
        missing_pages = [page for page in gold_pages if page not in pages]
        if missing_pages:
            errors.append(
                f"{question_id}: gold page(s) not found in extraction: "
                f"{', '.join(str(page) for page in missing_pages)}."
            )

        available_gold_text = [
            normalized_pages[page] for page in gold_pages if page in pages
        ]
        for quote_index, quote in enumerate(question["evidence_quotes"], start=1):
            normalized_quote = normalize_whitespace(quote)
            if not any(
                normalized_quote in page_text
                for page_text in available_gold_text
            ):
                errors.append(
                    f"{question_id}: evidence_quotes[{quote_index}] was not "
                    "found on any existing gold page."
                )

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check evaluation gold pages and evidence quotes."
    )
    parser.add_argument(
        "--questions",
        type=Path,
        default=DEFAULT_QUESTIONS_PATH,
        help="Evaluation questions JSON file.",
    )
    parser.add_argument(
        "--extracted",
        type=Path,
        default=DEFAULT_EXTRACTED_PATH,
        help="Extracted document JSON used to validate pages and quotes.",
    )
    args = parser.parse_args(argv)

    try:
        questions = load_questions(args.questions)
        errors = validate_gold_data(questions, args.extracted)
    except (OSError, ValueError) as error:
        LOGGER.error("Could not validate questions: %s", error)
        return 1

    if errors:
        for error in errors:
            LOGGER.error("%s", error)
        LOGGER.error(
            "Validation failed: %d issue(s) across %d question(s).",
            len(errors),
            len(questions),
        )
        return 1

    print(
        f"Validation passed: {len(questions)} question(s), all gold pages "
        "exist and all evidence quotes appear on a gold page."
    )
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    raise SystemExit(main())
