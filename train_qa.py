"""Train SmartLoop's lightweight reviewed-answer retrieval model.

Input JSONL records: {"prompt": "...", "ideal_answer": "...", "source": "..."}
Only use reviewed, permitted educational content. This is retrieval, not LLM fine-tuning.
"""
import argparse
import json
import random
from pathlib import Path
from local_ai import train_qa_retrieval


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/qa_examples.jsonl")
    parser.add_argument("--output", default="data/models/qa_retrieval.json")
    parser.add_argument("--validation-ratio", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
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
        if not isinstance(item, dict) or not item.get("prompt") or not item.get("ideal_answer"):
            raise SystemExit(f"Line {line_no} needs prompt and ideal_answer strings.")
        if not isinstance(item["prompt"], str) or not isinstance(item["ideal_answer"], str):
            raise SystemExit(f"Line {line_no}: prompt and ideal_answer must be strings.")
        records.append(item)
    if len(records) < 10:
        raise SystemExit("Add at least 10 reviewed examples to allow a train/validation split.")
    random.Random(args.seed).shuffle(records)
    holdout_count = max(2, round(len(records) * args.validation_ratio))
    train_records = records[holdout_count:]
    validation = records[:holdout_count]
    stats = train_qa_retrieval(train_records, args.output)
    print(f"Training examples: {len(train_records)}")
    print(f"Validation examples held out: {len(validation)}")
    print(f"Model saved: {args.output}")
    print(f"Features: {stats['features']}")
    print("Next: run python evaluate_qa.py --input " + args.input)
    print("Do not interpret this retrieval model as a generative language model.")


if __name__ == "__main__":
    main()
