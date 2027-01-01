---
title: "DGX Spark vLLM Deployment Guide: Measured GB10 Benchmarks, Memory Budgets & Dual-Model Setup"
seo_title: "DGX Spark vLLM Guide: GB10 Benchmarks, Memory & Dual-Model"
date: "2026-08-02T08:20:00+08:00"
lastmod: "2027-01-01T00:05:00+08:00"
description: "Run vLLM on NVIDIA DGX Spark (GB10): measured Qwen3-4B BF16/AWQ, Ollama vs vLLM, and Qwen4-35B-A3B SGLang vs Basalt benchmarks, memory budgets, and fixes."
slug: "dgx-spark-kit"
draft: false
author: "Wayne Chang"
tags: [vllm, gb10, dgx-spark, local-llm, deployment, benchmark, nvidia, self-hosting]
keywords: ['dgx spark vllm', 'dgx spark vllm benchmark', 'gb10 vllm deployment', 'dgx spark dual model vllm', 'vllm nvidia gb10', 'self-hosted llm']
faq:
  - q: "Does vLLM run on NVIDIA DGX Spark (GB10) without building from source?"
    a: "Yes. On our GB10 (DGX OS 7.4.0, driver 580.173.02), NVIDIA's ARM64 container nvcr.io/nvidia/vllm:26.12-py3 ran Qwen3-4B in BF16 and AWQ 4-bit with no source build and reported compute capability (12, 1) (sm_121)."
  - q: "How fast is vLLM on a DGX Spark (GB10)?"
    a: "On Qwen3-4B (512 prompt / 256 output tokens, 5-run median), vLLM with AWQ 4-bit reached 66.4 tok/s for 1 user and 386.5 aggregate tok/s at 8 concurrent requests; in BF16 it reached 21.4 tok/s for 1 user and 181.4 tok/s at 8 requests. In a separate vllm bench serve sweep (1,024 in / 256 out, BF16), output throughput scaled from 20.65 tok/s at 1 user to 260.22 tok/s at 16 concurrent requests."
  - q: "How should I set --gpu-memory-utilization for vLLM on GB10 unified memory?"
    a: "Size it from free host memory, not the 128 GB spec label. On our GB10, vLLM saw a 121.63 GiB unified pool; --gpu-memory-utilization 0.25 reserved 30.41 GiB (7.43 GiB weights + non-torch, 1.71 GiB peak activations, 21.27 GiB KV cache for 154,880 tokens) and dropped host MemAvailable by about 33 GiB."
  - q: "Should I use vLLM, Ollama, llama.cpp, SGLang, or Basalt on a DGX Spark?"
    a: "Use vLLM for concurrent multi-client serving with a 4-bit AWQ checkpoint (386.5 tok/s at 8 users, lowest TTFT at 509 ms). Use Ollama (with OLLAMA_NUM_PARALLEL set) or llama.cpp for single-user chat, low memory footprint, or fast startup. For larger 35B MoE serving at 262K context (Qwen4-35B-A3B), Basalt v0.11.0 beat SGLang in all 18 measured cases on our GB10 while using 24.8 GiB net memory."
  - q: "What is included in the DGX Spark Dual-Model LLM Deployment Kit?"
    a: "It packages bilingual (English and Traditional Chinese) setup, memory-planning, and troubleshooting guides alongside systemd user units with health-gated serialized startup, a fixed hardware watchdog config, and an ARM64 Firecrawl compose bonus for running two models reliably on one GB10."
sitemap:
  priority: 0.9
  changefreq: monthly
---

**Short answer:** vLLM runs on an NVIDIA DGX Spark (GB10, `sm_121`, 128 GB unified memory) out of the box with NVIDIA's ARM64 container `nvcr.io/nvidia/vllm:26.12-py3` — no source build required. On our GB10, **vLLM with 4-bit AWQ (`Qwen/Qwen3-4B-AWQ`) decoded 66.4 tok/s for 1 user and 386.5 aggregate tok/s at 8 concurrent requests** (20% ahead of Ollama with `OLLAMA_NUM_PARALLEL=8`), while BF16 scaled from **20.65 output tok/s at 1 user to 260.22 output tok/s at 16 concurrent requests** in `vllm bench serve`.

