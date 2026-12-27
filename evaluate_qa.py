"""Evaluate held-out prompts for SmartLoop's local reviewed-answer retriever."""
import argparse
import json
import random
import tempfile
from pathlib import Path
from local_ai import train_qa_retrieval, answer_from_qa_model


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/qa_examples.jsonl")
    parser.add_argument("--validation-ratio", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--threshold", type=float, default=0.28)
    args = parser.parse_args()
    records = [json.loads(line) for line in Path(args.input).read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(records) < 10:
        raise SystemExit("Need at least 10 examples for a meaningful held-out smoke evaluation.")
    random.Random(args.seed).shuffle(records)
    n = max(2, round(len(records) * args.validation_ratio))
    validation, training = records[:n], records[n:]
    with tempfile.TemporaryDirectory() as folder:
        model_path = str(Path(folder) / "qa_model.json")
        train_qa_retrieval(training, model_path)
        answered = exact = 0
        for item in validation:
            result = answer_from_qa_model(item["prompt"], model_path, threshold=args.threshold)
            if result:
                answered += 1
                if item["ideal_answer"].strip() in result:
                    exact += 1
        coverage = answered / len(validation)
        precision = exact / answered if answered else 0.0
        print(f"Validation prompts: {len(validation)}")
        print(f"Answered: {answered} ({coverage:.1%} coverage)")
        print(f"Exact stored-answer matches: {exact}")
        print(f"Exact match among answered: {precision:.1%}")
        print("These metrics test retrieval of stored answers, not factual quality or generative ability.")
        print("Review false matches and abstentions manually before deploying a trained dataset.")


if __name__ == "__main__":
    main()
