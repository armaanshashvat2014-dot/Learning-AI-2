"""Evaluate SmartLoop retrieval on concepts completely held out from training.

All paraphrases sharing a concept_id are kept in the same split, preventing
near-duplicate question phrasings from leaking across train and validation.
"""
import argparse
import json
import random
import tempfile
from collections import defaultdict
from pathlib import Path

from local_ai import train_qa_retrieval, answer_from_qa_model


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/qa_examples.jsonl")
    parser.add_argument("--validation-ratio", type=float, default=0.2,
                        help="Fraction of unique concepts held out (0.1 to 0.4).")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--threshold", type=float, default=0.34)
    args = parser.parse_args()

    if not 0.1 <= args.validation_ratio <= 0.4:
        raise SystemExit("--validation-ratio must be between 0.1 and 0.4")

    path = Path(args.input)
    if not path.is_file():
        raise SystemExit(f"Dataset not found: {path}")

    records = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"Invalid JSON on line {line_no}: {exc}")
        if not isinstance(item, dict) or not isinstance(item.get("prompt"), str) or not isinstance(item.get("ideal_answer"), str):
            raise SystemExit(f"Line {line_no} needs string prompt and ideal_answer fields.")
        concept_id = item.get("concept_id")
        if not isinstance(concept_id, str) or not concept_id.strip():
            raise SystemExit(
                f"Line {line_no} has no concept_id. Add a stable concept_id to every "
                "record so related paraphrases cannot leak between splits."
            )
        records.append(item)

    groups = defaultdict(list)
    for item in records:
        groups[item["concept_id"]].append(item)

    concept_ids = list(groups)
    if len(concept_ids) < 5:
        raise SystemExit("Need at least 5 unique concepts for concept-separated evaluation.")

    random.Random(args.seed).shuffle(concept_ids)
    holdout_count = max(1, round(len(concept_ids) * args.validation_ratio))
    validation_ids = set(concept_ids[:holdout_count])
    validation = [item for item in records if item["concept_id"] in validation_ids]
    training = [item for item in records if item["concept_id"] not in validation_ids]

    with tempfile.TemporaryDirectory() as folder:
        model_path = str(Path(folder) / "qa_model.json")
        stats = train_qa_retrieval(training, model_path)
        answered = exact = 0
        for item in validation:
            result = answer_from_qa_model(
                item["prompt"], model_path, threshold=args.threshold
            )
            if result:
                answered += 1
                if item["ideal_answer"].strip() in result:
                    exact += 1

    coverage = answered / len(validation) if validation else 0.0
    precision = exact / answered if answered else 0.0
    print("Evaluation: concept-separated holdout")
    print(f"Unique concepts: {len(concept_ids)}")
    print(f"Training concepts: {len(concept_ids) - holdout_count}")
    print(f"Validation concepts (never seen in training): {holdout_count}")
    print(f"Training prompts: {len(training)}")
    print(f"Validation prompts: {len(validation)}")
    print(f"Training model features: {stats['features']}")
    print(f"Answered: {answered} ({coverage:.1%} coverage)")
    print(f"Exact stored-answer matches: {exact}")
    print(f"Exact match among answered: {precision:.1%}")
    print("All paraphrases of each concept stay in one split; no concept overlap.")
    print("These metrics test retrieval of stored answers, not factual quality or generative ability.")
    print("Review false matches and abstentions manually before deploying a trained dataset.")


if __name__ == "__main__":
    main()
