---
title: "Which LLMs Fit a DGX Spark (GB10, 128 GB)? Measured From 4B to 120B"
seo_title: "Which LLMs Fit a DGX Spark 128GB? Measured 4B–120B on GB10"
description: "Which LLMs fit a DGX Spark's 128 GB? All 7 configs we loaded fit, from Qwen3-4B to gpt-oss-120b. Peak memory and tok/s, measured on one GB10."
date: "2026-12-23T21:00:00+08:00"
lastmod: "2027-01-01T00:05:00+08:00"
draft: false
slug: "dgx-spark-which-llms-fit-128gb"
hide_dgx_offer: true
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "llama.cpp", "sglang", "quantization", "benchmark"]
keywords: ["which llms fit dgx spark 128gb", "dgx spark model fit", "best local llm dgx spark 128gb", "dgx spark llama.cpp benchmark", "gb10 tokens per second", "dgx spark 70b", "dgx spark gpt-oss-120b"]
faq:
  - q: "Which LLMs fit on a DGX Spark with 128 GB of unified memory?"
    a: "Every model we loaded on our GB10 fit: Qwen3-4B Q4_K_M, Qwen3-8B Q4_K_M and Q8_0, gpt-oss-20b MXFP4 (llama.cpp) and Qwen3.8-27B NVFP4 (SGLang). Our 27B NVFP4 production model runs on SGLang with a 131,072-token context and 64,519 MiB attributed to it by nvidia-smi, and the smaller llama.cpp models loaded beside it while host MemAvailable stayed between 10,530 and 25,671 MiB. We have also measured Llama 3.3 70B Q4_K_M (dense) and gpt-oss-120b MXFP4 (MoE): both fit, measured on 2026-12-23 with llama.cpp d7d2761 (-ngl 99 -fa 1) after stopping the production model. Llama 3.3 70B peaked at 46,221 MiB with 286.33 tokens/s prefill (pp2048) and 4.55 tokens/s generation (tg128); gpt-oss-120b peaked at 61,177 MiB with 591.34 tokens/s prefill and 29.15 ± 8.33 tokens/s generation, a wide run-to-run spread."
  - q: "How much of the 128 GB can a model actually use on a DGX Spark?"
    a: "The OS on our DGX Spark reports 121 GiB total (free -g). With our production SGLang model and a ComfyUI process resident, free -g showed 22 GiB available, and that is the budget the llama.cpp models in our table had to fit inside."
  - q: "How fast is a 27B model on a DGX Spark?"
    a: "Qwen3.8-27B NVFP4 on SGLang with DFlash speculative decoding decoded at a median 20.8 tokens/s with an ~850-token prompt and 21.5 tokens/s with a ~12,100-token prompt (3 runs each, 256 output tokens). Prefill medians were about 1,637 and 1,801 tokens/s."
  - q: "Does context length slow a DGX Spark down?"
    a: "Decode, yes. On llama.cpp, Qwen3-8B Q4_K_M generated 36.9 tokens/s with an empty context and 26.1 tokens/s after 16,384 tokens of context, about 29% slower. Its memory also rose from 5,902 MiB at an 8,192-token context to 9,382 MiB at 32,768."
  - q: "Can a DGX Spark run a 70B model?"
    a: "Yes, but slowly. Llama 3.3 70B at Q4_K_M (39.59 GiB file) loaded on our GB10 with llama.cpp d7d2761 and peaked at 46,221 MiB, or 50,663 MiB when serving a 32,768-token context. Prefill ran at 286.33 tokens/s, but generation was 4.55 tokens/s with an empty context and 4.12 tokens/s after 16,384 tokens, which is fine for batch work and slow for chat. We measured it on 2026-12-23 with our production model stopped."
  - q: "Can a DGX Spark run gpt-oss-120b?"
    a: "Yes. gpt-oss-120b MXFP4 (59.02 GiB file) loaded in 60.7 to 63.2 s and peaked at 61,177 MiB, or 61,339 MiB when serving a 32,768-token context. Prefill was 591.34 tokens/s. Generation was 29.15 ± 8.33 tokens/s over 3 repetitions, a spread too wide to call a settled number. Even with that spread, this mixture-of-experts model generated far faster than the dense Llama 3.3 70B on the same box: means of 29.15 against 4.55 tokens/s."
