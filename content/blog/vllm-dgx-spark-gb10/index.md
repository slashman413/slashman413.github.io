---
title: "vLLM on DGX Spark (GB10): Docker Setup, Qwen3-4B & Qwen4-35B-A3B Benchmarks"
seo_title: "vLLM on DGX Spark (GB10): Docker Setup & Qwen 35B / 4B tok/s"
description: "vLLM on DGX Spark (GB10), measured: working Docker commands, unified-memory sizing, and tok/s at 1–16 users for Qwen3-4B (BF16, AWQ) and Qwen4-35B-A3B (AWQ 4-bit)."
date: "2026-12-25T21:00:00+08:00"
lastmod: "2027-01-01T02:20:00+08:00"
draft: false
slug: "vllm-dgx-spark-gb10"
author: "Wayne Chang"
tags: ["vllm", "gb10", "dgx-spark", "local-llm", "docker", "benchmark", "qwen"]
keywords: ["dgx spark vllm", "vllm dgx spark", "gb10 vllm", "spark vllm docker", "vllm on dgx spark", "dgx spark vllm playbook", "vllm gpu-memory-utilization unified memory", "vllm awq dgx spark", "qwen3-4b-awq vllm", "qwen4-35b-a3b vllm dgx spark"]
faq:
  - q: "Does vLLM run on a DGX Spark?"
    a: "Yes. On our GB10 (DGX OS 7.4, driver 580.173.02), NVIDIA's NGC container nvcr.io/nvidia/vllm:26.12-py3 (arm64) ran Qwen3-4B with no source build and no patches. Inside the container it reports vLLM 0.35.0+5f81e324.dev, torch 2.16.0a0 (nv26.12), CUDA 13.5 and compute capability (12, 1), which is sm_121. We measured it on 2026-12-25."
  - q: "What docker command runs vLLM on a DGX Spark?"
    a: "docker run -d --name vllm --gpus all --shm-size=8g -p 127.0.0.1:8010:8000 -v ~/models:/models nvcr.io/nvidia/vllm:26.12-py3 vllm serve /models/Qwen3-4B --served-model-name qwen3-4b --gpu-memory-utilization 0.25 --max-model-len 32768. NVIDIA's examples use --ipc=host. Our Docker daemon has an authorization policy that rejects host namespaces for unprivileged users, so we used --shm-size=8g, which vLLM documents as the alternative."
  - q: "What should --gpu-memory-utilization be on a DGX Spark?"
    a: "It is a fraction of the whole 121.63 GiB unified pool vLLM sees, not of a separate VRAM. 0.25 asked for 30.41 GiB. vLLM used 7.43 GiB for weights and non-torch memory and 1.71 GiB for peak activations, gave 21.27 GiB to the KV cache (154,880 tokens), and nvidia-smi attributed 31,007 MiB to the engine. Host MemAvailable dropped by about 33 GiB. Size the fraction to what is actually free beside your other processes, not to 0.9."
  - q: "How fast is vLLM on a DGX Spark?"
    a: "Qwen3-4B in BF16, one user, decoded a median 21.1 tokens/s with a ~740-token prompt and 18.4 tokens/s with a ~9,500-token prompt. Prefill ran at about 4,700 to 5,500 tokens/s. With vllm bench serve (1,024 tokens in, 256 out), output throughput was 20.65 tokens/s at 1 concurrent request, 95.74 at 4, and 260.22 at 16."
  - q: "Does vLLM run AWQ 4-bit models on a DGX Spark?"
    a: "Yes. The same NGC 26.12 container ran Qwen/Qwen3-4B-AWQ with no extra flags on our GB10. In the 2026-12-27 test (512 tokens in, 256 out, median of five runs) it decoded 66.4 tok/s for one user, against 21.4 for BF16, and produced 386.5 tok/s in total at 8 simultaneous requests, against 181.4. The weights took 2.5 GiB of memory. We did not compare answer quality."
  - q: "Is vLLM faster than llama.cpp on a DGX Spark?"
    a: "It depends on quantization and concurrency. In our matched 2026-12-27 same-harness test on Qwen3-4B (512 in, 256 out, median of five runs), at 4-bit precision vLLM AWQ slightly edged out llama.cpp Q4_K_M for one user (66.4 vs 65.9 tok/s) and led at 4 requests (232.2 vs 222.6 tok/s) and 8 requests (386.5 vs 342.8 tok/s, +13%). At matched BF16 precision, llama.cpp was faster for one user (28.2 vs 21.4 tok/s), while vLLM pulled ahead at 4 requests (97.8 vs 93.7 tok/s) and 8 requests (181.4 vs 164.5 tok/s, +10%)."
  - q: "Does vLLM run Qwen4-35B-A3B on a DGX Spark?"
    a: "Yes, with vllm/vllm-openai:nightly (vLLM 0.36.0rc1.dev1215+gc314ea5e6, transformers 5.27.1), not NGC 26.12-py3 (which rejects qwen4_moe). Serving Mohammed-nabulsi/Qwen4-35B-A3B-AWQ-W4A16 (4-bit AWQ, FP8 KV cache, disk-offloaded PLE table, --language-model-only) on our GB10 decoded 38.67–40.18 tok/s single-stream and scaled to 228.15 aggregate output tok/s at 16 concurrent requests, peaking at 52,264 MiB GPU memory."
  - q: "Does MTP speculative decoding speed up Qwen4-35B-A3B on vLLM on a DGX Spark?"
    a: "For one user, yes. On our GB10 on 2027-01-01, MTP with 3 speculative tokens raised output from 39.55 to 51.78 tok/s (+31%). At 4 and 8 concurrent users it did not help: 106.48 vs 112.25 tok/s and 159.29 vs 164.09 tok/s with MTP off. Draft acceptance was 34.5% to 46.1% in those tests."
  - q: "How long does vLLM take to start on a DGX Spark?"
    a: "From docker run to /health returning 200 took 166.9 s for Qwen3-4B. Loading the 7.49 GiB of weights took only 2.91 s. Most of the startup went into torch.compile (9.40 s) and CUDA graph capture (38 s and then 76 s). The engine's own init line reported 135.95 s."
