"""Grounded offline tutor helpers for SmartLoop.

The runtime fallback is extractive: it only answers from relevant indexed textbook
chunks, and says when the local corpus does not contain enough evidence. The tiny
n-gram trainer is an educational next-token training experiment, not a chat LLM.
"""
import json
import math
import os
import re
from collections import Counter, defaultdict


_STOP = set("""
a an the is are was were be been being to of in on for from by with and or but
what which who whom when where why how explain describe define tell me please
could would can you give make show help teach learn about this that these those
""".split())


def _terms(text):
    return [w for w in re.findall(r"[a-z0-9]+", str(text or "").lower())
            if len(w) > 2 and w not in _STOP]


def answer_from_chunks(question, chunks, limit=4):
    """Return a concise evidence-led answer or None when evidence is weak."""
    q_terms = set(_terms(question))
    if not q_terms or not chunks:
        return None
    scored = []
    for chunk in chunks:
        body = str(chunk.get("text", "")).strip()
        terms = set(_terms(body))
        overlap = q_terms & terms
        if not body or not overlap:
            continue
        # IDF-like weighting rewards specific terms over common terms.
        score = sum(1.0 + math.log1p(len(q_terms) / max(1, len(overlap)))
                    for _ in overlap)
        score += min(len(overlap), 5) * 0.15
        scored.append((score, chunk, overlap))
    if not scored:
        return None
    scored.sort(key=lambda item: item[0], reverse=True)
    best = scored[:limit]
    union = set().union(*(item[2] for item in best))
    required = 1 if len(q_terms) == 1 else min(2, len(q_terms))
    if len(union) < required:
        return None

    # Split source excerpts into readable sentences and rank by query overlap.
    candidates = []
    for score, chunk, _ in best:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", str(chunk.get("text", ""))):
            sentence = re.sub(r"\s+", " ", sentence).strip()
            if len(sentence) < 35 or len(sentence) > 550:
                continue
            st = set(_terms(sentence))
            overlap = q_terms & st
            if overlap:
                candidates.append((len(overlap) / max(1, len(st)) ** 0.35, sentence,
                                   chunk.get("page"), chunk.get("book") or os.path.basename(str(chunk.get("file", "textbook")))))
    candidates.sort(key=lambda x: x[0], reverse=True)
    chosen, seen = [], set()
    for _, sentence, page, book in candidates:
        key = sentence.lower()
        if key in seen:
            continue
        seen.add(key)
        chosen.append((sentence, page, book))
        if len(chosen) >= 5:
            break
    if not chosen:
        return None
    lines = ["### From your indexed textbook 📚", "",
             "I’m in offline mode, so I’m using the relevant textbook passages rather than inventing an answer.", ""]
    lines.extend("- " + sentence for sentence, _, _ in chosen)
    sources = []
    for _, page, book in chosen:
        label = str(book or "Textbook")
        if page:
            label += f", page {page}"
        if label not in sources:
            sources.append(label)
    lines.extend(["", "**Sources:** " + "; ".join(sources),
                  "", "*This is an extractive offline answer. Ask again when an AI provider is available for a fuller explanation.*"])
    return "\n".join(lines)


def clean_training_text(text):
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", str(text), flags=re.I | re.S)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def train_bigram(texts, output_path, min_count=2):
    """Train a compact next-token bigram model and save its counts as JSON."""
    counts = defaultdict(Counter)
    vocabulary = Counter()
    for text in texts:
        tokens = re.findall(r"[a-zA-Z0-9']+|[.,!?;:]", clean_training_text(text).lower())
        if len(tokens) < 2:
            continue
        vocabulary.update(tokens)
        for left, right in zip(tokens, tokens[1:]):
            counts[left][right] += 1
    filtered = {
        left: {right: count for right, count in followers.items() if count >= min_count}
        for left, followers in counts.items()
    }
    filtered = {left: values for left, values in filtered.items() if values}
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump({"format": "smartloop-bigram-v1", "vocabulary_size": len(vocabulary),
                   "transitions": filtered}, handle, ensure_ascii=False)
    return {"vocabulary_size": len(vocabulary), "contexts": len(filtered),
            "transitions": sum(len(v) for v in filtered.values())}


def _features(text):
    tokens = _terms(text)
    features = Counter(tokens)
    features.update(a + "_" + b for a, b in zip(tokens, tokens[1:]))
    return features


