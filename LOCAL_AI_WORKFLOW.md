# SmartLoop local AI workflow

This repository includes a small, API-optional learning pipeline. It teaches parts of model development at a small scale; it does **not** reproduce the compute or capabilities of a modern large language model.

## What works without API keys

- The Streamlit app can start without OpenAI, Gemini, or the custom API key.
- Existing provider integrations remain in place and are used when configured.
- When provider-backed answering is unavailable, SmartLoop can try a grounded, extractive answer from indexed textbook chunks.
- If local material does not support an answer, SmartLoop says so instead of pretending it knows.

The offline answer is retrieval/extraction, not generative reasoning. Image and video understanding still depend on existing vision-capable providers.

## Small-scale data preparation

Use only material you own, have permission to use, or that has a license allowing this use. Do not collect private student conversations or personal information as training data.

1. Put source files (.txt, .md, .csv, and supported PDFs) under data/raw/.
2. Prepare a cleaned, deduplicated corpus:

   python prepare_train.py --input data/raw --output data/processed/corpus.txt

3. Optionally run the educational bigram experiment:

   python prepare_train.py --input data/raw --output data/processed/corpus.txt --train

This writes a compact count-based next-token model to data/models/bigram.json. It demonstrates next-token learning, but is not a useful chat assistant and is not connected to SmartLoop's response path.

## Evaluation

Run: python evaluate_offline.py

The checks cover a few textbook retrieval cases and a query that should not be answered from unrelated material. These are smoke tests, not comprehensive quality or safety evaluation. Add tests for each subject, grade level, ambiguous wording, unsupported questions, and source/page attribution before using a larger corpus.

## Post-training data design (future extension)

For a future supervised fine-tuning or preference-learning experiment, keep curated examples in a separate JSONL file. A supervised record can use:

{"prompt":"Explain evaporation for Grade 8.","ideal_answer":"Evaporation is the change of a liquid into a gas at its surface..."}

A preference record can use:

{"prompt":"Explain evaporation for Grade 8.","chosen":"A clear, accurate explanation...","rejected":"An answer containing a factual error..."}

Have a qualified reviewer check correctness, age appropriateness, citations, and privacy before adding examples. Keep train, validation, and test sets separate. No fine-tuning runtime is currently included; these schemas are preparation formats only.

## Practical development stages

1. Prepare data: collect permitted sources, clean text, remove duplicates.
2. Pretraining experiment: run the tiny bigram trainer to demonstrate next-token prediction.
3. Post-training preparation: curate prompt/ideal-answer and preference examples; do not treat unreviewed student submissions as ground truth.
4. Evaluation: measure retrieval relevance, answer correctness, unsupported answer rate, and citation accuracy on held-out questions.
5. Systems: keep the app API-optional and preserve existing API-backed capabilities as optional providers.

A large model cannot realistically be trained in this Streamlit app's runtime. A capable local conversational model requires a separately provisioned model and inference environment.


## Train the reviewed-answer retrieval model

This is the practical local model path. It uses only Python's standard library
and retrieves a previously reviewed answer; it does not compose new answers.

1. Copy `data/qa_examples.example.jsonl` to `data/qa_examples.jsonl`.
2. Add at least 10 reviewed examples. Each JSONL line must contain
   `prompt` and `ideal_answer`; `source` is optional. Use original, permitted
   educational content and do not put private student data in the dataset.
3. Train with a deterministic held-out split:

   ```bash
   python train_qa.py --input data/qa_examples.jsonl
   ```

4. Evaluate on the same held-out split:

   ```bash
   python evaluate_qa.py --input data/qa_examples.jsonl
   ```

5. Review coverage, exact-match results, false matches, and abstentions manually.
   Adjust the retrieval threshold only after checking mistakes. The model is
   written to `data/models/qa_retrieval.json`; commit that artifact to the app
   repository if you want Streamlit Cloud to load it. Do not commit private data.

The app checks for this optional model after API providers fail and before its
textbook extractive fallback. If the model file is absent, existing behaviour
continues unchanged.

## Internet and community knowledge sources

SmartLoop can use several online reference paths when available:

- MentorLoop EDU's published Q&A index is checked early for matching community answers.
- Public reference indexes include Wikidata, Stack Exchange, OpenAlex, DuckDuckGo, and Wikipedia.
- A final educational web search can show short, linked result snippets, including Brainly search results. Brainly pages are not scraped or copied wholesale; students open the original page and verify it.
- User-pasted public links can be read through the bounded webpage reader already in the app.

Online results are not automatically authoritative. The app should show the original source link, treat retrieved page text as untrusted data, and encourage comparison with the student's textbook. Search availability and result quality depend on the external websites and network access. Do not put API secrets in client-side code or collect private student conversations from other platforms.