---

**Short answer:** vLLM runs on a DGX Spark without a source build. On our GB10, NVIDIA's NGC container `nvcr.io/nvidia/vllm:26.12-py3` (sm_121) ran `Qwen3-4B` in BF16 (**21.1 tok/s** for 1 user, **260.22 tok/s** at 16 users) and AWQ 4-bit (**66.4 tok/s** for 1 user, **386.5 tok/s** at 8 users). For a production-size 35B MoE model, **`Qwen4-35B-A3B` requires `vllm/vllm-openai:nightly`** (NGC `26.12-py3` rejects `qwen4_moe`): serving the 4-bit AWQ checkpoint (`Mohammed-nabulsi/Qwen4-35B-A3B-AWQ-W4A16`) with FP8 KV cache and disk-offloaded PLE embeddings decoded **38.67–40.18 tok/s** single-stream (**3,779–4,573 tok/s** prefill) and reached **228.15 output tok/s** at 16 concurrent requests while peaking at **52,264 MiB** beside our resident services. Every number comes from one GB10 (2026-12-25, 2026-12-27, and 2027-01-01). The raw CSVs and logs are linked at the bottom.

Most "vLLM on DGX Spark" pages hand you a command from a nightly tag or a 2025 forum build, and stop when the server starts. On a unified-memory box the questions come after that. How much of the pool does `--gpu-memory-utilization` actually take? Does vLLM start beside the other things already running? How fast is it for one user, and for several? This page measures those answers on a working server rather than on an empty lab box.

It belongs to a set. The [GB10 local LLM server checklist](/blog/gb10-local-llm-server-checklist/) covers memory budgeting, systemd and readiness checks. The [DGX Spark 128 GB fit table](/blog/dgx-spark-which-llms-fit-128gb/) measures seven models on llama.cpp and SGLang. This page adds the vLLM numbers that the fit table marked "not tested".

## Hardware and software tested

| Item | Value (from the raw logs) |
|---|---|
| System | NVIDIA DGX Spark (OEM "AI TOP ATOM"), GB10, aarch64 |
| Memory | 121.63 GiB visible to vLLM ("Free memory on device (62.4/121.63 GiB) on startup") |
| OS / driver | Ubuntu 24.04.4 LTS, DGX OS 7.4.0, kernel 6.17.0-1029-nvidia, driver 580.173.02 |
| Container | `nvcr.io/nvidia/vllm:26.12-py3`, arm64, digest `sha256:d67a0f152ac297159c7063a5b958beb7958b5c620b25e2a477ac63c98146da38`, 40.1 GB on disk |
| Inside the container | vLLM `0.35.0+5f81e324.dev`, torch `2.16.0a0+cba4a42aa4.nv26.12`, CUDA 13.5, `torch.cuda.get_device_capability()` = `(12, 1)` |
| Model | `Qwen/Qwen3-4B`, BF16 safetensors, 7.49 GiB checkpoint |
| Also resident | our production LLM server (27,266 MiB per `nvidia-smi`) and a ComfyUI process; vLLM had to fit beside them |

## The command that worked

```bash
docker pull nvcr.io/nvidia/vllm:26.12-py3     # arm64 manifest, ~11.5 GB download, 40.1 GB unpacked

docker run -d --name vllm --gpus all --shm-size=8g \
  -p 127.0.0.1:8010:8000 \
  -v ~/models:/models \
  nvcr.io/nvidia/vllm:26.12-py3 \
  vllm serve /models/Qwen3-4B \
    --served-model-name qwen3-4b \
    --gpu-memory-utilization 0.25 \
    --max-model-len 32768 \
    --host 0.0.0.0 --port 8000

# ready when this returns 200
until curl -sf http://127.0.0.1:8010/health; do sleep 2; done
```