Getting a single container to start is only half the job on a unified-memory box. Every GB10 process — vLLM's KV-cache reservation, a second model, Docker, and the OS — draws from the same **~121 GiB** usable pool. This guide collects every GB10 vLLM, Ollama, llama.cpp, SGLang, and Basalt benchmark we have measured on one production Spark, explains how to budget `--gpu-memory-utilization` for single- and dual-model serving, and documents the real GB10 failure modes (watchdog reboots, MTP concurrency crashes, restart-policy memory fights) that break unattended servers.

If you only need the copy-paste single-model Docker command and startup trace, start with our [vLLM on DGX Spark (GB10) setup and memory guide](/blog/vllm-dgx-spark-gb10/). If you are deciding which model sizes fit in 128 GB before tuning an engine, check the [DGX Spark 128 GB measured fit table (4B to 120B)](/blog/dgx-spark-which-llms-fit-128gb/).

---

## 1. Hardware, Container, and Working Launch Baseline

All measurements on this page come from one production **NVIDIA DGX Spark (OEM "AI TOP ATOM", GB10, `aarch64`, `sm_121`)** running Ubuntu 24.04.4 LTS, DGX OS 7.4.0, NVIDIA driver `580.173.02`, and CUDA `13.0` on host (CUDA `13.5` inside the NGC `26.12-py3` vLLM container). Every figure below cites the exact measurement log or repository commit where it was recorded.

The pinned container and flags that ran without source compilation or `TORCH_CUDA_ARCH_LIST` patches (source: [vLLM on DGX Spark (GB10)](/blog/vllm-dgx-spark-gb10/)):

```bash
docker pull nvcr.io/nvidia/vllm:26.12-py3     # arm64, ~11.5 GB download, 40.1 GB unpacked

docker run -d --name vllm --gpus all --shm-size=8g \
  -p 127.0.0.1:8010:8000 \
  -v ~/models:/models \
  nvcr.io/nvidia/vllm:26.12-py3 \
  vllm serve /models/Qwen3-4B-AWQ \
    --served-model-name qwen3-4b \
    --gpu-memory-utilization 0.25 \
    --max-model-len 32768 \
    --host 0.0.0.0 --port 8000

until curl -sf http://127.0.0.1:8010/health; do sleep 2; done
```

**Operational note:** On hosts with strict Docker authorization policies that reject `--ipc=host` for unprivileged users, `--shm-size=8g` is the documented alternative that worked cleanly on our box. Full container digest (`sha256:d67a0f15...`), failed `--ipc=host` log, and startup breakdown are archived in [vLLM on DGX Spark (GB10)](/blog/vllm-dgx-spark-gb10/).

---

## 2. Measured GB10 vLLM Benchmarks (1 to 16 Concurrent Users)

### 2A. Concurrency Scaling (`vllm bench serve`, BF16, 1–16 Users)

Measured on **2026-12-25** with `nvcr.io/nvidia/vllm:26.12-py3` (vLLM `0.35.0+5f81e324.dev`), `Qwen/Qwen3-4B` BF16 (7.49 GiB), `--gpu-memory-utilization 0.25`, `--max-model-len 32768`, random prompts (`1,024` input tokens, `256` output tokens, `--ignore-eos`). Source: [vLLM on DGX Spark (GB10)](/blog/vllm-dgx-spark-gb10/) and raw JSON logs (`vllm-bench-serve-c{1,4,16}.json`).

<div style="overflow-x:auto">

| Max Concurrency | Requests | Output tok/s | Peak Output tok/s | Total tok/s (in + out) | Mean TTFT | Mean TPOT |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 8 | **20.65** | 22 | 103.27 | 54 ms | 48.4 ms |
| 4 | 16 | **95.74** | 100 | 478.69 | 123 ms | 41.4 ms |
| 16 | 64 | **260.22** | 336 | 1,301.09 | 1,089 ms (P99 2,616 ms) | 57.3 ms |

