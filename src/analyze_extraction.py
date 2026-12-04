"""Report text-extraction clues that may need review against the source PDF."""

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON_PATH = (
    PROJECT_ROOT
    / "data"
    / "extracted"
    / "10050-medicare-and-you.json"
)
DEFAULT_NOTES_PATH = PROJECT_ROOT / "notes.md"
MAX_SNIPPET_LENGTH = 200
SHORT_LINE_MAX_LENGTH = 20
MANY_SHORT_LINES = 15
MANY_NUMERIC_LINES = 5

NUMERIC_LINE_PATTERN = re.compile(r"^[\s$€£¥()\d,./%+\-–—]+$")
HYPHENATED_LINE_BREAK_PATTERN = re.compile(
    r"(?m)\b[A-Za-z]{2,}-[ \t]*\r?\n[ \t]*[A-Za-z]{2,}\b"
)

SPECIAL_CHARACTERS = (
    ("ligature ff", "\ufb00"),
    ("ligature fi", "\ufb01"),
    ("ligature fl", "\ufb02"),
    ("ligature ffi", "\ufb03"),
    ("ligature ffl", "\ufb04"),
    ("ligature st", "\ufb05"),
    ("ligature st (alternate)", "\ufb06"),
    ("non-breaking space", "\u00a0"),
    ("narrow non-breaking space", "\u202f"),
    ("figure space", "\u2007"),
    ("bullet", "\u2022"),
    ("black small square", "\u25aa"),
    ("white small square", "\u25ab"),
    ("white bullet", "\u25e6"),
    ("black circle", "\u25cf"),
    ("black diamond", "\u25c6"),
    ("triangular bullet", "\u2023"),
    ("black square", "\u25a0"),
    ("replacement character", "\ufffd"),
)


def validate_payload(payload: Any) -> list[dict[str, Any]]:
    """Check that the JSON has the page structure produced by extract.py."""
    if not isinstance(payload, dict) or not isinstance(payload.get("pages"), list):
        raise ValueError("JSON must contain a 'pages' list.")

    for index, page in enumerate(payload["pages"], start=1):
        if not isinstance(page, dict):
            raise ValueError(f"Page entry {index} must be an object.")
        if not isinstance(page.get("page_number"), int):
            raise ValueError(f"Page entry {index} has no integer page_number.")
        if not isinstance(page.get("text"), str):
            raise ValueError(f"Page {page['page_number']} has no text string.")

    return payload["pages"]


def make_snippet(text: str, anchor: int = 0) -> str:
    """Return a short escaped excerpt, marking original line breaks as \\n."""
    start = max(0, anchor - 70)
    end = min(len(text), anchor + 130)
    excerpt = text[start:end]
    excerpt = excerpt.replace("\r\n", "\n").replace("\r", "\n")
    excerpt = excerpt.replace("\n", "\\n")
    if len(excerpt) > MAX_SNIPPET_LENGTH:
        excerpt = excerpt[: MAX_SNIPPET_LENGTH - 3].rstrip() + "..."
    return excerpt


def code_snippet(text: str, anchor: int = 0) -> str:
    excerpt = make_snippet(text, anchor).replace("`", "\\`")
    return f"`{excerpt}`"


def page_numbers(numbers: list[int]) -> str:
    return ", ".join(str(number) for number in numbers)


def lines_with_context(text: str, line_index: int) -> str:
    lines = text.splitlines()
    start = max(0, line_index - 1)
    end = min(len(lines), line_index + 2)
    return "\n".join(lines[start:end])


