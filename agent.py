import os
from pathlib import Path

from huggingface_hub import hf_hub_download
from llama_cpp import Llama

# --- Everything below is read from environment variables ONLY. ---
# HF Space "Variables" (non-secret, visible in Settings) are fine for
# MODEL_REPO / MODEL_FILE / tuning knobs. HF_TOKEN, if you ever need one
# for a gated model, must be a Space "Secret" instead — it is injected
# as an env var at container start and is never written to a file here.

MODEL_REPO = os.environ.get("MODEL_REPO", "NousResearch/Hermes-2-Pro-Llama-3-8B-GGUF")
MODEL_FILE = os.environ.get("MODEL_FILE", "Hermes-2-Pro-Llama-3-8B-Q4_K_M.gguf")
MODEL_DIR = Path(os.environ.get("MODEL_DIR", "/data/models"))
HF_TOKEN = os.environ.get("HF_TOKEN")  # kept in memory only, may be None

SYSTEM_PROMPT = os.environ.get(
    "AGENT_SYSTEM_PROMPT",
    "You are Hermes, a helpful, direct, and concise assistant.",
)

MODEL_DIR.mkdir(parents=True, exist_ok=True)

_llm = None  # lazy singleton so the model loads once per process, not per request


def _download_model() -> str:
    # hf_hub_download caches to MODEL_DIR and returns the local path.
    # If MODEL_DIR lives on /data (persistent storage), this download
    # only happens once ever, not on every restart.
    return hf_hub_download(
        repo_id=MODEL_REPO,
        filename=MODEL_FILE,
        local_dir=str(MODEL_DIR),
        token=HF_TOKEN,
    )


def get_llm() -> Llama:
    global _llm
    if _llm is None:
        model_path = _download_model()
        _llm = Llama(
            model_path=model_path,
            n_ctx=int(os.environ.get("N_CTX", "4096")),      # fits comfortably in 16GB at Q4
            n_threads=int(os.environ.get("N_THREADS", "2")),  # matches the 2 vCPU box
            n_batch=int(os.environ.get("N_BATCH", "256")),
            verbose=False,
        )
    return _llm


def run_agent(message: str, history: list[tuple[str, str]]) -> str:
    llm = get_llm()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for user_turn, bot_turn in history:
        messages.append({"role": "user", "content": user_turn})
        if bot_turn:
            messages.append({"role": "assistant", "content": bot_turn})
    messages.append({"role": "user", "content": message})

    result = llm.create_chat_completion(
        messages=messages,
        max_tokens=int(os.environ.get("MAX_TOKENS", "512")),
        temperature=float(os.environ.get("TEMPERATURE", "0.7")),
    )
    return result["choices"][0]["message"]["content"]