def train_qa_retrieval(records, output_path):
    """Build a concept-aware TF-IDF retriever from reviewed examples.

    Prompts are grouped by concept_id. Each concept gets one pooled profile,
    so repeated paraphrases do not dominate scoring as separate documents.
    """
    grouped = defaultdict(list)
    for item in records:
        prompt = clean_training_text(item.get("prompt", ""))
        answer = str(item.get("ideal_answer", "")).strip()
        concept_id = str(item.get("concept_id", "")).strip()
        if len(prompt) >= 8 and len(answer) >= 30 and concept_id:
            grouped[concept_id].append({
                "prompt": prompt,
                "ideal_answer": answer,
                "source": str(item.get("source", "Reviewed learning examples"))[:120],
                "subject": str(item.get("subject", ""))[:80],
            })
    if len(grouped) < 5:
        raise ValueError("Add at least 5 reviewed concepts with concept_id values.")

    concept_docs = []
    document_frequency = Counter()
    for concept_id, examples in grouped.items():
        # Pool all question wording for a concept into a single profile.
        pooled = Counter()
        for example in examples:
            pooled.update(_features(example["prompt"]))
        document_frequency.update(pooled.keys())
        # All examples for one concept should share one reviewed answer.
        answer_counts = Counter(example["ideal_answer"] for example in examples)
        answer = answer_counts.most_common(1)[0][0]
        source = next((e["source"] for e in examples if e["source"]), "Reviewed learning examples")
        subject = next((e["subject"] for e in examples if e["subject"]), "")
        concept_docs.append({
            "concept_id": concept_id,
            "profile": dict(pooled),
            "ideal_answer": answer,
            "source": source,
            "subject": subject,
            "example_count": len(examples),
        })

    total = len(concept_docs)
    idf = {term: round(math.log((1 + total) / (1 + count)) + 1, 6)
           for term, count in document_frequency.items()}
    model = {
        "format": "smartloop-concept-qa-v2",
        "concepts": concept_docs,
        "idf": idf,
        "training_concepts": total,
        "training_examples": sum(len(v) for v in grouped.values()),
        "notice": "Concept-aware retrieval: returns reviewed answers; it does not generate new facts."
    }
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(model, handle, ensure_ascii=False)
    return {"training_examples": model["training_examples"],
            "concepts": total, "features": len(idf)}


def answer_from_qa_model(question, model_path="data/models/qa_retrieval.json",
                         threshold=0.34, min_margin=0.06):
    """Return a reviewed concept answer only when the best concept is a clear match."""
    if not os.path.isfile(model_path):
        return None
    try:
        with open(model_path, "r", encoding="utf-8") as handle:
            model = json.load(handle)
        if model.get("format") != "smartloop-concept-qa-v2":
            return None
        idf = model.get("idf", {})
        query = _features(question)
        if not query:
            return None
        qvec = {term: count * idf.get(term, 1.0) for term, count in query.items()}
        qnorm = math.sqrt(sum(value * value for value in qvec.values())) or 1.0
        ranked = []
        for concept in model.get("concepts", []):
            profile = concept.get("profile", {})
            dvec = {term: count * idf.get(term, 1.0) for term, count in profile.items()}
            dnorm = math.sqrt(sum(value * value for value in dvec.values())) or 1.0
            cosine = sum(value * dvec.get(term, 0.0) for term, value in qvec.items()) / (qnorm * dnorm)
            # A small query-coverage term rewards concepts matching the actual question.
            matched = sum(1 for term in query if term in profile)
            coverage = matched / max(1, len(query))
            score = 0.85 * cosine + 0.15 * coverage
            ranked.append((score, concept))
        ranked.sort(key=lambda pair: pair[0], reverse=True)
        if not ranked or ranked[0][0] < threshold:
            return None
        if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < min_margin:
            return None
        concept = ranked[0][1]
        subject = ("**Subject:** " + concept["subject"] + "\\n\\n") if concept.get("subject") else ""
        return ("### From SmartLoop's reviewed offline knowledge 📘\\n\\n"
                + subject + concept["ideal_answer"] + "\\n\\n"
                + "**Reference concept:** " + concept["concept_id"] + "\\n"
                + "**Source:** " + concept.get("source", "Reviewed learning examples")
                + "\\n\\n*Offline concept retrieval: this is a stored reviewed answer, not newly generated text.*")
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None