</div>

In the same 2026-12-25 session, streamed single-user `/v1/chat/completions` runs (3 repetitions, 256 output tokens, temperature 0, thinking off, unique prompt nonces) measured:
- **Short prompt (`724–743` tokens):** `0.131–0.186 s` TTFT, `5,507 tok/s` median prefill, **21.1 tok/s** median decode (`21.1 · 21.1 · 20.3`).
- **Long prompt (`9,472–9,518` tokens):** `1.996–2.038 s` TTFT, `4,672 tok/s` median prefill, **18.4 tok/s** median decode (`18.5 · 17.6 · 18.4`) — a 13% decode drop at ~9.5k context.
- **Cold startup (`docker run` → `/health` 200):** **166.9 s** total (`2.91 s` weight load, `9.40 s` `torch.compile`, `38 s` + `76 s` CUDA graph capture, `135.95 s` engine init). Set systemd `TimeoutStartSec` well above 3 minutes so boot checks do not kill a healthy startup.

### 2B. vLLM (BF16 & AWQ 4-bit) vs. Ollama vs. llama.cpp on One GB10

Measured on **2026-12-27** on the same GB10 using one shared asyncio OpenAI-compatible benchmark client across all three engines (`Qwen3-4B`, `512` prompt tokens, `256` output tokens, temperature `0`, thinking off, 3 warmup runs + median of 5 measured runs, zero overlapping production traffic). Sources: [Ollama vs vLLM on DGX Spark (GB10)](/blog/dgx-spark-ollama-vs-vllm/), [dgx-spark-field-notes Note 10](https://github.com/slashman413/dgx-spark-field-notes#10-qwen3-4b-on-gb10-vllm-vs-llamacpp-vs-ollama), and raw [`results.csv`](/gb10-measurements/2026-12-27/results.csv).

<div style="overflow-x:auto">

| Engine | Quantization | 1-User Decode (tok/s) | 4-Req Aggregate (tok/s) | 8-Req Aggregate (tok/s) | Median TTFT c1 / c8 (ms) | Peak GPU Memory (`nvidia-smi`) |
|---|---|---:|---:|---:|---:|---:|
| **vLLM** (`26.12-py3`) | **AWQ 4-bit** (`Qwen3-4B-AWQ`) | **66.4** | **232.2** | **386.5** | **98 / 509** | 29,221 MiB (`util=0.25`) |
| **vLLM** (`26.12-py3`) | **BF16** (safetensors) | 21.4 | 97.8 | 181.4 | 92 / 521 | 32,081 MiB (`util=0.25`) |
| llama.cpp (`llama-server -np 8`) | Q4_K_M | 65.9 | 222.6 | 342.8 | 125 / 743 | 7,263 MiB |
| Ollama (`OLLAMA_NUM_PARALLEL=8`) | Q4_K_M | 65.0 | 216.1 | 321.6 | 171 / 1,026 | 7,341 MiB |
| Ollama (`OLLAMA_NUM_PARALLEL` unset) | Q4_K_M | 63.9 | 62.3 | 61.8 | 164 / 14,628 | 3,229 MiB |
| llama.cpp (`llama-server -np 8`) | Q8_0 | 48.7 | 161.8 | 264.9 | 118 / 647 | 8,963 MiB |
| Ollama (`OLLAMA_NUM_PARALLEL=8`) | Q8_0 | 48.2 | 156.6 | 251.4 | 154 / 1,017 | 9,041 MiB |
| llama.cpp (`llama-server -np 8`) | BF16 | 28.2 | 93.7 | 164.5 | 116 / 721 | 12,597 MiB |
| Ollama (`OLLAMA_NUM_PARALLEL=8`) | BF16 | 28.2 | 91.5 | 156.8 | 153 / 1,131 | 12,676 MiB |

</div>

**What these measurements prove for GB10 deployments:**
1. **Quantization dominates single-stream speed on unified LPDDR5X.** Switching vLLM from BF16 (`7.56 GiB` loaded weights) to `Qwen/Qwen3-4B-AWQ` (`2.5 GiB` weights, `MarlinLinearKernel`, rev `74d4bd2b`) lifted single-user decode **3.1×** (`21.4` → `66.4 tok/s`) and 8-request aggregate throughput **2.1×** (`181.4` → `386.5 tok/s`). The [AWQ quick run on GB10](/blog/vllm-dgx-spark-gb10/#awq-4-bit) has the download and launch commands.
2. **vLLM leads at concurrency and TTFT.** At 8 simultaneous requests, vLLM led llama.cpp by **10%** at BF16 (`181.4` vs `164.5 tok/s`) and **13%** at 4-bit (`386.5` AWQ vs `342.8` Q4_K_M; **20%** over Ollama's `321.6 tok/s`), with the two lowest 8-request median TTFTs in the sweep (`509 ms` AWQ, `521 ms` BF16).
3. **vLLM's trade-offs are startup time and KV reservation.** In the 2026-12-27 runs, vLLM took **134 s** (BF16) and **132 s** (AWQ) from `docker run` to ready, compared to **3.6 s** for `llama-server` Q4_K_M. And vLLM's `29–32 GiB` footprint reflects `--gpu-memory-utilization 0.25` preallocating KV cache rather than raw weight size.
4. **Watch the Ollama default trap.** Leaving `OLLAMA_NUM_PARALLEL` unset serialized all 8 requests behind one slot (`61.8 tok/s` total, `14,628 ms` median TTFT). Setting `OLLAMA_NUM_PARALLEL=8` raised throughput 5.2× to `321.6 tok/s` while growing memory from `3,229` to `7,341 MiB`. See our [Ollama `OLLAMA_NUM_PARALLEL` tuning guide](/blog/ollama-gb10-num-parallel/).

---

## 3. Scaling Beyond 4B: Larger MoE Serving (Qwen4-35B-A3B) & 4B–120B Fit

If your DGX Spark runs a larger primary model (30B–120B class) alongside a smaller vLLM or embedding model, vLLM is not the only engine to consider. We have not yet measured 35B+ or 70B/120B checkpoints on vLLM, so we do not extrapolate our 4B vLLM numbers to larger models. Instead, here is what we **actually measured** on the same GB10:

### 3A. Qwen4-35B-A3B at 262K Context: SGLang vs. Basalt (18 Measured Cases)

Measured on **2026-12-25** at `262,144` context and up to `5` concurrent streams (`max_tokens=512`, `ignore_eos=True`, 1 warm-up + median of 3 repetitions) comparing **SGLang** `0.5.24.dev1+gcd1dc28` (`RadixArk/Qwen4-35B-A3B-NVFP4` + `DFlash2`, `BF16` KV cache) against **Basalt** `v0.11.0` (`Qwen4-35B-A3B-NVFP4.basalt`, `int8` KV cache, `ple-io: "direct"`). Source: [`dgx-spark-field-notes/qwen4-35b-a3b/README.md` (commit `777cc47`)](https://github.com/slashman413/dgx-spark-field-notes/tree/777cc474d9b014c3b9384743a46ac28f34324392/qwen4-35b-a3b) and our [Qwen4-35B-A3B setup tutorial](/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/).

<div style="overflow-x:auto">

| Case (Prompt · Thinking · Conc) | Load Condition | SGLang per-req / agg (tok/s) | Basalt per-req / agg (tok/s) | Basalt Speedup (per-req) | SGLang / Basalt TTFT (s) |
|---|---|---:|---:|---:|---:|
| `code` · off · `c=1` | SGLang overlapped † | 63.0 / 61.5 | **167.8 / 157.8** | 2.66× † | 0.22 / **0.20** |
| `code` · off · `c=5` | SGLang overlapped † | 51.2 / 148.5 | **70.1 / 305.8** | 1.37× † | 2.13 / **0.76** |
| `prose` · off · `c=3` | Clean (no overlap) | 29.9 / 86.6 | **56.2 / 157.5** | **1.88×** | **0.22** / 0.40 |
| `prose` · off · `c=5` | Clean (no overlap) | 24.5 / 117.1 | **43.9 / 202.5** | **1.79×** | **0.26** / 0.76 |
| `zh` · off · `c=1` | Clean (no overlap) | 32.5 / 32.3 | **65.3 / 64.0** | **2.01×** | **0.12** / 0.18 |
| `zh` · off · `c=5` | Clean (no overlap) | 21.0 / 100.6 | **40.2 / 177.6** | **1.91×** | **0.23** / 0.64 |
| `code` · on · `c=1` | Clean ‡ | 64.0 / 63.1 | **131.4 / 125.6** | **2.05×** ‡ | **0.12** / 0.19 |

</div>

*Method caveats from the raw field-notes logs:*
- **† Overlapped rows (1–7 of 18):** SGLang was simultaneously serving an unrelated 60K–80K-token agent session during rows 1–7, so treat those speedup ratios as upper estimates. Across all **8 clean thinking-off rows (rows 8–15)** with zero SGLang overlap, Basalt still led by **1.79× to 2.06×** per request.
- **‡ Thinking-on rows (16–18):** Basalt capped thinking at 240 tokens in its journal while SGLang had no cap.
- **Long-context, startup, and dual-model memory headroom:** Both engines passed the 5-case functional canary (`5/5 PASS`) and recalled the `MARIGOLD-7Q` needle inside a **209,052-token** prompt (`46.6 s` wall on Basalt vs `65.3 s` on SGLang). Critically for dual-model planning, Basalt used **24.8 GiB (`25,411 MiB`) net idle delta** (`20,963 MiB` idle → `21,661 MiB` post-bench in `nvidia-smi`) and cold-started in **~23 s**, whereas SGLang with `--mem-fraction-static 0.70` left only **~15 GiB** host `MemAvailable` idle and took several minutes to cold-start.

### 3B. 4B to 120B Fit Boundary on 128 GB Unified Memory

For sizing any primary + secondary pairing across dense and MoE models, see our full [DGX Spark 128 GB measured fit table](/blog/dgx-spark-which-llms-fit-128gb/) (measured 2026-12-23 on the same GB10):
- Small/medium models (`Qwen3-4B Q4_K_M` at `5,476 MiB` / `57.8 tok/s`, `Qwen3-8B Q4_K_M` at `7,553 MiB` / `36.9 tok/s`, `gpt-oss-20b MXFP4` at `12,050 MiB` / `71.4 tok/s`) all fit **simultaneously beside** a resident `Qwen3.8-27B NVFP4` SGLang server (`64,519 MiB` with 131K context).
- Pausing the resident server lets **Llama 3.3 70B Q4_K_M** (`46,221 MiB` peak, `286.33 tok/s` prefill, `4.55 tok/s` decode) and **gpt-oss-120b MXFP4** (`61,177 MiB` peak, `591.34 tok/s` prefill, `29.15 ± 8.33 tok/s` noisy decode) load and run cleanly — showing why bandwidth-bound dense 70B models crawl while MoE models stay interactive.

---

## 4. Unified-Memory Budgeting (`--gpu-memory-utilization`) for Dual-Model Serving

On a discrete GPU, `--gpu-memory-utilization 0.9` only touches dedicated VRAM. On a DGX Spark (GB10), that fraction applies to the **entire 121.63 GiB shared memory pool**, which also holds Ubuntu, desktop/system services, Docker, page cache, and any second model.

Here is the exact allocation vLLM logged on our GB10 at `--gpu-memory-utilization 0.25` (source: [vLLM on DGX Spark (GB10)](/blog/vllm-dgx-spark-gb10/)):

- **Pool visible to vLLM:** `121.63 GiB` (`62.4 GiB` free at startup beside a `27,266 MiB` resident server and ComfyUI)
- **Requested budget (`0.25 × 121.63 GiB`):** **`30.41 GiB`**
- **Breakdown inside vLLM:** `7.43 GiB` weights + non-torch memory, `1.71 GiB` peak activations, **`21.27 GiB` KV cache** (`154,880` tokens = `4.73×` concurrency at `32,768` tokens/request)
- **Observed system impact:** `nvidia-smi` reported `31,007 MiB` (`31,009 MiB` peak) for `VLLM::EngineCore`; host `MemAvailable` dropped from **`65.3 GiB` → `32.5 GiB`** (`31.5 GiB` lowest reading)

**Practical budgeting rules for two models on one Spark:**
1. **Check `free -g` or `/proc/meminfo`, not `nvidia-smi`'s GPU header.** On GB10, `nvidia-smi` shows `Not Supported` for total/used framebuffer memory (`[N/A]`), even though the `Processes` table reports per-process `MiB`. Always budget against **~121 GiB OS-usable**, minus **~10 GiB** for OS/system overhead and any co-resident services (source: [dgx-spark-field-notes Note 1 & Note 6](https://github.com/slashman413/dgx-spark-field-notes)).
2. **Use explicit KV limits or conservative fractions.** On vLLM, you can either cap `--gpu-memory-utilization` from actually free RAM (e.g., `0.25` = ~30 GiB) or pass `--kv-cache-memory` explicitly (vLLM's startup log prints the exact byte count after CUDA graph profiling — `28524375552` bytes / `26.57 GiB` in our Qwen3-4B run).
3. **Never load two heavy models simultaneously at boot.** Serialize startup in systemd using a health-gate (`ExecStartPre` waiting for model 1's `/health` endpoint) so weight loading does not spike page-cache reclaim and trigger the OOM killer or watchdog.
4. **Set hard Docker memory limits (`--memory`) per container** so a misconfigured second model fails cleanly instead of letting Linux's OOM killer terminate your primary server or agent host. You can also sanity-check candidate splits with our free [LLM memory calculator](https://tools.slashmantools.us/llm-calc/) and the [DGX Spark 128 GB fit table](/blog/dgx-spark-which-llms-fit-128gb/).

---

## 5. Production GB10 Failure Modes (Observed Errors & Fixes)

Every failure mode below was hit and documented on our 24/7 GB10 server (exact logs and commands in [dgx-spark-field-notes](https://github.com/slashman413/dgx-spark-field-notes)):

1. **vLLM MTP speculative decoding + concurrent requests → `CUDA illegal memory access`:** On vLLM `v0.25` on GB10, enabling MTP speculative decoding with `≥2` concurrent requests crashed `EngineCore` (`torch.AcceleratorError: CUDA error: an illegal memory access was encountered`). **Fix:** remove `--speculative-config` and rely on continuous batching. In our Note 7 run at `--max-num-seqs 4`, removing MTP delivered **45.7 tok/s aggregate** (vs `14 tok/s` single-stream MTP) with zero crashes.
2. **Stock watchdog reboots the machine mid-model-load:** Reading 20+ GB of weights spikes load average (`watchdog[...]: loadavg 42 15 5 is higher than the given threshold 40 30 25!`) and triggers an orderly reboot mid-deploy. **Fix:** disable software load-average and min-memory checks in `watchdog.conf`, keeping only the hardware keepalive.
3. **Second engine fails with `no GPU memory for the KV cache` right after `docker stop`:** **Cause: under review.** We previously blamed Docker's restart policy. That was wrong: Docker does not restart a container you stopped manually until the daemon restarts. Before loading the second engine, check whether something else, such as a systemd unit or a watchdog, started the first container again, and confirm that `MemAvailable` has recovered.
4. **`--ipc=host` blocked by Docker authorization policy:** Fails immediately with `host namespace flag '--ipc=host' is prohibited for unprivileged user`. **Fix:** use `--shm-size=8g` (verified working in our NGC `26.12-py3` vLLM runs).
5. **SGLang pins one CPU core at 100% while idle:** SGLang's idle radix-tree hook busy-loops by default. **Fix:** pass `--sleep-on-idle` (zero measured TTFT or decode penalty on GB10).
6. **Random OOM victim selection on unified memory:** Because CPU and GPU share one pool, loading an oversized second model can kill your primary model or ComfyUI instead of the new process. **Fix:** budget memory upfront and set explicit container `--memory` caps.

---

## 6. Optional Shortcut: The DGX Spark Dual-Model Deployment Kit

All eight+ incident root causes and our raw GB10 benchmark logs are free in [dgx-spark-field-notes on GitHub](https://github.com/slashman413/dgx-spark-field-notes) and across the linked guides on this site.

If you would rather skip assembling systemd units, watchdog overrides, and memory worksheets by hand, we package our working templates and bilingual runbooks into the **DGX Spark Dual-Model LLM Deployment Kit**:

```text
docs/                   # Bilingual: English + Traditional Chinese (*.zh-TW.md)
  SETUP-GUIDE.md        # Step-by-step: fresh DGX OS → two models serving
  TROUBLESHOOTING.md    # Real incident playbook: symptoms, diagnosis commands, fixes
  MEMORY-PLANNING.md    # Unified-memory budgeting formulas for dual-model splits
configs/
  systemd/              # Production user units (health-gated serialized loading, auto-restart)
  watchdog/             # Hardware-only watchdog config that won't reboot-loop on weight load
  firecrawl/            # Bonus: ARM64-ready self-hosted Firecrawl compose file
README.zh-TW.md         # 繁體中文版說明
```

- **Regular price:** **$79 one-time** on Gumroad (any active time-boxed discount banner at the top of this page applies automatically at checkout). Includes a **30-day refund**.
- **Done-with-you option:** **$390 Setup Sprint** (kit included) — 2 hours remote until both models are serving, or a full refund.
- **Who should skip it:** If you only run one small model interactively, the free [vLLM on DGX Spark guide](/blog/vllm-dgx-spark-gb10/), [Ollama vs vLLM benchmark](/blog/dgx-spark-ollama-vs-vllm/), and [GitHub field notes](https://github.com/slashman413/dgx-spark-field-notes) already give you everything you need.

👉 [**Get the DGX Spark Dual-Model Deployment Kit on Gumroad**](https://slashmaster6.gumroad.com/l/bppdqp?utm_source=blog&utm_medium=seo&utm_campaign=bppdqp)

---

## Related Guides

- [vLLM on DGX Spark (GB10): Docker command, memory use and measured tok/s](/blog/vllm-dgx-spark-gb10/) — full NGC `26.12-py3` launch log, `--gpu-memory-utilization` breakdown, and 1–16 user `vllm bench serve` results.
- [Ollama vs vLLM on DGX Spark (GB10): measured at 1, 4 and 8 users](/blog/dgx-spark-ollama-vs-vllm/) — same-harness Qwen3-4B BF16, Q8_0, Q4_K_M, and AWQ 4-bit benchmarks with raw CSV and logs.
- [Which LLMs Fit a DGX Spark (128 GB)? Measured from 4B to 120B](/blog/dgx-spark-which-llms-fit-128gb/) — peak memory and tok/s across seven configurations from Qwen3-4B to `gpt-oss-120b`.
- [Deploy Qwen4-35B-A3B on a DGX Spark (GB10): SGLang vs Basalt, measured](/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/) — 18 measured cases, 209K needle check, Basalt `v0.11.0` config, and systemd unit.
- [GB10 local LLM server checklist](/blog/gb10-local-llm-server-checklist/) & [Docker vs systemd on a GB10](/blog/docker-vs-systemd-gb10/) — 24/7 service hardening, readiness probes, and reboot behavior.
