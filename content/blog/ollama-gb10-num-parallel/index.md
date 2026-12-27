---
title: "Ollama on GB10: why 8 requests run no faster than one, and the setting that fixes it"
seo_title: "Ollama on GB10: OLLAMA_NUM_PARALLEL Fix & Measured tok/s"
description: "Why 8 concurrent Ollama requests stay flat on a GIGABYTE AI TOP ATOM (GB10), how OLLAMA_NUM_PARALLEL=8 lifts Qwen3-4B Q4_K_M from 61.8 to 321.6 tok/s, plus llama.cpp numbers."
date: "2026-12-27T16:30:00+08:00"
lastmod: "2026-12-27T16:30:00+08:00"
draft: false
slug: "ollama-gb10-num-parallel"
author: "Wayne Chang"
tags: ["ollama", "llama-cpp", "gb10", "dgx-spark", "local-llm", "benchmark"]
keywords: ["ollama gb10", "OLLAMA_NUM_PARALLEL", "ollama concurrent requests gb10", "gigabyte ai top atom ollama", "llama-server gb10", "dgx spark ollama parallel"]
hide_dgx_offer: true
hide_entry_offer: true
hide_related_products: true
hide_related_articles: true
faq:
  - q: "Why do 8 concurrent Ollama requests run at the same aggregate speed as 1 request on GB10?"
    a: "When OLLAMA_NUM_PARALLEL is unset, Ollama serializes concurrent requests behind a single active slot. On a GIGABYTE AI TOP ATOM (GB10) running Qwen3-4B Q4_K_M, leaving OLLAMA_NUM_PARALLEL unset gave 61.6 tok/s aggregate at 1 request, 62.3 tok/s at 4 requests, and 61.8 tok/s at 8 requests, with median TTFT climbing from 164 ms to 14,628 ms."
  - q: "What happens when you set OLLAMA_NUM_PARALLEL=8 on GB10?"
    a: "On the same Qwen3-4B Q4_K_M GGUF with OLLAMA_NUM_PARALLEL=8 and OLLAMA_CONTEXT_LENGTH=4096, aggregate throughput rose from 61.8 to 321.6 tok/s at 8 concurrent requests (min 308.41, max 325.75) and median TTFT dropped from 14,628 ms to 1,026 ms. GPU memory in nvidia-smi rose from 3,229 MiB to 7,341 MiB to hold 8 context slots."
  - q: "How does Ollama with OLLAMA_NUM_PARALLEL=8 compare to llama-server on GB10?"
    a: "Across Q4_K_M, Q8_0, and BF16 on the exact same GGUF files, Ollama 0.40.25 with OLLAMA_NUM_PARALLEL=8 stayed close to standalone llama-server (-np 8). On Q4_K_M at 8 requests, Ollama measured 321.6 tok/s (1,026 ms median TTFT) against 342.8 tok/s (743 ms median TTFT) for llama-server."
---

**Short answer:** If 8 concurrent Ollama requests on your GB10 produce the same total throughput as 1 request, check `OLLAMA_NUM_PARALLEL`. On our **GIGABYTE AI TOP ATOM (GB10)** running Qwen3-4B `Q4_K_M` (512 prompt tokens, 256 completion tokens), leaving `OLLAMA_NUM_PARALLEL` unset kept 8-request aggregate throughput flat at **61.8 tok/s** (median TTFT **14,628 ms**). Setting `OLLAMA_NUM_PARALLEL=8` with `OLLAMA_CONTEXT_LENGTH=4096` raised 8-request aggregate throughput to **321.6 tok/s** and cut median TTFT to **1,026 ms** — close to standalone `llama.cpp` (`llama-server -np 8`) at **342.8 tok/s**.

## The before/after on Qwen3-4B Q4_K_M

Every number in the table below is the median of **5 measured runs** (after **3 warmup runs**) using the same 512-token input / 256-token output prompt set on a **GIGABYTE AI TOP ATOM (GB10)**, with **0** runs overlapping production traffic. Ranges in parentheses are `min–max` across the 5 measured runs from [ollama-llamacpp-results.csv](/gb10-measurements/2026-12-27/ollama-llamacpp-results.csv).

