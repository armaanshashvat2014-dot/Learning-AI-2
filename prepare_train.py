"""Prepare a small, local next-token training corpus from permitted files.

Usage:
  python prepare_train.py --input data/raw --output data/processed/corpus.txt
  python prepare_train.py --input data/raw --output data/processed/corpus.txt --train
"""
import argparse
import os
import re
from pathlib import Path

from local_ai import clean_training_text, train_bigram


def read_file(path):
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md", ".csv"}:
        return path.read_text(encoding="utf-8", errors="ignore")
    if suffix == ".pdf":
        try:
            import fitz
            doc = fitz.open(path)
            text = "\n".join(page.get_text("text") for page in doc)
            doc.close()
            return text
        except Exception as exc:
            print(f"Skipping {path}: {exc}")
    return ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/raw")
    parser.add_argument("--output", default="data/processed/corpus.txt")
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--model", default="data/models/bigram.json")
    args = parser.parse_args()
    root = Path(args.input)
    if not root.exists():
        raise SystemExit(f"Input folder does not exist: {root}. Add permitted TXT, MD, CSV or PDF files.")
    seen, documents = set(), []
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".txt", ".md", ".csv", ".pdf"}:
            continue
        text = clean_training_text(read_file(path))
        if len(text) < 200:
            continue
        # Deduplicate normalized paragraphs to reduce repeated boilerplate.
        paragraphs = []
        for para in re.split(r"(?<=[.!?])\s+|\n+", text):
            para = para.strip()
            key = re.sub(r"\W+", " ", para.lower()).strip()
            if len(key) >= 35 and key not in seen:
                seen.add(key)
                paragraphs.append(para)
        if paragraphs:
            documents.append("\n".join(paragraphs))
    if not documents:
        raise SystemExit("No usable text found. Put licensed/owned textbook text files or PDFs in data/raw.")
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text("\n\n".join(documents), encoding="utf-8")
    print(f"Prepared {len(documents)} documents/segments -> {args.output}")
    if args.train:
        stats = train_bigram(documents, args.model)
        print(f"Trained experimental next-token bigram model: {stats} -> {args.model}")


if __name__ == "__main__":
    main()