---

{{< dgx-offer-active >}}
<div id="dgx-offer" data-cta="dgx-fit-atf-cta" style="margin:18px 0 24px;padding:18px 20px;background:rgba(74,222,128,.08);border:2px solid rgba(74,222,128,.5);border-radius:12px">
  <p style="font-size:16px;font-weight:800;color:#f0f0f8;margin:0 0 12px;line-height:1.45">Skip the 128 GB OOM guesswork: get tested GB10 model-fit configs, memory budget worksheet &amp; 9 OOM playbooks — <span style="color:#4ade80">$47</span> <span style="color:var(--muted);font-weight:600;text-decoration:line-through">$79</span> with code <code style="background:rgba(74,222,128,.16);color:#bbf7d0;padding:2px 6px;border-radius:5px">NEWYEAR40</code>.</p>
  <div style="display:flex;flex-wrap:wrap;align-items:center;gap:12px">
    <a href="https://slashmaster6.gumroad.com/l/bppdqp/NEWYEAR40?utm_source=blog&amp;utm_medium=cta&amp;utm_campaign=dgx-spark-which-llms-fit-128gb-atf" target="_blank" rel="noopener" data-track="dgx-spark-which-llms-fit-128gb-atf" style="display:inline-block;padding:11px 22px;background:#4ade80;color:#06140b;border-radius:10px;text-decoration:none;font-weight:700;font-size:14px">Get the GB10 Fit &amp; Deployment Kit ($47) →</a>
    <span style="font-size:12.5px;color:var(--muted)">Code NEWYEAR40 auto-applied · Ends Jan 3, 23:59 UTC · 30-day refund</span>
  </div>
</div>
{{< /dgx-offer-active >}}

<div id="gb10-starter-top" style="margin:0 0 24px;padding:14px 20px;background:rgba(74,222,128,.04);border:1px solid rgba(74,222,128,.35);border-radius:12px;display:flex;flex-wrap:wrap;align-items:center;gap:12px">
  <a href="https://slashmaster6.gumroad.com/l/gb10-starter?utm_source=blog&amp;utm_medium=cta&amp;utm_campaign=gb10_starter19" target="_blank" rel="noopener" data-track="gb10-starter19-atf" style="display:inline-block;padding:9px 18px;border:2px solid #4ade80;color:#4ade80;border-radius:10px;text-decoration:none;font-weight:700;font-size:14px">GB10 Starter Tier: $19 →</a>
  <span style="font-size:13.5px;color:var(--muted);flex:1 1 260px">Running one model at a time? Tested Ollama, vLLM and llama.cpp configs, this fit table as CSV, and a memory checker.</span>
</div>

**Short answer:** All seven configurations we loaded on our DGX Spark fit. Four llama.cpp models from 4B to 20B (Qwen3-4B Q4_K_M, Qwen3-8B Q4_K_M and Q8_0, gpt-oss-20b MXFP4) loaded and ran **beside** our resident Qwen3.8-27B NVFP4 production model, which itself serves a 131,072-token context on SGLang. Two larger models also fit with the production model paused: Llama 3.3 70B Q4_K_M (39.59 GiB file, peak 46,221 MiB on GPU) and gpt-oss-120b MXFP4 (59.02 GiB file, peak 61,177 MiB). The fastest small model was the mixture-of-experts gpt-oss-20b at 71.4 tokens/s; the 120b MoE prefilled at 591.34 tokens/s and generated at 29.15 ± 8.33 tokens/s (a noisy result, see below), while the dense 70B prefilled at 286.33 tokens/s but generated at only 4.55 tokens/s. Every number below comes from one DGX Spark on 2026-12-23. Raw logs are linked at the bottom of the page. Anything we did not measure still says **not tested**.

Most "what fits on a DGX Spark" pages multiply parameters by bits and stop there. That gives you a weight size. It does not tell you whether the model loads beside everything else on the box, how much memory it really takes at your context length, or how fast it runs once the context fills up. This page records those four things per model: load result, peak memory, prompt-processing speed and generation speed, each at two context depths.