| Ollama config (`Q4_K_M`) | c=1 decode (tok/s) | c=1 agg (tok/s) | c=1 TTFT (ms) | c=4 agg (tok/s) | c=4 TTFT (ms) | c=8 agg (tok/s) | c=8 TTFT (ms) |
|---|---|---|---|---|---|---|---|
| `OLLAMA_NUM_PARALLEL` unset | 63.9 (63.92–64.53) | 61.6 | 164 | 62.3 (62.23–62.4) | 6,318 | 61.8 (61.74–62.38) | 14,628 |
| `OLLAMA_NUM_PARALLEL=8` | 65.0 (64.6–65.4) | 62.6 | 171 | 216.1 (215.86–216.71) | 545 | 321.6 (308.41–325.75) | 1,026 |

Without `OLLAMA_NUM_PARALLEL`, requests queue behind one active decode slot, so `c=1` (`61.6 tok/s`), `c=4` (`62.3 tok/s`), and `c=8` (`61.8 tok/s`) all stay flat while queued requests wait (`6,318 ms` median TTFT at `c=4`, `14,628 ms` at `c=8`).

Reserving parallel slots trades GPU memory for concurrency: in the linked `nvidia-smi` snapshots taken while the model stayed loaded, Ollama's bundled `llama-server` process used **3,229 MiB** with `OLLAMA_NUM_PARALLEL` unset ([ollama-default-Q4_K_M.log.txt](/gb10-measurements/2026-12-27/ollama-default-Q4_K_M.log.txt)) and **7,341 MiB** with `OLLAMA_NUM_PARALLEL=8` and `OLLAMA_CONTEXT_LENGTH=4096` ([ollama-Q4_K_M.log.txt](/gb10-measurements/2026-12-27/ollama-Q4_K_M.log.txt)).

## Exact commands (including GGUF import)

### 1. Start Ollama with the measured environment variables

These are the exact environment variables passed to `ollama serve` during the parallel runs:

```bash
OLLAMA_CONTEXT_LENGTH=4096 \
OLLAMA_FLASH_ATTENTION=1 \
OLLAMA_HOST=127.0.0.1:11435 \
OLLAMA_KEEP_ALIVE=30m \
OLLAMA_MAX_LOADED_MODELS=1 \
OLLAMA_MODELS=~/models/ollama-bench \
OLLAMA_NUM_PARALLEL=8 \
/snap/ollama/current/bin/ollama serve
```

For the default control run (`OLLAMA_NUM_PARALLEL` unset), every other environment variable stayed identical and `OLLAMA_NUM_PARALLEL` was explicitly unset:

```bash
unset OLLAMA_NUM_PARALLEL
OLLAMA_CONTEXT_LENGTH=4096 \
OLLAMA_FLASH_ATTENTION=1 \
OLLAMA_HOST=127.0.0.1:11435 \
OLLAMA_KEEP_ALIVE=30m \
OLLAMA_MAX_LOADED_MODELS=1 \
OLLAMA_MODELS=~/models/ollama-bench \
/snap/ollama/current/bin/ollama serve
```

If you run Ollama as a `systemd` service rather than from the command line, add the parallel and context settings in a drop-in override:

```bash
sudo systemctl edit ollama
```

```ini
[Service]
Environment="OLLAMA_NUM_PARALLEL=8"
Environment="OLLAMA_CONTEXT_LENGTH=4096"
Environment="OLLAMA_FLASH_ATTENTION=1"
```

Then reload and restart the service (`sudo systemctl daemon-reload && sudo systemctl restart ollama`). Note that our benchmark runs passed these variables directly on the command line, not through `systemd`.

### 2. Import the GGUF file into Ollama (`Modelfile` + `ollama create`)

To guarantee Ollama and `llama-server` ran the exact same GGUF weights, each GGUF file was imported with a one-line `Modelfile` and `ollama create`:

```bash
# Repeat with Qwen3-4B-Q8_0.gguf (q8_0) and Qwen3-4B-BF16.gguf (bf16)
echo "FROM ~/models/gguf-bench/qwen3-4b/Qwen3-4B-Q4_K_M.gguf" > /tmp/Modelfile.Q4_K_M

OLLAMA_HOST=127.0.0.1:11435 /snap/ollama/current/bin/ollama create \
  qwen3-4b-bench:q4_k_m -f /tmp/Modelfile.Q4_K_M

OLLAMA_HOST=127.0.0.1:11435 /snap/ollama/current/bin/ollama show qwen3-4b-bench:q4_k_m
```

