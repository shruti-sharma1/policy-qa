"""Evaluate page-level retrieval using labeled questions."""

import argparse
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from search import (
    DEFAULT_EMBEDDINGS_PATH,
    MODEL_NAME,
    RESULT_LIMIT,
    load_embeddings,
    search,
)
from validate_questions import (
    DEFAULT_EXTRACTED_PATH,
    DEFAULT_QUESTIONS_PATH,
    load_questions,
    validate_gold_data,
)


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = PROJECT_ROOT / "evals" / "results"
TOP_K = RESULT_LIMIT


def matched_gold_pages(
    result: dict[str, Any], gold_pages: list[int]
) -> list[int]:
    return [
        page
        for page in gold_pages
        if result["page_start"] <= page <= result["page_end"]
    ]


def evaluate_questions(
    questions: list[dict[str, Any]],
    records: list[dict[str, Any]],
    model: Any,
) -> list[dict[str, Any]]:
    question_results = []
    for question in questions:
        retrieved = search(question["question"], records, model)
        if len(retrieved) > TOP_K:
            raise RuntimeError(
                f"Search returned {len(retrieved)} results; expected at most "
                f"{TOP_K}."
            )

        retrieved_details = []
        for rank, (score, record) in enumerate(retrieved, start=1):
            matched_pages = matched_gold_pages(record, question["gold_pages"])
            retrieved_details.append(
                {
                    "rank": rank,
                    "chunk_id": record["chunk_id"],
                    "page_start": record["page_start"],
                    "page_end": record["page_end"],
                    "similarity": round(score, 6),
                    "is_relevant": bool(matched_pages),
                    "matched_gold_pages": matched_pages,
                }
            )

        relevant_ranks = [
            item["rank"]
            for item in retrieved_details
            if item["is_relevant"]
        ]
        question_results.append(
            {
                "question_id": question["question_id"],
                "question": question["question"],
                "question_type": question["question_type"],
                "split": question["split"],
                "gold_pages": question["gold_pages"],
                "evidence_quotes": question["evidence_quotes"],
                "first_relevant_rank": (
                    relevant_ranks[0] if relevant_ranks else None
                ),
                "relevant_ranks": relevant_ranks,
                "top5_chunk_ids": [
                    item["chunk_id"] for item in retrieved_details
                ],
                "top5_pages": [
                    item["page_start"] for item in retrieved_details
                ],
                "top5_page_ranges": [
                    {
                        "page_start": item["page_start"],
                        "page_end": item["page_end"],
                    }
                    for item in retrieved_details
                ],
                "retrieved": retrieved_details,
            }
        )
    return question_results


def calculate_metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    if not results:
        raise ValueError("Cannot calculate metrics for an empty result set.")

    question_count = len(results)
    metrics = {"question_count": question_count}
    for cutoff in (1, 3, 5):
        hits = sum(
            result["first_relevant_rank"] is not None
            and result["first_relevant_rank"] <= cutoff
            for result in results
        )
        metrics[f"recall_at_{cutoff}"] = round(hits / question_count, 6)

    reciprocal_ranks = [
        1 / result["first_relevant_rank"]
        if result["first_relevant_rank"] is not None
        else 0
        for result in results
    ]
    metrics["mrr"] = round(sum(reciprocal_ranks) / question_count, 6)
    return metrics


def grouped_metrics(
    results: list[dict[str, Any]], group_field: str
) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for result in results:
        groups.setdefault(result[group_field], []).append(result)
    return {
        group: calculate_metrics(group_results)
        for group, group_results in sorted(groups.items())
    }


def make_run_name(timestamp: datetime, requested_name: str | None) -> str:
    if requested_name is not None:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", requested_name):
            raise ValueError(
                "Run name may contain only letters, numbers, underscores, "
                "and hyphens, and must start with a letter or number."
            )
        return requested_name
    return f"retrieval-eval-{timestamp.strftime('%Y%m%dT%H%M%SZ')}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate top-five retrieval against gold pages."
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
        help="Extracted document JSON used to validate gold pages and quotes.",
    )
    parser.add_argument(
        "--embeddings",
        type=Path,
        default=DEFAULT_EMBEDDINGS_PATH,
        help="Existing embedding JSONL file; it is read only.",
    )
    parser.add_argument(
        "--run-name",
        help="Optional output name without a file extension.",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=RESULTS_DIR,
        help="Output folder (default: evals/results).",
    )
    args = parser.parse_args(argv)

    timestamp = datetime.now(timezone.utc)
    try:
        run_name = make_run_name(timestamp, args.run_name)
    except ValueError as error:
        parser.error(str(error))
    output_path = args.results_dir / f"{run_name}.json"
    if output_path.exists():
        LOGGER.error("Results file already exists; refusing to overwrite: %s", output_path)
        return 1

    try:
        questions = load_questions(args.questions)
        gold_errors = validate_gold_data(questions, args.extracted)
        if gold_errors:
            raise ValueError("Invalid gold data:\n- " + "\n- ".join(gold_errors))
        records = load_embeddings(args.embeddings)
    except (OSError, ValueError) as error:
        LOGGER.error("Could not prepare evaluation: %s", error)
        return 1

    try:
        from fastembed import TextEmbedding

        model = TextEmbedding(model_name=MODEL_NAME, local_files_only=True)
        question_results = evaluate_questions(questions, records, model)
    except ImportError as error:
        LOGGER.error("FastEmbed is unavailable in this Python environment: %s", error)
        return 1
    except (OSError, RuntimeError, ValueError) as error:
        LOGGER.error("Retrieval evaluation failed: %s", error)
        return 1

    metrics = {
        "overall": calculate_metrics(question_results),
        "by_question_type": grouped_metrics(question_results, "question_type"),
        "by_split": grouped_metrics(question_results, "split"),
    }
    run_timestamp = timestamp.isoformat(timespec="seconds").replace("+00:00", "Z")
    output = {
        "run_configuration": {
            "run_name": run_name,
            "run_timestamp_utc": run_timestamp,
            "questions_file": str(args.questions.resolve()),
            "extracted_file": str(args.extracted.resolve()),
            "embedding_model": MODEL_NAME,
            "embedding_file": str(args.embeddings.resolve()),
            "retrieval_method": "cosine similarity via src/search.py::search",
            "top_k": TOP_K,
            "relevance_rule": (
                "A retrieved chunk is relevant when its inclusive page range "
                "contains any gold page."
            ),
            "metric_definition": (
                "Recall@k is the fraction of questions with at least one "
                "relevant result in the top k; MRR averages the reciprocal "
                "rank of the first relevant result, using zero when there is "
                "no hit."
            ),
            "model_loading": "FastEmbed local_files_only=True",
        },
        "metrics": metrics,
        "results": question_results,
    }

    try:
        args.results_dir.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(output, ensure_ascii=False, allow_nan=False, indent=2)
            + "\n",
            encoding="utf-8",
        )
    except OSError as error:
        LOGGER.error("Could not write evaluation results: %s", error)
        return 1

    print(f"Evaluation completed for {len(questions)} question(s).")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"Results written to: {output_path}")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    raise SystemExit(main())