It is the measured companion to our [GB10 local LLM server checklist](/blog/gb10-local-llm-server-checklist/). The checklist explains how to budget memory and run a server. This page shows what actually fit on our box. If you are still deciding whether to buy one, our [DGX Spark vs cloud API cost comparison](/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/) works out when the hardware pays for itself.

## Hardware and software tested

| Item | Value (from the raw logs) |
|---|---|
| System | NVIDIA DGX Spark (OEM "AI TOP ATOM"), GB10, aarch64 |
| Memory | `free -g` total **121** GiB; 15 GiB swap |
| OS | Ubuntu 24.04.4 LTS, DGX OS build 7.4.0 (OTA 7.5.0), kernel 6.17.0-1029-nvidia |
| Driver / CUDA | NVIDIA driver 580.173.02, CUDA 13.0 (nvcc V13.0.88) |
| llama.cpp | built from source, commit `d7d2761` (2026-12-23), CUDA backend, `CMAKE_CUDA_ARCHITECTURES=121` |
| SGLang | container `qwen38-dflash2:v1.2.2` (SGLang dev build `g561c8f3`, torch 2.13.0+cu130) |

## DGX Spark 128GB fit table: 4B to 120B, measured

"Peak memory" is the memory `nvidia-smi` attributed to the model process, sampled every 0.5 s during the run. On a unified-memory GB10 that comes from the same pool as host RAM.

| Model | Type | Quant · file size | Runtime | Load | Peak memory (MiB) | Prefill tok/s (short / long) | Generation tok/s (short / long) | Verdict |
|---|---|---|---|---|---|---|---|---|
| Qwen3-4B | dense | Q4_K_M · 2.32 GiB | llama.cpp `d7d2761` | loaded (2.0–2.6 s) | 5,476 bench peak · 3,799 @ 8k ctx · 7,279 @ 32k ctx | 3,885 ± 546 / 2,027 ± 310 | 57.8 ± 0.8 / 39.4 ± 0.4 | **Fits** |
| Qwen3-8B | dense | Q4_K_M · 4.68 GiB | llama.cpp `d7d2761` | loaded (3.1–4.1 s) | 7,553 bench peak · 5,902 @ 8k ctx · 9,382 @ 32k ctx | 1,730 ± 326 / 1,607 ± 23 | 36.9 ± 2.2 / 26.1 ± 2.5 | **Fits** |
| Qwen3-8B | dense | Q8_0 · 8.11 GiB | llama.cpp `d7d2761` | loaded (6.1–6.7 s) | 10,768 bench peak · 9,117 @ 8k ctx · 12,597 @ 32k ctx | 2,709 ± 83 / 1,731 ± 6 | 27.8 ± 0.1 / 20.0 ± 0.3 | **Fits** |
| gpt-oss-20b | MoE | MXFP4 · 11.27 GiB | llama.cpp `d7d2761` | loaded (8.6–8.7 s) | 12,050 bench peak · 11,444 @ 8k ctx · 12,044 @ 32k ctx | 3,499 ± 602 / 2,938 ± 2 | 71.4 ± 5.2 / 66.5 ± 0.5 | **Fits** |
| Qwen3.8-27B (+ DFlash2 draft model) | dense, hybrid attention | NVFP4 · 17.9 GB on disk | SGLang `g561c8f3` | loaded (main weights in 127 s) | 64,519 (62,985 scheduler + 1,534 launcher), with `--mem-fraction-static 0.75` and a 131,072-token context | 1,637 [1,083–1,701] / 1,801 [1,123–1,803] | 20.8 [19.1–21.1] / 21.5 [19.1–22.7] | **Fits** (131k context) |
| Llama 3.3 70B | dense | Q4_K_M · 39.59 GiB | llama.cpp `d7d2761` | loaded (9.1–21.3 s) | 46,221 bench peak · 42,959 @ 8k ctx · 50,663 @ 32k ctx | 286.33 ± 0.34 / 225.26 ± 0.08 | 4.55 ± 0.01 / 4.12 ± 0.01 | **Fits** † |
| gpt-oss-120b | MoE | MXFP4 · 59.02 GiB | llama.cpp `d7d2761` | loaded (60.7–63.2 s) | 61,177 bench peak · 60,451 @ 8k ctx · 61,339 @ 32k ctx | 591.34 ± 2.68 / 506.21 ± 3.64 | 29.15 ± 8.33 / 35.69 ± 15.10 | **Fits** † |