`ollama show` confirmed `template source: gguf_chat_template` for each imported GGUF (visible at the top of each `.log.txt` file below).

### 3. Reference `llama.cpp` (`llama-server`) command

For the direct `llama.cpp` comparison on the same GGUF files, we configured 8 slots of 4,096 tokens (`-np 8 -c 32768`) with Flash Attention enabled (`-fa on`):

```bash
# Repeat with Qwen3-4B-Q8_0.gguf and Qwen3-4B-BF16.gguf
~/.cache/gb10-bench/llama.cpp/build/bin/llama-server \
  -m ~/models/gguf-bench/qwen3-4b/Qwen3-4B-Q4_K_M.gguf \
  --alias qwen3-4b \
  -ngl 99 -fa on -np 8 -c 32768 --jinja --cache-ram 0 \
  --host 127.0.0.1 --port 8012
```

## Full Ollama and `llama.cpp` results across Q4_K_M, Q8_0, and BF16

All seven rows below come directly from [ollama-llamacpp-results.csv](/gb10-measurements/2026-12-27/ollama-llamacpp-results.csv) (512 prompt tokens, 256 completion tokens, 3 warmup runs, 5 measured runs, 0 runs overlapping production traffic).

| Engine | Quant | c=1 decode (tok/s) | c=1 agg (tok/s) | c=1 TTFT (ms) | c=4 agg (tok/s) | c=4 TTFT (ms) | c=8 agg (tok/s) | c=8 TTFT (ms) |
|---|---|---|---|---|---|---|---|---|
| `llama.cpp` (`llama-server`) | `Q4_K_M` | 65.9 (65.46–66.36) | 64.1 | 125 | 222.6 (221.35–223.59) | 373 | 342.8 (342.03–344.25) | 743 |
| Ollama (`OLLAMA_NUM_PARALLEL=8`) | `Q4_K_M` | 65.0 (64.6–65.4) | 62.6 | 171 | 216.1 (215.86–216.71) | 545 | 321.6 (308.41–325.75) | 1,026 |
| Ollama (`OLLAMA_NUM_PARALLEL` unset) | `Q4_K_M` | 63.9 (63.92–64.53) | 61.6 | 164 | 62.3 (62.23–62.4) | 6,318 | 61.8 (61.74–62.38) | 14,628 |
| `llama.cpp` (`llama-server`) | `Q8_0` | 48.7 (48.31–48.87) | 47.8 | 118 | 161.8 (160.45–162.44) | 353 | 264.9 (263.28–267.64) | 647 |
| Ollama (`OLLAMA_NUM_PARALLEL=8`) | `Q8_0` | 48.2 (47.52–48.58) | 47.0 | 154 | 156.6 (156.36–157.52) | 530 | 251.4 (249.62–253.39) | 1,017 |
| `llama.cpp` (`llama-server`) | `BF16` | 28.2 (28.18–28.4) | 28.0 | 116 | 93.7 (93.52–93.99) | 475 | 164.5 (163.5–164.97) | 721 |
| Ollama (`OLLAMA_NUM_PARALLEL=8`) | `BF16` | 28.2 (28.05–28.2) | 27.8 | 153 | 91.5 (85.4–91.81) | 582 | 156.8 (146.32–157.64) | 1,131 |

Once `OLLAMA_NUM_PARALLEL=8` is set, Ollama tracks standalone `llama-server` closely at every quantization level, because Ollama `0.40.25` runs its own bundled `llama-server` under the hood. In the loaded `nvidia-smi` snapshots in each run log:

- `Q4_K_M`: Ollama `7,341 MiB` (`3,229 MiB` when unset) vs `llama-server` `7,263 MiB`
- `Q8_0`: Ollama `9,041 MiB` vs `llama-server` `8,963 MiB`
- `BF16`: Ollama `12,676 MiB` vs `llama-server` `12,597 MiB`

## Machine, software, and method

