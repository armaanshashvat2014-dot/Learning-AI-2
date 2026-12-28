# Running SmartLoop's local AI on an ordinary computer

SmartLoop now has an **optional CPU-only generative path**. It does not require a GPU,
cloud API key, or paid inference service. The local model is separate from the small
TF-IDF retrieval model: retrieval finds evidence; the GGUF model turns that evidence
into a readable explanation.

## Hardware expectations

- A modern 64-bit computer with a CPU and 8 GB RAM is a practical starting point.
- Use a small 0.5B–1.5B parameter instruction model in GGUF Q4 quantization.
- A 0.5B model is lighter but weaker at following instructions. A 1.5B model may
  produce better explanations but needs more memory and runs more slowly.
- CPU inference can be slow. GPU acceleration is optional, not required.
- These are approximate expectations; speed depends on CPU, memory, model and context.

A small model is not equivalent to ChatGPT and cannot guarantee factual correctness.
SmartLoop therefore uses it only when relevant textbook evidence is available.

## Install locally

1. Create and activate a Python virtual environment.
2. Install the app dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Install the optional CPU inference package:

   ```bash
   pip install llama-cpp-python
   ```

   If a compatible wheel is unavailable for your Python/platform, follow the
   llama.cpp Python installation instructions for that operating system.

4. Download a small, instruction-tuned GGUF model from its publisher. Choose a
   Q4 quantized 0.5B–1.5B model and review its license before use. Save it locally;
   SmartLoop does not download model weights automatically.

5. Set the model path before launching Streamlit.

   Windows PowerShell:

   ```powershell
   $env:SMARTLOOP_LOCAL_MODEL_PATH="C:\\models\\your-model-Q4.gguf"
   $env:SMARTLOOP_LOCAL_THREADS="4"
   $env:SMARTLOOP_LOCAL_CONTEXT="2048"
   streamlit run app.py
   ```

   macOS/Linux:

   ```bash
   export SMARTLOOP_LOCAL_MODEL_PATH="$HOME/models/your-model-Q4.gguf"
   export SMARTLOOP_LOCAL_THREADS=4
   export SMARTLOOP_LOCAL_CONTEXT=2048
   streamlit run app.py
   ```

## How the answer path works

1. Existing deterministic math, safety checks, reviewed-answer memory, MentorLoop
   community answers and textbook retrieval retain their existing order.
2. If relevant textbook passages are found, the optional local model can explain
   those passages at the requested grade level.
3. If the model is missing, the dependency is missing, or evidence is weak, it
   abstains and SmartLoop continues through its existing answer providers and
   public reference routes.
4. The local answer includes the textbook source labels. A basic lexical grounding
   guard rejects some unsupported generations.

## Accuracy and privacy

No model can promise 100% correct answers. The local model is small and may still
misread or overstate evidence. The grounding guard is only a heuristic, not a
fact-checker. For high-stakes, ambiguous, or poorly sourced questions, SmartLoop
should say it cannot verify the answer rather than guess.

The local inference path sends the question and retrieved excerpts to the model
running on the same computer. It does not require sending them to an AI API.
Other existing online features may still make network requests when used.

Only train on educational material you own, have permission to use, or that has a
license allowing the intended use. Do not train on private student conversations.