<div id="gb10-starter-table" style="margin:0 0 24px;padding:14px 20px;background:rgba(74,222,128,.04);border:1px solid rgba(74,222,128,.35);border-radius:12px;display:flex;flex-wrap:wrap;align-items:center;gap:12px">
  <a href="https://slashmaster6.gumroad.com/l/gb10-starter?utm_source=blog&amp;utm_medium=cta&amp;utm_campaign=gb10_starter19" target="_blank" rel="noopener" data-track="gb10-starter19-table" style="display:inline-block;padding:9px 18px;border:2px solid #4ade80;color:#4ade80;border-radius:10px;text-decoration:none;font-weight:700;font-size:14px">Get the configs for $19 →</a>
  <span style="font-size:13.5px;color:var(--muted);flex:1 1 260px">The table above is free. The Starter Tier adds the config files we ran with Ollama, vLLM and llama.cpp, plus a script that checks a model from this table against the memory free on your box.</span>
</div>

**How to read the speed columns:**

- **llama.cpp rows:** `llama-bench` results, mean ± standard deviation over 3 repetitions. Prefill is `pp2048`, generation is `tg128`. The "long" columns are measured after 16,384 tokens already sit in the KV cache (`-d 16384`).
- **SGLang row:** median of 3 streamed requests, with the min–max range in brackets. Prefill = prompt tokens ÷ time to first token; generation = output tokens ÷ streaming time, with 256 output tokens. "Short" is an ~850-token prompt and "long" is an ~12,100-token prompt.
- **† Rows with the production SGLang service stopped.** The 70B and 120B rows were measured after stopping `sglang-qwen38` (the 27B production model) so the full 121 GiB pool was free; the service was restarted afterwards and health-checked. The four smaller rows above were measured with the 27B model still resident.
- **Method for the † rows:** llama.cpp commit `d7d2761`, `llama-bench -ngl 99 -fa 1 -p 2048 -n 128 -d 0,16384 -r 3`, then `llama-server -ngl 99 -fa on` at `-c 8192` and `-c 32768`. Measured 2026-12-23 between 15:27 and 15:40 UTC. Both GGUF files were checked against the Hugging Face size and sha256 before the runs.
- **The gpt-oss-120b generation numbers are noisy.** `tg128` was 29.15 ± 8.33 tok/s (a standard deviation of about 29% of the mean over 3 repetitions) and 35.69 ± 15.10 at 16k depth. That the deep-context figure is *higher* is inside that noise, not a real speed-up. The two single 64-token load-test completions read 19.81 tok/s (8k context) and 51.50 tok/s (32k context). Treat the 120b decode speed as unsettled until a longer re-run. Prefill was stable (± 2.68 and ± 3.64).

## Verdicts

- **Fits:** the model loaded and ran at every context we tried: 8,192 and 32,768 tokens in the load test plus 16,384 tokens of depth in the benchmark for the llama.cpp rows, and the 131,072-token configured context for the SGLang row. The llama.cpp models did this **beside** the resident 27B production model, with host `MemAvailable` between 10,530 and 25,671 MiB during and just before the runs. The two † rows (Llama 3.3 70B and gpt-oss-120b) were measured with the production model stopped.
- **Fits with short context:** the model loaded only at the smaller context we tried. No model in this run landed here.
- **Does not fit:** the model failed to load at the smallest context we tried. No model in this run landed here.
- **Not tested:** we did not run it. See below.