- **Machine:** GIGABYTE AI TOP ATOM (GB10, 121 GiB visible to OS)
- **OS & driver:** Ubuntu 24.04.4 LTS, DGX OS `7.4.0`, kernel `6.17.0-1029-nvidia` (`aarch64`), NVIDIA driver `580.173.02`, CUDA `13.0`
- **Ollama:** `0.40.25` (snap rev 149; bundled `llama-server` build `22089e2be`)
- **llama.cpp:** tag `b13655` (commit `d7d2761`, Release build with `CMAKE_CUDA_ARCHITECTURES=121`)
- **Harness:** Same asyncio client ([bench_client.py.txt](/gb10-measurements/2026-12-27/bench_client.py.txt)) streaming `/v1/chat/completions`, temperature `0`, thinking off, 512 prompt tokens / 256 completion tokens per request ([make_prompts.py.txt](/gb10-measurements/2026-12-27/make_prompts.py.txt)), with unique prompt prefixes so prefix caching cannot reuse earlier runs.
- **Definitions:** **decode tok/s** = completion tokens after the first divided by time from first token to last token; **agg tok/s** = total completion tokens divided by wall time of the full burst (prefill included); **TTFT** = request sent to first token received.
- **Caveats:** One small dense model (`Qwen3-4B`), short prompts (`512` in / `256` out), concurrency up to `8`, speed only (no answer-quality comparison). `llama-server` ran with `--cache-ram 0` while Ollama kept its default settings. One idle production model server (`23,302 MiB`, verified `0` overlapping requests in every row) and one idle Python process (`17,079 MiB`) were resident on the machine; only one benchmark engine was loaded at a time.

## Raw data (Ollama and `llama.cpp` only)

- Filtered summary CSV: [ollama-llamacpp-results.csv](/gb10-measurements/2026-12-27/ollama-llamacpp-results.csv)
- Ollama run logs: [ollama-default-Q4_K_M](/gb10-measurements/2026-12-27/ollama-default-Q4_K_M.log.txt) · [ollama-Q4_K_M](/gb10-measurements/2026-12-27/ollama-Q4_K_M.log.txt) · [ollama-Q8_0](/gb10-measurements/2026-12-27/ollama-Q8_0.log.txt) · [ollama-BF16](/gb10-measurements/2026-12-27/ollama-BF16.log.txt)
- `llama.cpp` run logs: [llamacpp-Q4_K_M](/gb10-measurements/2026-12-27/llamacpp-Q4_K_M.log.txt) · [llamacpp-Q8_0](/gb10-measurements/2026-12-27/llamacpp-Q8_0.log.txt) · [llamacpp-BF16](/gb10-measurements/2026-12-27/llamacpp-BF16.log.txt)
- Per-run JSONL: [ollama-default-Q4_K_M](/gb10-measurements/2026-12-27/ollama-default-Q4_K_M.jsonl.txt) · [ollama-Q4_K_M](/gb10-measurements/2026-12-27/ollama-Q4_K_M.jsonl.txt) · [ollama-Q8_0](/gb10-measurements/2026-12-27/ollama-Q8_0.jsonl.txt) · [ollama-BF16](/gb10-measurements/2026-12-27/ollama-BF16.jsonl.txt) · [llamacpp-Q4_K_M](/gb10-measurements/2026-12-27/llamacpp-Q4_K_M.jsonl.txt) · [llamacpp-Q8_0](/gb10-measurements/2026-12-27/llamacpp-Q8_0.jsonl.txt) · [llamacpp-BF16](/gb10-measurements/2026-12-27/llamacpp-BF16.jsonl.txt)
- Benchmark scripts: [bench_client.py](/gb10-measurements/2026-12-27/bench_client.py.txt) · [make_prompts.py](/gb10-measurements/2026-12-27/make_prompts.py.txt)

---

**Running local LLMs 24/7 on a GB10?** If you want our unified-memory budgeting worksheets, serialized `systemd` unit templates, watchdog configuration, and 9 production incident playbooks for keeping two local models online on one GB10 without OOM or watchdog reboots, they are packaged in the [DGX Spark (GB10) Dual-Model LLM Deployment Kit on Gumroad](https://slashmaster6.gumroad.com/l/bppdqp?utm_source=nvidia_forum&utm_medium=reply&utm_campaign=gb10_ollama_page).
