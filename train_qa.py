"""Train SmartLoop's concept-aware reviewed-answer retrieval model.

Input JSONL records need prompt, ideal_answer, and a stable concept_id.
This is retrieval, not LLM fine-tuning or generative training.
"""
import argparse
import json
from pathlib import Path
from local_ai import train_qa_retrieval


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/qa_examples.jsonl")
    parser.add_argument("--output", default="data/models/qa_retrieval.json")
    args = parser.parse_args()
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
        if not isinstance(item, dict):
            raise SystemExit(f"Line {line_no} must contain a JSON object.")
        for field in ("prompt", "ideal_answer", "concept_id"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise SystemExit(f"Line {line_no} needs a non-empty string '{field}'.")
        records.append(item)

    if len(records) < 10:
        raise SystemExit("Add at least 10 reviewed examples before training.")
    stats = train_qa_retrieval(records, args.output)
    print("Training complete: concept-aware retrieval")
    print(f"Training prompts: {stats['training_examples']}")
    print(f"Unique concepts: {stats['concepts']}")
    print(f"Features: {stats['features']}")
    print(f"Model saved: {args.output}")
    print("Next: run python evaluate_qa.py --input " + args.input)
    print("This model retrieves reviewed answers; it does not generate new facts.")


if __name__ == "__main__":
    main()