Every model we actually loaded, from 4B to 120B, fits. That is the honest result. The 70B-dense / ~120B-MoE boundary is now measured: Llama 3.3 70B Q4_K_M and gpt-oss-120b MXFP4 both loaded and ran on this box (with the production SGLang model paused during the runs), peaking at 46,221 MiB and 61,177 MiB respectively. What remains untested in this table is FP8-on-vLLM, not a size limit. vLLM also sizes memory differently from llama.cpp: it reserves a fraction of the whole pool up front, and our [vLLM on GB10 memory breakdown](/blog/vllm-dgx-spark-gb10/) shows what a fraction of 0.25 takes in GiB.

## What the numbers say

- **A mixture-of-experts model was the fastest one we ran.** gpt-oss-20b generated 71.4 tokens/s against 36.9 for Qwen3-8B Q4_K_M, although its file is 2.4× larger (11.27 vs 4.68 GiB). On a bandwidth-bound box, what counts is the bytes read per token, not the file size.
- **Context depth costs dense models about a third of their decode speed.** After 16,384 tokens of context, generation fell 32% for Qwen3-4B (57.8 → 39.4 tok/s) and 29% for Qwen3-8B (36.9 → 26.1). gpt-oss-20b lost only 7% (71.4 → 66.5).
- **Memory also grows with context, at different rates per model.** Going from an 8,192 to a 32,768-token context added 3,480 MiB for both Qwen3-4B and Qwen3-8B. Their KV cache per token is the same size, so the 4B model saves you weights but not context memory. gpt-oss-20b added only 600 MiB for the same jump.
- **The 27B production model holds its speed at long prompts.** With speculative decoding, Qwen3.8-27B NVFP4 generated a median 20.8 tok/s with an ~850-token prompt and 21.5 tok/s with an ~12,100-token prompt.
- **Most of the 27B model's memory is reservation, not weights.** The NVFP4 weights loaded with 18.79 GB of memory use, per the SGLang log. `nvidia-smi` attributes 64,519 MiB to the process because SGLang pre-allocates the KV cache for 524,288 tokens (FP8 for the main model, BF16 for the draft model) up front.
- **Q8 costs a quarter of decode speed against Q4 on the same 8B model.** Qwen3-8B Q8_0 generated 27.8 tok/s against 36.9 for Q4_K_M, with an empty context. Its file is 8.11 GiB against 4.68, and at a 32,768-token context it held 12,597 MiB against 9,382. Q8 prefill was *higher* (2,709 against 1,730 tok/s). The Q4 prefill result also had a wide spread (± 326), which fits a GPU shared with the production model, so do not read too much into the prefill gap.
- **A 70B dense model fits, but slowly.** Llama 3.3 70B at Q4_K_M (42,520,398,816 B, 39.59 GiB on disk) peaked at just 46,221 MiB on GPU — comfortable inside 121 GiB — and loaded in only 9.1–21.3 s. Prefill held up well (286.33 t/s with an empty context, 225.26 t/s at 16,384-token depth), but dense decoding is the slow path: 4.55 t/s with an empty context and 4.12 t/s at depth. That is about 0.22 s per token, usable for batch work but slow for interactive chat.
- **The 120B MoE is the biggest model we have fit to this box.** gpt-oss-120b MXFP4 (63,387,346,208 B, 59.02 GiB on disk, 116.83 B parameters per llama-bench) peaked at 61,177 MiB on GPU while leaving 29,032 MiB of host memory available. Loading took 60.7–63.2 s; prefill ran at 591.34 t/s with an empty context and 506.21 t/s at 16k depth, and 32k-context serving held 61,339 MiB. Generation was 29.15 ± 8.33 t/s with an empty context and 35.69 ± 15.10 t/s at 16k depth, and the single load-test requests read 19.81 t/s (8k) and 51.50 t/s (32k). That spread is too wide to rank it precisely against the 27B production model's 20.8 t/s median, which was also measured on a different runtime and box state. We report it as measured, not averaged away.

## Method