Notes from the run:

- **`--ipc=host` was rejected on our box.** The first `docker run` failed with `authorization denied by host security policy: host namespace flag '--ipc=host' is prohibited for unprivileged user`. That error comes from our Docker authorization policy, not from the Spark itself. vLLM needs a large shared-memory segment, and `--shm-size=8g` gives it one without a host namespace. If your daemon allows it, `--ipc=host` works as well. The failed attempt's log is in the raw logs.
- **Bind to `127.0.0.1`.** The port mapping keeps the server off the LAN. If other machines need it, add `--api-key` and use a reverse proxy. The [checklist's lock-down section](/blog/gb10-local-llm-server-checklist/) covers this.
- **We did no source build and no `TORCH_CUDA_ARCH_LIST` patching.** The 2025 forum threads that build vLLM for sm_121 by hand, and hit `cutlass_scaled_mm` and Triton PTXAS errors, describe images older than this one. Pin a dated NGC tag rather than a nightly so you can repeat the result.

## Quick run: Qwen3-4B with AWQ 4-bit {#awq-4-bit}

If you want speed from a small model, start with the 4-bit checkpoint instead. It uses the same container and the same flags. Only the model path changes, and vLLM reads the AWQ settings from the checkpoint, so there is no `--quantization` flag to add.

```bash
# 1. download the exact revision we measured
hf download Qwen/Qwen3-4B-AWQ \
  --revision 74d4bd2bd4bff9cafc9345221320bffb08b406a3 \
  --local-dir ~/models/Qwen3-4B-AWQ

# 2. serve it (remove the BF16 container first if it is still running: docker rm -f vllm)
docker run -d --name vllm --gpus all --shm-size=8g \
  -p 127.0.0.1:8010:8000 \
  -v ~/models:/models \
  nvcr.io/nvidia/vllm:26.12-py3 \
  vllm serve /models/Qwen3-4B-AWQ \
    --served-model-name qwen3-4b \
    --gpu-memory-utilization 0.25 \
    --max-model-len 32768 \
    --host 0.0.0.0 --port 8000

# 3. wait for it, then ask something
until curl -sf http://127.0.0.1:8010/health; do sleep 2; done
curl -s http://127.0.0.1:8010/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model": "qwen3-4b",
  "messages": [{"role": "user", "content": "Explain unified memory in two sentences."}],
  "max_tokens": 256,
  "chat_template_kwargs": {"enable_thinking": false}
}'
```

We measured both checkpoints on 2026-12-27 with one client and one prompt set: 512 tokens in, 256 out, three warmup runs, then the median of five.

| Qwen3-4B on vLLM, same test | BF16 | AWQ 4-bit | AWQ vs BF16 |
|---|---|---|---|
| 1 user, decode | 21.4 tok/s | **66.4 tok/s** | 3.1× |
| 4 requests, total | 97.8 tok/s | **232.2 tok/s** | 2.4× |
| 8 requests, total | 181.4 tok/s | **386.5 tok/s** | 2.1× |
| Median time to first token, 1 / 4 / 8 requests | 92 / 344 / 521 ms | 98 / 351 / 509 ms | about level |
| `docker run` to ready | 134.0 s | 131.6 s | about level |
| `nvidia-smi` for the engine at fraction 0.25 | 32,081 MiB | 29,221 MiB | set by the fraction, not the weights |

The AWQ server log shows where the saved memory goes. Loading the model took 2.5 GiB, and the KV cache got **24.51 GiB, or 178,432 tokens** (5.45 full 32,768-token requests). The BF16 run described below had room for 154,880. So at the same fraction, 4-bit weights buy you speed and context, not a smaller process. To make the process smaller, lower the fraction. We have not measured AWQ below 0.25.

Before you rely on these numbers:

- **The BF16 single-user figure looks low.** Each BF16 request ran at about 25 tok/s when four ran together, and we have not found out why. That makes 3.1× the least certain ratio in the table.
- **We measured speed, not quality.** Compare BF16 and AWQ answers on your own prompts.
- **Not measured with AWQ:** 16 requests, long prompts, and any model larger than 4B.
- **Our production model server stayed loaded** during the runs. Its log shows no requests in that window.

[Ollama vs vLLM on DGX Spark](/blog/dgx-spark-ollama-vs-vllm/) puts the same runs next to llama.cpp and Ollama.

## What `--gpu-memory-utilization` means on unified memory

On a discrete GPU the fraction applies to VRAM. On a GB10 it applies to the **whole shared pool**, so `0.9` would try to take memory that your OS and every other process need. Here is what vLLM's startup log reported for `0.25` with the BF16 model:

| Startup log line | Value |
|---|---|
| Pool visible to vLLM / free at startup | 121.63 GiB / 62.4 GiB |
| Desired GPU memory (0.25 × pool) | **30.41 GiB** |
| Weights + non-torch memory | 7.43 GiB (model loading took 7.56 GiB, in 5.71 s) |
| Peak activation | 1.71 GiB |
| KV cache | **21.27 GiB = 154,880 tokens**, "maximum concurrency for 32,768 tokens per request: 4.73x" |
| `nvidia-smi` for `VLLM::EngineCore` | 31,007 MiB after load, 31,009 MiB peak (sampled every 0.5 s) |
| Host `MemAvailable` | 65.3 GiB before `docker run` → 32.5 GiB after load (lowest reading during the run: 31.5 GiB) |

Three practical rules follow:

1. **Set the fraction from what is free, not from the 128 GB label.** 0.25 on this box is about 30 GiB. Check `free -g` first. vLLM refuses to start if the free memory is less than the amount you asked for.
2. **The KV cache is whatever is left.** Weights and activations come off the top, and the remainder sets how many tokens fit at once. 21.27 GiB was enough for 154,880 tokens of Qwen3-4B, or 4.73 full 32k-token requests.
3. **Recent vLLM can give you an exact number.** The log suggested `--kv-cache-memory=28524375552` (26.57 GiB) to fill the requested 30.41 GiB exactly, now that CUDA-graph memory is profiled. That is easier to reason about on a shared box than a fraction.

## Measured speed: one user

Three streamed `/v1/chat/completions` requests per prompt size, 256 output tokens each (`ignore_eos`), temperature 0, thinking disabled. Each prompt starts with a unique nonce so the prefix cache cannot reuse earlier work.

| Prompt | Prompt tokens | Time to first token | Prefill tok/s (median) | Generation tok/s per run | Generation (median) |
|---|---|---|---|---|---|
| short | 724–743 | 0.131–0.186 s | 5,507 | 21.1 · 21.1 · 20.3 | **21.1** |
| long | 9,472–9,518 | 1.996–2.038 s | 4,672 | 18.5 · 17.6 · 18.4 | **18.4** |

About 9,500 tokens of context cost 13% of decode speed (21.1 → 18.4 tok/s). Prefill stayed above 4,600 tok/s, so a 9.5k-token prompt reached its first token in about 2 seconds.

## Measured speed: concurrent users

This is what vLLM is for. We ran `vllm bench serve` inside the container with random prompts, 1,024 tokens in and 256 out (`--ignore-eos`):

| Max concurrency | Requests | Output tok/s | Peak output tok/s | Total tok/s (in + out) | Mean TTFT | Mean time per output token |
|---|---|---|---|---|---|---|
| 1 | 8 | **20.65** | 22 | 103.27 | 54 ms | 48.4 ms |
| 4 | 16 | **95.74** | 100 | 478.69 | 123 ms | 41.4 ms |
| 16 | 64 | **260.22** | 336 | 1,301.09 | 1,089 ms (P99 2,616 ms) | 57.3 ms |

- **Throughput scales almost linearly to 4 users and keeps climbing at 16.** Going from 1 to 16 concurrent requests raised output throughput 12.6× (20.65 → 260.22 tok/s). Each user's own speed fell only from about 20.7 to about 17.5 tok/s (1 ÷ 57.3 ms).
- **Time to first token is the cost.** At 16 concurrent requests the mean TTFT rose to 1.09 s and P99 to 2.6 s, because new prompts queue behind running ones.
- **The 4-user row is slightly faster per token than the 1-user row** (41.4 against 48.4 ms). The production server sharing the GPU was not idle during the run, so we report both rows as measured and do not read anything into that gap.

## vLLM vs llama.cpp on the same box

Our [fit table](/blog/dgx-spark-which-llms-fit-128gb/) measured Qwen3-4B on llama.cpp two days earlier on the same GB10:

| | llama.cpp `d7d2761` | vLLM 0.35.0 dev (NGC 26.12) |
|---|---|---|
| Checkpoint | Q4_K_M GGUF, 2.32 GiB | BF16 safetensors, 7.49 GiB |
| Generation, 1 user, empty or short context | 57.8 ± 0.8 tok/s (`tg128`) | 21.1 tok/s (median, ~740-token prompt) |
| Generation, deep context | 39.4 ± 0.4 tok/s at 16,384 depth | 18.4 tok/s with a ~9,500-token prompt |
| Memory attributed to the process | 5,476 MiB bench peak | 31,009 MiB (fraction 0.25, mostly KV cache) |
| 16 concurrent users | not measured | 260.22 output tok/s |

This is **not** an engine-against-engine race, because the checkpoints differ. Decode on a GB10 is bound by memory bandwidth. The BF16 model reads about 3.2× more bytes per token than the Q4 model, and it generated about 2.7× slower (57.8 / 21.1), which is roughly what the bytes predict. Here is how to pick:

- **One person and one chat:** a 4-bit GGUF on llama.cpp gives you more tokens per second and uses much less memory.
- **Several clients, agents or batch jobs:** vLLM batches them well, reaching 260 output tok/s at 16 users. llama.cpp and Ollama can also serve requests in parallel if you give them slots. *Updated 2026-12-27:* we have now measured that. With a 4-bit GGUF and 8 slots, both produced more total tokens per second at 8 requests than vLLM did with BF16; at equal BF16 precision, and with a 4-bit AWQ checkpoint, vLLM led. See [Ollama vs vLLM on DGX Spark](/blog/dgx-spark-ollama-vs-vllm/).
- **To close the single-user gap on vLLM,** use a quantized checkpoint (FP8, NVFP4 or AWQ) instead of BF16. We have since measured AWQ: 66.4 tok/s for one user, against 21.4 with BF16 in the same test. The [AWQ quick run](#awq-4-bit) has the command.

## Startup time

| Phase | Time (server log) |
|---|---|
| Load 7.49 GiB of weights | 2.91 s |
| `torch.compile` | 9.40 s |
| CUDA graph capture | 38 s, then a second pass of 76 s |
| Engine init (profile, KV cache, warmup) | 135.95 s |
| **`docker run` → `/health` 200** | **166.9 s** |

On a GB10, loading the weights is the fast part. Compilation and graph capture take most of the startup. Set your systemd `TimeoutStartSec` and client retry budget above about 3 minutes for a small model, and above that for larger ones. [Plan model load time](/blog/plan-model-load-time/) covers the rest. Our compile cache stayed inside the container, so we did not measure a warm restart.

## Qwen4-35B-A3B on vLLM (GB10): Docker command, memory and measured tok/s {#qwen4-35b-a3b}

Measured on **2027-01-01** on the same GB10 (Ubuntu 24.04, kernel `7.0.0-1028-nvidia`, driver `580.196.11`, CUDA 13.0 host, `52.9 GiB` host `MemAvailable` before start beside our resident 24,979 MiB production server and 17,081 MiB idle ComfyUI).

### Why NGC `26.12-py3` and BF16 did not load

- **NGC `nvcr.io/nvidia/vllm:26.12-py3` failed immediately:** it ships `vLLM 0.35.0+5f81e324.dev` and `transformers 5.25.1`, which do not recognize `qwen4_moe`. Exact error logged in [attempt1-ngc-26.12-unsupported-arch.log.txt](/gb10-measurements/2027-01-01/attempt1-ngc-26.12-unsupported-arch.log.txt): `Value error, The checkpoint you are trying to load has model type 'qwen4_moe' but Transformers does not recognize this architecture.`
- **BF16 (`Qwen/Qwen4-35B-A3B`, 105.84 GiB safetensors)** exceeds the ~53 GiB available on this shared GB10 (and leaves minimal KV headroom even on an empty 121 GiB Spark).
- **What worked:** `vllm/vllm-openai:nightly` (`arm64`, digest `sha256:4d78546766722235b0869b5e0132bd6e9a8dc5f2ee4469e7af2857a392fa5b20`, reporting **vLLM `0.36.0rc1.dev1215+gc314ea5e6`**, `torch 2.14.0+cu132`, `CUDA 13.2`, `transformers 5.27.1`, compute capability `(12, 1)`), serving the 4-bit AWQ checkpoint [`Mohammed-nabulsi/Qwen4-35B-A3B-AWQ-W4A16`](https://huggingface.co/Mohammed-nabulsi/Qwen4-35B-A3B-AWQ-W4A16) (35.31 GiB total safetensors; INT4 `W4A16` group size 32 `compressed-tensors` on routed experts, BF16 attention/DeltaNet/routers, NVFP4 PLE n-gram table streamed via `--engram-config '{"disk_offload":true}'`). We passed `--language-model-only` because the vision encoder requires driver R595+ (CUDA 13.2).

```bash
HF_HUB_DISABLE_XET=1 hf download Mohammed-nabulsi/Qwen4-35B-A3B-AWQ-W4A16 \
  --local-dir ~/models/vllm-bench/Qwen4-35B-A3B-AWQ-W4A16

docker run -d --name vllm-bench --gpus all --shm-size=8g \
  -p 127.0.0.1:8010:8000 \
  -v ~/models/vllm-bench:/models \
  vllm/vllm-openai:nightly \
  /models/Qwen4-35B-A3B-AWQ-W4A16 \
    --served-model-name qwen4-35b-a3b \
    --trust-remote-code \
    --language-model-only \
    --disable-flashinfer-autotune \
    --gpu-memory-utilization 0.33 \
    --max-model-len 16384 \
    --max-num-seqs 16 \
    --engram-config '{"disk_offload":true}' \
    --kv-cache-dtype fp8 \
    --host 0.0.0.0 --port 8000
```

### Startup and memory (`--gpu-memory-utilization 0.33`)

- **`docker run` → `/health` 200:** **167.59 s** (worker startup 138.9 s: 33.6 s model load taking 22.34 GiB, 9.0 s JIT/Triton warmup, 2.9 s CUDA graphs).
- **KV cache:** **26.92 GiB** FP8 KV cache = **981,479 tokens** (59.9× max concurrency at 16,384 tokens/request).
- **Peak GPU memory (`VLLM::EngineCore` via 0.5 s `nvidia-smi`):** **52,264 MiB** (51,230 MiB right after load); host `MemAvailable` dropped from 52.9 GiB to a **9.97 GiB** low while the resident production server and ComfyUI stayed loaded.

### Measured speed (same harness as Qwen3-4B)

Single-stream tests used streaming `/v1/chat/completions` (3 runs each, 256 output tokens, `temperature: 0`, `ignore_eos: true`, thinking disabled, unique nonce per run). Concurrency tests used `vllm bench serve` inside the container (random prompts, 1,024 tokens in / 256 out, `--ignore-eos`, `--save-result`).

| Test | Concurrency (requests) | Prompt / Out tokens | Single-stream decode (tok/s) | Prefill (tok/s) | Aggregate output (tok/s) | Total in+out (tok/s) | Median TTFT (ms) | Mean / P99 TTFT (ms) | Mean TPOT (ms) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Single-stream (~1k) | 1 (3 runs) | 845 / 256 | **38.67** | **3,779.41** | — | — | **223.58** | 250.38 / 321.13 | — |
| Single-stream (~6.4k) | 1 (3 runs) | 6,410 / 256 | **40.18** | **4,572.84** | — | — | **1,401.32** | 1,411.45 / 1,462.19 | — |
| `vllm bench serve` c=1 | 1 (8 reqs) | 1,024 / 256 | 40.27 *(1/med TPOT)* | — | **38.72** | 193.58 | **264.02** | 273.56 / 322.93 | 24.86 |
| `vllm bench serve` c=4 | 4 (16 reqs) | 1,024 / 256 | 29.37 *(per-req)* | — | **108.54** | 542.71 | **718.37** | 710.03 / 952.17 | 34.17 |
| `vllm bench serve` c=16 | 16 (64 reqs) | 1,024 / 256 | 15.44 *(per-req)* | — | **228.15** | 1,140.76 | **1,369.38** | 1,592.25 / 3,818.66 | 64.00 |

- **Aggregate throughput scaled 5.9× from 1 to 16 concurrent users** (`38.72` → `108.54` → `228.15` output tok/s), with each of the 16 users still getting ~15.4 tok/s and peak KV cache utilization at just 7.6%.
- **Long prompts stayed fast:** at 6,410 input tokens, prefill averaged **4,573 tok/s** (1.40 s TTFT) with no decode drop (`40.18 tok/s`).
- For how this vLLM run compares with Basalt and SGLang on the same GB10, see our [Qwen4-35B-A3B on DGX Spark guide (vLLM, SGLang & Basalt)](/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/). Raw CSV and logs: [results.csv](/gb10-measurements/2027-01-01/results.csv).

### MTP speculative decoding: on vs off at 1, 4 and 8 users {#mtp}

Measured on **2027-01-01**, in a separate pair of runs from the table above. Both runs used the same image (`vllm/vllm-openai:nightly`, digest `sha256:4d78546766722235b0869b5e0132bd6e9a8dc5f2ee4469e7af2857a392fa5b20`), the same checkpoint and the same `docker run` flags as above, including `--gpu-memory-utilization 0.33` and `--max-model-len 16384`. The MTP-on run adds one flag:

```bash
--speculative-config '{"method":"mtp","num_speculative_tokens":3}'
```

| Test | MTP | Requests | Decode per stream (tok/s) | Aggregate output (tok/s) | TTFT p50 (ms) | TTFT p95 (ms) | MTP acceptance | Peak engine memory (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Single-stream, ~850 tok prompt | off | 3 | 40.86 | — | 200.38 | — | — | 40,138 |
| Single-stream, ~850 tok prompt | **on** | 3 | 50.62 | — | 256.04 | — | 39.4% | 39,840 |
| Single-stream, ~6.4k tok prompt | off | 3 | 40.83 | — | 1,367.48 | — | — | 40,146 |
| Single-stream, ~6.4k tok prompt | **on** | 3 | 46.69 | — | 1,432.14 | — | 38.0% | 39,840 |
| 1 user | off | 8 | 41.03 | 39.55 | 245.95 | 277.11 | — | 40,146 |
| 1 user | **on** | 8 | 58.82 | 51.78 | 312.64 | 336.99 | 46.1% | 39,840 |
| 4 users | off | 16 | 30.75 | 112.25 | 749.89 | 917.19 | — | 40,146 |
| 4 users | **on** | 16 | 31.72 | 106.48 | 405.92 | 1,019.79 | 34.5% | 39,840 |
| 8 users | off | 32 | 22.50 | 164.09 | 1,043.70 | 1,782.02 | — | 40,146 |
| 8 users | **on** | 32 | 23.78 | 159.29 | 462.79 | 1,905.33 | 38.7% | 39,840 |

- **One user: turn MTP on.** Output went from 39.55 to **51.78 tok/s (+31%)** on the 1,024-token random prompts. The single-stream prose prompts gained 24% (~850 tokens) and 14% (~6.4k tokens).
- **Four and eight users: no throughput gain.** Aggregate output was 5% lower at 4 users and 3% lower at 8. Our MTP-off result at 4 users moved by about 3% between two runs with the same flags, so read these as level, not as a clear loss.
- **Time to first token was mixed.** With MTP on, p50 was lower at 4 and 8 users but higher for one user, and p95 was higher in all three `vllm bench serve` tests.
- **MTP takes KV cache.** Inside the same 0.33 limit, the KV cache held 263,136 tokens with MTP on and 550,034 with it off.
- **vLLM warned about its own defaults.** With MTP on it logged `max_num_scheduled_tokens is set to 2048 based on the speculative decoding settings. This may lead to suboptimal performance` and suggested raising `max_num_batched_tokens`. We kept the baseline flags, so a tuned setup may do better under load.

**Same flags, different KV cache.** The run in the previous section got 981,479 KV tokens and peaked at 52,264 MiB. This MTP-off run got 550,034 tokens and peaked at 40,146 MiB. vLLM's startup log counted 11.81 GiB of weights and non-torch memory in the first and 24.03 GiB in the second. On a shared unified-memory box, check the `GPU KV cache size` line at every start.

"Decode per stream" is the median of 3 streamed runs for single-stream tests and 1000 ÷ median time per output token for the user tests. Acceptance is accepted ÷ drafted tokens from vLLM's `/metrics` counters. Each configuration ran once, and random-token prompts may accept drafts at a different rate than your traffic. Raw data: [results.csv](/gb10-measurements/2027-01-01-mtp/results.csv) · MTP off [run log](/gb10-measurements/2027-01-01-mtp/mtp-off/run.log.txt), [server log](/gb10-measurements/2027-01-01-mtp/mtp-off/server-full.log.txt) · MTP on [run log](/gb10-measurements/2027-01-01-mtp/mtp-on/run.log.txt), [server log](/gb10-measurements/2027-01-01-mtp/mtp-on/server-full.log.txt) · [benchmark script](/gb10-measurements/2027-01-01-mtp/run_qwen35b_vllm_bench.sh.txt)

## Not tested (yet)

- **FP8 or NVFP4 checkpoints on vLLM.** Not measured yet. This page covers BF16 and [AWQ 4-bit](#awq-4-bit).
- **gpt-oss-20b, 70B and 120B models on vLLM.** Not measured. For their llama.cpp memory and speed, see the [fit table](/blog/dgx-spark-which-llms-fit-128gb/).
- **An idle box.** Our production LLM server (27,266 MiB) stayed resident throughout, so speeds may read a little lower than on a cleared Spark.
- **Warm restart with a persisted compile cache.** Not measured.

## How to reproduce

```bash
# 1. weights (HF xet transport stalled on our box; plain HTTP worked)
HF_HUB_DISABLE_XET=1 hf download Qwen/Qwen3-4B --local-dir ~/models/Qwen3-4B

# 2. start the server (command above), then single-stream requests
python3 bench_openai.py http://127.0.0.1:8010 qwen3-4b 600 3 256    # ~740-token prompt
python3 bench_openai.py http://127.0.0.1:8010 qwen3-4b 8600 3 256   # ~9,500-token prompt

# 3. concurrency sweep inside the container
for C in 1 4 16; do
  docker exec vllm vllm bench serve --backend vllm --base-url http://127.0.0.1:8000 \
    --model /models/Qwen3-4B --served-model-name qwen3-4b --dataset-name random \
    --random-input-len 1024 --random-output-len 256 \
    --num-prompts $(( C*4 < 8 ? 8 : C*4 )) --max-concurrency $C --ignore-eos --save-result
done

# 4. memory while it runs
watch -n 0.5 'nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader; grep MemAvailable /proc/meminfo'
```

One logging trap: Triton in this image prints a long `nanobind: leaked … instances!` block when `vllm bench serve` exits. If you capture the output with `tail`, that block can push the result table off the screen, which happened in our first sweep. Use `--save-result` and read the JSON instead.

## Raw logs

Every number above comes from these files. We replaced our production server's binary path with a placeholder and changed nothing else.

BF16 test, 2026-12-25:

- Run log, with version check, memory, single-stream runs and concurrency tables: [qwen3-4b-vllm.txt](/gb10-measurements/2026-12-25/qwen3-4b-vllm.txt)
- vLLM server log: [qwen3-4b-server.log.txt](/gb10-measurements/2026-12-25/qwen3-4b-server.log.txt)
- Memory samples, 0.5 s interval: [qwen3-4b-mem-samples.txt](/gb10-measurements/2026-12-25/qwen3-4b-mem-samples.txt)
- `vllm bench serve` results: [c=1](/gb10-measurements/2026-12-25/vllm-bench-serve-c1.json) · [c=4](/gb10-measurements/2026-12-25/vllm-bench-serve-c4.json) · [c=16](/gb10-measurements/2026-12-25/vllm-bench-serve-c16.json)
- Failed first attempt (`--ipc=host` denied): [qwen3-4b-vllm.attempt1-ipc-host-denied.txt](/gb10-measurements/2026-12-25/qwen3-4b-vllm.attempt1-ipc-host-denied.txt)
- Scripts (BF16): [run_vllm_bench.sh](/gb10-measurements/2026-12-25/run_vllm_bench.sh.txt) · [bench_openai.py](/gb10-measurements/2026-12-25/bench_openai.py.txt)

AWQ and BF16 comparison, 2026-12-27:

- [results.csv](/gb10-measurements/2026-12-27/results.csv) · [vllm-AWQ run log](/gb10-measurements/2026-12-27/vllm-AWQ.log.txt) · [vllm-AWQ server log](/gb10-measurements/2026-12-27/vllm-AWQ.server.log.txt) · [vllm-AWQ memory samples](/gb10-measurements/2026-12-27/vllm-AWQ.mem.csv) · [vllm-BF16 run log](/gb10-measurements/2026-12-27/vllm-BF16.log.txt)
- Scripts: [run_one.sh](/gb10-measurements/2026-12-27/run_one.sh.txt) · [bench_client.py](/gb10-measurements/2026-12-27/bench_client.py.txt)

Qwen4-35B-A3B AWQ 4-bit on `vllm/vllm-openai:nightly`, 2027-01-01:

- Summary CSV & single-stream JSONL: [results.csv](/gb10-measurements/2027-01-01/results.csv) · [single-stream.jsonl](/gb10-measurements/2027-01-01/single-stream.jsonl)
- Full logs & memory samples: [run.log.txt](/gb10-measurements/2027-01-01/run.log.txt) · [server-full.log.txt](/gb10-measurements/2027-01-01/server-full.log.txt) · [mem-samples.txt](/gb10-measurements/2027-01-01/mem-samples.txt.txt) · [NGC 26.12 failure log](/gb10-measurements/2027-01-01/attempt1-ngc-26.12-unsupported-arch.log.txt)
- `vllm bench serve` results: [c=1](/gb10-measurements/2027-01-01/vllm-bench-serve-c1.json) · [c=4](/gb10-measurements/2027-01-01/vllm-bench-serve-c4.json) · [c=16](/gb10-measurements/2027-01-01/vllm-bench-serve-c16.json)
- Scripts: [run_qwen35b_vllm_bench.sh](/gb10-measurements/2027-01-01/run_qwen35b_vllm_bench.sh.txt) · [bench_openai_qwen4.py](/gb10-measurements/2027-01-01/bench_openai_qwen4.py.txt)

## Related reading

- [Which LLMs fit a DGX Spark (128 GB)? A measured fit table](/blog/dgx-spark-which-llms-fit-128gb/): seven models from 4B to 120B on llama.cpp and SGLang
- [Ollama vs vLLM on DGX Spark (GB10)](/blog/dgx-spark-ollama-vs-vllm/): the same BF16 weights on vLLM, llama.cpp and Ollama at 1, 4 and 8 users
- [GB10 local LLM server: a DGX Spark setup checklist](/blog/gb10-local-llm-server-checklist/): memory budget, serving stack, systemd and readiness probe
- [Docker vs systemd on a GB10: reboots, logs and GPU memory](/blog/docker-vs-systemd-gb10/)
- [DGX Spark dual-model vLLM deployment kit](/blog/dgx-spark-kit/): systemd units and memory planning for running two vLLM models on one Spark
- [Self-hosting AI models in 2026: the complete local LLM and DGX Spark guide](/blog/self-hosting-llm-dgx-spark-complete-guide/)
