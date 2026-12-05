#!/usr/bin/env bash
# One-time: download the 3 comparison GGUFs + install llama-cpp-python into the
# repo venv so llm_bench.py can run on the laptop. Weights are gitignored.
set -u
cd "$(dirname "$0")" || exit 1
mkdir -p models
PY="$HOME/Code/Projects/me193/venv/bin/python"
BASE="https://huggingface.co"

dl() {  # dl <repo> <remote-file> <local-name>
  local out="models/$3"
  if [ -s "$out" ]; then echo "[skip] $3 exists"; return 0; fi
  echo "[get] $3"
  curl -fL --retry 3 --retry-delay 2 -o "$out" "$BASE/$1/resolve/main/$2" \
    && echo "[ok] $3 ($(du -h "$out" | cut -f1))" \
    || { echo "[FAIL] $3"; rm -f "$out"; }
}

dl "Qwen/Qwen2.5-0.5B-Instruct-GGUF" "qwen2.5-0.5b-instruct-q4_k_m.gguf" "qwen2.5-0.5b-instruct-q4_k_m.gguf"
dl "bartowski/Llama-3.2-1B-Instruct-GGUF" "Llama-3.2-1B-Instruct-Q4_K_M.gguf" "llama-3.2-1b-instruct-q4_k_m.gguf"
dl "ermiaazarkhalili/Llama-3.2-1B-Instruct_Function_Calling_xLAM-GGUF" "model-Q4_K_M.gguf" "llama-3.2-1b-xlam-fc-q4_k_m.gguf"

echo "== installing llama-cpp-python into venv =="
"$PY" -m pip install --upgrade pip >/dev/null 2>&1
if "$PY" -m pip install llama-cpp-python; then
  echo "[ok] llama-cpp-python installed"
else
  echo "[retry] trying prebuilt CPU wheel index"
  "$PY" -m pip install llama-cpp-python \
    --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu \
    && echo "[ok] llama-cpp-python (prebuilt)" || echo "[FAIL] llama-cpp-python"
fi

echo "== done =="
ls -lh models/