1. **Box state.** We did not clear the machine for a lab run. Our production model, Qwen3.8-27B NVFP4 on SGLang, stayed resident for the SGLang row and the four smaller llama.cpp rows, and so did a ComfyUI process that held about 17.4 GiB. Everything else had to fit in what was left. That makes this a realistic "second model on a working server" test. Speeds may be a little lower than on an idle box because the GPU and memory bandwidth were shared. **Exception († rows):** for the Llama 3.3 70B and gpt-oss-120b runs, the production SGLang service was stopped first (`memory-after-stop` shows 72,707 MiB free plus the ~17.1 GiB ComfyUI residue), then restarted afterward and health-checked (a 200-status completion was verified before closing the session).
2. **Inventory.** We saved `free -g`, `nvidia-smi`, `/etc/os-release`, `nvcc --version` and the driver version before any run.
3. **llama.cpp models.** We downloaded GGUF files from the publishers' Hugging Face repos and ran `llama-bench -ngl 99 -fa 1 -p 2048 -n 128 -d 0,16384 -r 3`. A sampler logged per-process GPU memory and host `MemAvailable` every 0.5 s.
4. **Load test at two context sizes.** We started `llama-server` with `-c 8192` and then `-c 32768`, waited for `/health`, recorded the process memory, ran one 64-token completion and stopped the server.
5. **SGLang model.** We sent three streamed `/v1/chat/completions` requests per prompt size. Each prompt started with a unique nonce so the radix cache could not reuse an earlier prefix. We used `ignore_eos` so every reply had exactly 256 tokens. Load time and KV-cache size come from the service's own journal for its most recent start.
6. **No estimates.** If a cell was not measured, it says *not tested*. We did not fill any gap from a spec sheet or a parameters × bits formula.

One run failed and we kept it: the first `llama-bench` launch aborted in `ggml_cuda_init` with `CUDA error: out of memory`, and the immediate retry worked. The log is in the measurement set.

## Not tested (yet), and why