def build_report(payload: dict[str, Any], pages: list[dict[str, Any]]) -> str:
    total_pages = len(pages)
    document_name = payload.get("document_name", "unknown document")
    threshold = payload.get("minimum_text_characters", "not recorded")
    report = [
        f"# Extraction analysis: {document_name}",
        "",
        f"Pages analyzed: {total_pages}.",
        "Snippets are copied from the JSON; `\\n` marks a line break. "
        "Each snippet is limited to about 200 characters.",
        "",
        "## Low-text pages",
        "",
    ]

    low_text_pages = [page for page in pages if page.get("low_text") is True]
    if low_text_pages:
        report.append(
            f"The JSON flags {len(low_text_pages)} page(s); "
            f"the recorded threshold is {threshold} non-whitespace characters."
        )
        for page in low_text_pages:
            text = page["text"]
            count = page.get(
                "non_whitespace_characters",
                sum(not character.isspace() for character in text),
            )
            sample = code_snippet(text) if text else "*(no extracted text)*"
            report.append(
                f"- Page {page['page_number']} ({count} non-whitespace "
                f"characters): {sample}"
            )
    else:
        report.append("No pages are flagged low-text in the JSON.")

    report.extend(["", "## Odd characters", ""])
    report.append(
        "Counts are occurrences in extracted text. Presence alone does not "
        "mean the character is an extraction error."
    )
    for label, character in SPECIAL_CHARACTERS:
        occurrences = []
        for page in pages:
            count = page["text"].count(character)
            if count:
                occurrences.append((page, count))

        codepoint = f"U+{ord(character):04X}"
        character_name = unicodedata.name(character, "UNKNOWN")
        total = sum(count for _, count in occurrences)
        if not occurrences:
            report.append(f"- {label} ({codepoint} {character_name}): 0.")
            continue

        numbers = [page["page_number"] for page, _ in occurrences]
        first_page = occurrences[0][0]
        anchor = first_page["text"].find(character)
        report.append(
            f"- {label} ({codepoint} {character_name}): {total} "
            f"occurrence(s), on page(s) {page_numbers(numbers)}. "
            f"Example, page {first_page['page_number']}: "
            f"{code_snippet(first_page['text'], anchor)}"
        )

    report.extend(["", "## Page-length outliers", ""])
    lengths = [(len(page["text"]), page["page_number"], page["text"]) for page in pages]
    if lengths:
        shortest_length = min(length for length, _, _ in lengths)
        longest_length = max(length for length, _, _ in lengths)
        shortest = [item for item in lengths if item[0] == shortest_length]
        longest = [item for item in lengths if item[0] == longest_length]

        report.append(
            "Lengths count extracted Python characters, including whitespace; "
            "these are the exact minimum and maximum, not a statistical outlier test."
        )
        for label, items in (("Shortest", shortest), ("Longest", longest)):
            for length, number, text in items:
                sample = code_snippet(text) if text else "*(no extracted text)*"
                report.append(
                    f"- {label}: page {number}, {length} characters. "
                    f"Example: {sample}"
                )
    else:
        report.append("No pages were available to measure.")

    report.extend(
        [
            "",
            "## Needs human verification against the PDF",
            "",
            "The following are candidates based on text-only heuristics. "
            "The JSON cannot establish visual layout, intended hyphens, or "
            "whether low text is caused by a scan.",
            "",
            "### Possible scanned pages",
            "",
        ]
    )
    if low_text_pages:
        report.append(
            "The low-text flags are confirmed in the JSON, but these pages "
            "are not confirmed to be scanned: "
            f"{page_numbers([page['page_number'] for page in low_text_pages])}."
        )
    else:
        report.append("No low-text pages were flagged.")

    report.extend(["", "### Repeated headers or footers", ""])
    repeated_lines: dict[str, set[int]] = defaultdict(set)
    for page in pages:
        for line in set(
            line.strip()
            for line in page["text"].splitlines()
            if len(line.strip()) >= 3
        ):
            repeated_lines[line].add(page["page_number"])

    common_lines = [
        (line, sorted(numbers))
        for line, numbers in repeated_lines.items()
        if len(numbers) > total_pages * 0.20
    ]
    common_lines.sort(key=lambda item: (-len(item[1]), item[0].casefold()))
    if common_lines:
        report.append(
            "Exact non-empty lines occurring on more than 20% of pages "
            "(counted once per page):"
        )
        for line, numbers in common_lines:
            report.append(
                f"- {len(numbers)}/{total_pages} pages: {code_snippet(line)} "
                f"Pages: {page_numbers(numbers)}."
            )
        report.append(
            "The repeated-line counts are confirmed by the JSON; whether "
            "these lines are running headers/footers needs visual review."
        )
    else:
        report.append("No exact lines exceeded the 20% page-frequency threshold.")

    report.extend(["", "### Table-like or jumbled content", ""])
    table_candidates = []
    for page in pages:
        text = page["text"]
        lines = text.splitlines()
        nonempty = [(index, line.strip()) for index, line in enumerate(lines) if line.strip()]
        short_lines = [
            (index, line)
            for index, line in nonempty
            if len(line) <= SHORT_LINE_MAX_LENGTH
        ]
        numeric_lines = [
            (index, line)
            for index, line in nonempty
            if NUMERIC_LINE_PATTERN.fullmatch(line)
        ]
        if (
            len(short_lines) >= MANY_SHORT_LINES
            or len(numeric_lines) >= MANY_NUMERIC_LINES
        ):
            table_candidates.append(
                (page, lines, short_lines, numeric_lines)
            )

    if table_candidates:
        report.append(
            "Heuristic: at least 15 non-empty lines of 20 characters or fewer, "
            "or at least 5 numeric/currency/percentage-only lines."
        )
        for page, lines, short_lines, numeric_lines in table_candidates:
            reasons = []
            if len(short_lines) >= MANY_SHORT_LINES:
                reasons.append(f"{len(short_lines)} short lines")
            if len(numeric_lines) >= MANY_NUMERIC_LINES:
                reasons.append(f"{len(numeric_lines)} numeric-like lines")

            examples = numeric_lines or short_lines
            example_index, example_line = examples[0]
            if example_line == str(page["page_number"]) and len(examples) > 1:
                example_index, example_line = examples[1]
            context = lines_with_context(page["text"], example_index)
            report.append(
                f"- Page {page['page_number']} ({', '.join(reasons)}). "
                f"Example: {code_snippet(context)}"
            )
        report.append(
            "These signals can also come from indexes, headings, contact lists, "
            "or legitimate tables; they are not confirmed extraction defects."
        )
    else:
        report.append("No pages met the line-count heuristics.")

    report.extend(["", "### Hyphenation and line-break damage", ""])
    hyphen_candidates = []
    for page in pages:
        for match in HYPHENATED_LINE_BREAK_PATTERN.finditer(page["text"]):
            hyphen_candidates.append((page, match.start(), match.group(0)))

    if hyphen_candidates:
        report.append(
            "Candidate words with a hyphen immediately before a line break "
            "and letters on the next line:"
        )
        for page, anchor, _ in hyphen_candidates:
            report.append(
                f"- Page {page['page_number']}: "
                f"{code_snippet(page['text'], anchor)}"
            )
        report.append(
            "These may be line-wrap splits or intentional hyphenated terms; "
            "the PDF is needed to tell."
        )
    else:
        report.append("No hyphen-before-line-break candidates were found.")

    report.extend(["", "### Possible reading-order problems", ""])
    reading_order_candidates = []
    for page in pages:
        lines = page["text"].splitlines()
        headings = [
            (index, line.strip())
            for index, line in enumerate(lines)
            if re.fullmatch(r"[A-Z]", line.strip())
        ]
        sequence = [letter for _, letter in headings]
        if len(sequence) < 3:
            continue

        inversion = next(
            (
                index
                for index in range(1, len(sequence))
                if sequence[index] < sequence[index - 1]
            ),
            None,
        )
        if inversion is not None:
            reading_order_candidates.append((page, lines, headings, inversion))

    if reading_order_candidates:
        report.append(
            "Heuristic: pages with at least three standalone capital-letter "
            "labels that move backward alphabetically, which can indicate "
            "interleaved columns."
        )
        for page, lines, headings, inversion in reading_order_candidates:
            letters = [letter for _, letter in headings]
            line_index = headings[inversion][0]
            context = lines[max(0, line_index - 1) : line_index + 3]
            context_text = "\n".join(context)
            report.append(
                f"- Page {page['page_number']} (labels "
                f"{' -> '.join(letters)}). "
                f"Example: {code_snippet(context_text)}"
            )
        report.append(
            "This text-only clue does not prove a reading-order error or "
            "identify all sidebars; compare these pages with the PDF."
        )
    else:
        report.append("No out-of-order standalone-letter clues were found.")

    return "\n".join(report) + "\n"


def print_report(report: str) -> None:
    encoding = sys.stdout.encoding or "utf-8"
    printable_report = report.encode(
        encoding, errors="backslashreplace"
    ).decode(encoding)
    sys.stdout.write(printable_report)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analyze extracted PDF text and write a Markdown report."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_JSON_PATH,
        help="Extraction JSON file to analyze.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_NOTES_PATH,
        help="Markdown report path (default: notes.md in the project root).",
    )
    args = parser.parse_args(argv)

    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        pages = validate_payload(payload)
        report = build_report(payload, pages)
        args.output.write_text(report, encoding="utf-8")
    except (OSError, ValueError) as error:
        print(f"Could not analyze extraction JSON: {error}", file=sys.stderr)
        return 1

    print_report(report)
    print(f"\nWrote report to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
