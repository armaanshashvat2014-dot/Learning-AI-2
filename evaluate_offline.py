"""Quick offline retrieval evaluation. Run: python evaluate_offline.py"""
from local_ai import answer_from_chunks

samples = [
    {"question": "What is photosynthesis?", "expected": "photosynthesis",
     "chunks": [{"text": "Photosynthesis is the process by which green plants use light energy to make glucose from carbon dioxide and water.", "page": 12, "book": "Science"}]},
    {"question": "Explain magnetic north", "expected": "magnetic",
     "chunks": [{"text": "A compass needle aligns with the Earth's magnetic field and points towards magnetic north.", "page": 44, "book": "Physics"}]},
    {"question": "What is the French Revolution?", "expected": None,
     "chunks": [{"text": "Fractions can be added by finding a common denominator before combining numerators.", "page": 8, "book": "Maths"}]},
]
passed = 0
for item in samples:
    answer = answer_from_chunks(item["question"], item["chunks"])
    ok = (answer is not None) if item["expected"] else (answer is None)
    passed += int(ok)
    print(("PASS" if ok else "FAIL"), "-", item["question"])
print(f"\n{passed}/{len(samples)} checks passed")
raise SystemExit(0 if passed == len(samples) else 1)