- **70B dense and ~120B MoE are now measured** — see the two new rows in the fit table above. The Q4 GGUF files are tens of GB each, and Hugging Face downloads on this box ran at about 10 MB/s, so they took real wall-clock time to fetch; we also had to stop the production model before loading them. Both loaded and ran cleanly once the production model was stopped.
- **FP8 / NVFP4 checkpoints of the llama.cpp models on vLLM.** Not tested in this table, because vLLM was not installed on the box for this run. vLLM has since been measured on the same GB10: see [vLLM on DGX Spark (GB10): Docker command, memory and measured tok/s](/blog/vllm-dgx-spark-gb10/) for Qwen3-4B BF16 against the llama.cpp Q4_K_M row above, plus an [AWQ 4-bit run](/blog/vllm-dgx-spark-gb10/#awq-4-bit).
- **Ollama.** Not tested in this table. We have since measured Qwen3-4B on Ollama, llama.cpp and vLLM on the same GB10: see [Ollama vs vLLM on DGX Spark](/blog/dgx-spark-ollama-vs-vllm/).

If you need sizing math for those rows today, section 3 of the [GB10 checklist](/blog/gb10-local-llm-server-checklist/) has the weights-plus-KV-cache worksheet. Treat it as a plan, not a measurement.

## How to reproduce on your own Spark

```bash
# build llama.cpp for GB10 (sm_121)
git clone --depth 1 https://github.com/ggml-org/llama.cpp && cd llama.cpp
export CUDACXX=/usr/local/cuda/bin/nvcc
cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=121 -DCMAKE_BUILD_TYPE=Release
cmake --build build -j 12 --target llama-bench llama-server

# two context depths, three repetitions
./build/bin/llama-bench -m model.gguf -ngl 99 -fa 1 -p 2048 -n 128 -d 0,16384 -r 3 -o md

# while it runs, in a second shell: memory attributed to the process
watch -n 0.5 'nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader; grep MemAvailable /proc/meminfo'
```

If `cmake` reports `No CMAKE_CUDA_COMPILER could be found`, `nvcc` is not on your `PATH`. Export `CUDACXX` as shown. That error stopped our first build.

## Raw logs

Every number in the fit table comes from one of these files. We redacted the API key, the system serial number and the GPU UUID and changed nothing else.

- System: [free -g](/gb10-measurements/2026-12-23/free-g.txt) · [nvidia-smi](/gb10-measurements/2026-12-23/nvidia-smi.txt) · [OS, driver and CUDA versions](/gb10-measurements/2026-12-23/os-driver-versions.txt)
- Qwen3-4B Q4_K_M: [llama-bench](/gb10-measurements/2026-12-23/qwen3-4b-q4_k_m-llamacpp.txt) · [load test](/gb10-measurements/2026-12-23/qwen3-4b-q4_k_m-load-ctx.txt)
- Qwen3-8B Q4_K_M: [llama-bench](/gb10-measurements/2026-12-23/qwen3-8b-q4_k_m-llamacpp.txt) · [load test](/gb10-measurements/2026-12-23/qwen3-8b-q4_k_m-load-ctx.txt) · [failed first attempt (CUDA init OOM)](/gb10-measurements/2026-12-23/qwen3-8b-q4_k_m-llamacpp.attempt1-cuda-init-oom.txt)
- Qwen3-8B Q8_0: [llama-bench](/gb10-measurements/2026-12-23/qwen3-8b-q8_0-llamacpp.txt) · [load test](/gb10-measurements/2026-12-23/qwen3-8b-q8_0-load-ctx.txt)
- gpt-oss-20b MXFP4: [llama-bench](/gb10-measurements/2026-12-23/gpt-oss-20b-mxfp4-llamacpp.txt) · [load test](/gb10-measurements/2026-12-23/gpt-oss-20b-mxfp4-load-ctx.txt)
- Qwen3.8-27B NVFP4 on SGLang: [bench and service journal](/gb10-measurements/2026-12-23/qwen3.8-27b-nvfp4-sglang.txt)
- Llama 3.3 70B Q4_K_M: [llama-bench](/gb10-measurements/2026-12-23/llama-3.3-70b-q4_k_m-llamacpp.txt) · [load test](/gb10-measurements/2026-12-23/llama-3.3-70b-q4_k_m-load-ctx.txt)
- gpt-oss-120b MXFP4: [llama-bench](/gb10-measurements/2026-12-23/gpt-oss-120b-mxfp4-llamacpp.txt) · [load test](/gb10-measurements/2026-12-23/gpt-oss-120b-mxfp4-load-ctx.txt)
- Verification and evidence: [GGUF checksums (both OK)](/gb10-measurements/2026-12-23/checksums.txt) · [sglang status before bench](/gb10-measurements/2026-12-23/sglang-qwen38-status-before.txt) · [host memory after stopping sglang](/gb10-measurements/2026-12-23/memory-after-stop.txt) · [brain health check after restart](/gb10-measurements/2026-12-23/brain-health-check.txt)
- Scripts: [bench_openai.py](/gb10-measurements/2026-12-23/bench_openai.py.txt) · [run_llama_bench.sh](/gb10-measurements/2026-12-23/run_llama_bench.sh.txt) · [load_test.sh](/gb10-measurements/2026-12-23/load_test.sh.txt)

## Related reading

- [Deploy Qwen4-35B-A3B on a DGX Spark](/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/): Basalt install, config and systemd unit, with 18 measured cases against SGLang
- [GB10 local LLM server: a DGX Spark setup checklist](/blog/gb10-local-llm-server-checklist/): memory budget, serving stack, systemd, readiness probe
- [vLLM on DGX Spark (GB10)](/blog/vllm-dgx-spark-gb10/): the pinned NGC container, `--gpu-memory-utilization` in GiB, single-stream and concurrent tok/s
- [Ollama vs vLLM on DGX Spark (GB10)](/blog/dgx-spark-ollama-vs-vllm/): one model, three serving stacks, 1, 4 and 8 concurrent requests
- [Docker vs systemd on a GB10: reboots, logs and GPU memory](/blog/docker-vs-systemd-gb10/)
- [One GPU box, four workloads](/blog/one-gpu-box-multiple-workloads/): sharing the pool with other jobs
- [Plan model load time so the server comes up predictably](/blog/plan-model-load-time/)
- [Self-hosting AI models in 2026: the complete local LLM and DGX Spark guide](/blog/self-hosting-llm-dgx-spark-complete-guide/)
