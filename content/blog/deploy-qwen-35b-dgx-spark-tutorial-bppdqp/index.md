---
title: "Qwen4-35B-A3B on DGX Spark (GB10): vLLM, SGLang & Basalt Setup and Benchmarks"
seo_title: "Qwen4-35B-A3B on DGX Spark (GB10): vLLM, SGLang & Basalt Measured"
description: "Run Qwen4-35B-A3B on one DGX Spark (GB10): measured vLLM AWQ 4-bit (1–16 users, prefill & memory), plus Basalt install, systemd unit, and 18 SGLang vs Basalt cases."
date: "2026-08-05T08:00:00+08:00"
lastmod: "2027-01-01T03:48:00+08:00"
draft: false
slug: "deploy-qwen-35b-dgx-spark-tutorial-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "qwen", "vllm", "basalt", "sglang", "systemd", "benchmark"]
keywords: ["qwen4-35b-a3b dgx spark", "qwen 35b dgx spark", "qwen4-35b-a3b vllm dgx spark", "basalt dgx spark", "sglang vs basalt", "gb10 qwen4", "dgx spark tokens per second"]
faq:
  - q: "How fast is Qwen4-35B-A3B on one DGX Spark?"
    a: "With Basalt v0.11.0 (NVFP4) and thinking off, a single request decoded at 167.8 tok/s on code, 81.1 tok/s on English prose and 65.3 tok/s on Traditional Chinese (up to 305.8 tok/s aggregate at 5 concurrent requests). With vLLM nightly (0.36.0rc1.dev1215, AWQ 4-bit W4A16, FP8 KV cache, no MTP), single-stream decoded 38.67–40.18 tok/s with 3,779–4,573 tok/s prefill, and scaled to 108.54 tok/s at 4 requests and 228.15 output tok/s at 16 concurrent requests."
  - q: "Does Qwen4-35B-A3B run on vLLM on a DGX Spark?"
    a: "Yes, using vllm/vllm-openai:nightly (vLLM 0.36.0rc1.dev1215+gc314ea5e6, transformers 5.27.1). NVIDIA's NGC nvcr.io/nvidia/vllm:26.12-py3 image fails on qwen4_moe. Serving Mohammed-nabulsi/Qwen4-35B-A3B-AWQ-W4A16 with --language-model-only, --kv-cache-dtype fp8, and --engram-config '{\"disk_offload\":true}' peaked at 52,264 MiB GPU memory and reached 228.15 output tok/s at 16 concurrent requests."
  - q: "Does MTP speculative decoding speed up Qwen4-35B-A3B on vLLM on a DGX Spark?"
    a: "For one user, yes. On our GB10 on 2027-01-01, MTP with 3 speculative tokens raised output from 39.55 to 51.78 tok/s (+31%). At 4 and 8 concurrent users it did not help: 106.48 vs 112.25 tok/s and 159.29 vs 164.09 tok/s with MTP off. Draft acceptance was 34.5% to 46.1% in those tests."
  - q: "Is Basalt faster than SGLang on a DGX Spark?"
    a: "In our test, yes for decode speed: Basalt was faster in all 18 cases. In the eight thinking-off cases where SGLang had no overlapping traffic, Basalt was 1.79× to 2.06× faster per request. SGLang had the lower time to first token in 14 of the 18 cases. The two engines were not tested under matched load, and they used different model files and KV cache types."
  - q: "How much context can Qwen4-35B-A3B use on a DGX Spark?"
    a: "Both engines were configured for 262,144 tokens of context and up to five concurrent requests. Both recalled a planted string from a 209,052-token prompt."
---

**Short answer:** Qwen4-35B-A3B runs on one DGX Spark (GB10, 128 GB unified memory) on **Basalt**, **SGLang**, and **vLLM**. For single-user and 1–5 stream decode speed, **Basalt v0.11.0 (NVFP4)** led in all 18 cases (**65.3–167.8 tok/s** single-stream, **177.6–305.8 tok/s** at 5 streams, 1.79×–2.06× faster than SGLang on the clean thinking-off rows 8–15). For high-concurrency OpenAI serving in Docker, **vLLM nightly (`0.36.0rc1.dev1215`, AWQ 4-bit W4A16, no MTP)** decoded **38.67–40.18 tok/s** single-stream (**3,779–4,573 tok/s** prefill) and scaled cleanly to **108.54 tok/s** at 4 users and **228.15 output tok/s** at 16 concurrent users while peaking at **52,264 MiB**.

The two engines were **not tested under matched load**, so read [the caveats](#caveats) before you quote a ratio.

Below are the Basalt install, the config and systemd unit we run, and the full table. Everything comes from our [Qwen4-35B-A3B recipe on GitHub, pinned to commit 777cc47](https://github.com/slashman413/dgx-spark-field-notes/tree/777cc474d9b014c3b9384743a46ac28f34324392/qwen4-35b-a3b), which also holds the benchmark script and the raw JSON for both engines.

## What we ran

| Item | Value |
|---|---|
| Hardware | One GIGABYTE AI TOP ATOM (GB10, the DGX Spark platform), aarch64, 128 GB unified memory, about 121 GiB usable by the OS |
| Driver / CUDA | NVIDIA driver 580.173.02, CUDA 13.0, cuBLAS 13.1.1 |
| Basalt | v0.11.0, native `linux-arm64` build, `int8` KV cache |
| Basalt model file | `Qwen4-35B-A3B-NVFP4.basalt` from [`jesdga/Qwen4-35B-A3B-Basalt`](https://huggingface.co/jesdga/Qwen4-35B-A3B-Basalt) |
| SGLang | `0.5.24.dev1+gcd1dc28` container, `BF16` KV cache |
| SGLang model files | `RadixArk/Qwen4-35B-A3B-NVFP4` plus the `RadixArk/Qwen4-35B-A3B-Dflash2` draft model |
| vLLM | `vllm/vllm-openai:nightly` (`vLLM 0.36.0rc1.dev1215+gc314ea5e6`, `torch 2.14.0+cu132`, `CUDA 13.2`, `transformers 5.27.1`), FP8 KV cache, no MTP |
| vLLM model file | [`Mohammed-nabulsi/Qwen4-35B-A3B-AWQ-W4A16`](https://huggingface.co/Mohammed-nabulsi/Qwen4-35B-A3B-AWQ-W4A16) (35.31 GiB, AWQ 4-bit W4A16 `group_size=32`, disk-offloaded PLE table) |
| Benchmark dates | 2026-12-25 (Basalt & SGLang), 2027-01-01 (vLLM; driver 580.196.11, kernel 7.0.0-1028-nvidia) |

## Step 1: Install Basalt v0.11.0

You need `uv` and the CUDA 13 libraries on the box. Download the Arm64 release, check it against the recipe's SHA256, then let `uv` build the pinned Python environment:

```bash
mkdir -p ~/.local/opt/basalt && cd ~/.local/opt/basalt
curl -LO https://github.com/jesdga95/basalt/releases/download/v0.11.0/basalt-v0.11.0-linux-arm64.tar.gz
echo "bb0a8b880d118b54238ae6a092bdcb74f05839545360c92849776731c3321bdb  basalt-v0.11.0-linux-arm64.tar.gz" | sha256sum -c -
tar -xzf basalt-v0.11.0-linux-arm64.tar.gz
ln -sfn basalt-v0.11.0-linux-arm64 current
cd current
uv sync
./bin/basalt doctor
```

`basalt doctor` checks the driver, the GPU, cuBLAS and the Python packages. Fix anything it reports before you download the model.

The recipe pins the versions, checksums and paths. The commands here and in step 2 follow the install guide that ships with the release. We re-ran this step in an empty directory on our GB10 on 2026-12-28, and `doctor` reported no problems.

## Step 2: Download and verify the model

The model is one file of 34,384,266,513 bytes. Run this from the same `current` folder:

```bash
uv tool run --from huggingface-hub hf download jesdga/Qwen4-35B-A3B-Basalt \
  Qwen4-35B-A3B-NVFP4.basalt --local-dir models
echo "09bc931b1a7b8e2544fcc2b9d8c567f72e778fd4b4cbad0d7c21f7a74e3d07c0  models/Qwen4-35B-A3B-NVFP4.basalt" | sha256sum -c -
```

## Step 3: Write `basalt_config.json`

Save this in the `current` folder. Replace `<CACHE_DIR>` with a directory on your NVMe drive.

```json
{
  "version": 2,
  "models": [
    {
      "model": "models/Qwen4-35B-A3B-NVFP4.basalt",
      "alias": "qwen4-35b-a3b",
      "gpu": 0,
      "kv": "int8",
      "max-context": 262144,
      "max-running": 5,
      "ple-io": "direct",
      "resident-budget-gib": 0.5,
      "vision": "dynamic",
      "conversation-cache-mib": 4096,
      "conversation-cache-disk-mib": 65536,
      "conversation-cache-dir": "<CACHE_DIR>/basalt/conv"
    }
  ],
  "server": { "host": "127.0.0.1", "port": 8001 }
}
```

The settings that matter most on a GB10:

- **`"max-context": 262144` and `"max-running": 5`** set the context length and the number of requests served at once. The benchmark used these limits.
- **`"kv": "int8"`** stores the KV cache in 8 bits, so long contexts take less of the unified memory.
- **`"ple-io": "direct"`** reads the model's n-gram table from NVMe instead of keeping it in RAM.
- **`"resident-budget-gib": 0.5`** keeps the pinned RAM cache small. CPU and GPU share one memory pool on a GB10, so a second copy of the experts in RAM would be wasted.
- **`"host": "127.0.0.1"`** accepts local connections only. Change it only if you also control who can reach the port.

These values are for this model on our box. Before you load a different one, run the [five unified-memory checks for choosing a model](/blog/model-choice-unified-memory-checks/): weight size, other processes, load time, context length and what happens at the limit.

## Step 4: Run it as a systemd user service

Put an API key on the first line of a file that only you can read, and use its path for `<PATH_TO_API_KEY_FILE>`. Save the unit as `~/.config/systemd/user/basalt-qwen4.service`:

```ini
[Unit]
Description=Basalt v0.11.0 - Qwen4-35B-A3B NVFP4 (OpenAI-compatible API, :8001) - 262K ctx, 5-stream, int8 KV
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=%h/.local/opt/basalt/current
Environment=PATH=%h/.local/bin:/usr/local/cuda/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin
ExecStart=%h/.local/opt/basalt/current/bin/basalt serve --config basalt_config.json --api-key-file <PATH_TO_API_KEY_FILE>
Restart=on-failure
RestartSec=15
TimeoutStartSec=900
TimeoutStopSec=60
LimitMEMLOCK=infinity
StandardOutput=journal
StandardError=journal
SyslogIdentifier=basalt-qwen4

[Install]
WantedBy=default.target
```

Start it, and let it run without an open login session:

```bash
systemctl --user daemon-reload
systemctl --user enable --now basalt-qwen4.service
loginctl enable-linger "$USER"
journalctl --user -u basalt-qwen4 -f
```

## Step 5: Check that it answers

```bash
curl -s http://127.0.0.1:8001/health

curl -sS http://127.0.0.1:8001/v1/chat/completions \
  -H "Authorization: Bearer $(head -n1 <PATH_TO_API_KEY_FILE>)" \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen4-35b-a3b","messages":[{"role":"user","content":"Reply with the word ready."}],"max_tokens":32,"reasoning_effort":"none"}'
```

Wait until `/health` shows `"loaded": true`. Any OpenAI-compatible client can then use `http://127.0.0.1:8001/v1` with the model name `qwen4-35b-a3b`.

A passing health check only covers this moment. To catch slow memory growth, hangs and restart loops, follow our [one-week monitoring plan for a home DGX LLM server](/blog/watching-a-home-dgx-llm-server/). Its examples use vLLM, so change the service and metric names for Basalt.

## SGLang vs Basalt: all 18 cases

This table is copied unchanged from the recipe, where a script generates it from the raw JSON. On a narrow screen, scroll it sideways to see all 12 columns.

<div style="overflow-x:auto"><div style="min-width:1000px">

| # | Prompt | Thinking | Conc | SGLang per-req (tok/s) | Basalt per-req (tok/s) | Per-req speedup | SGLang agg (tok/s) | Basalt agg (tok/s) | SGLang TTFT (s) | Basalt TTFT (s) | Reps / OK |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | code | off | 1 | 63.0 | 167.8 | 2.66× | 61.5 | 157.8 | 0.22 | 0.20 | 3 / pass |
| 2 | code | off | 2 | 56.8 | 117.7 | 2.07× | 105.4 | 196.1 | 0.25 | 0.50 | 3 / pass |
| 3 | code | off | 3 | 54.7 | 90.8 | 1.66× | 152.4 | 239.9 | 0.26 | 0.40 | 3 / pass |
| 4 | code | off | 4 | 46.8 | 78.4 | 1.68× | 174.4 | 279.0 | 0.28 | 0.52 | 3 / pass |
| 5 | code | off | 5 | 51.2 | 70.1 | 1.37× | 148.5 | 305.8 | 2.13 | 0.76 | 3 / pass |
| 6 | prose | off | 1 | 28.6 | 81.1 | 2.83× | 28.3 | 78.8 | 0.22 | 0.19 | 3 / pass |
| 7 | prose | off | 2 | 28.1 | 65.1 | 2.32× | 54.5 | 123.4 | 0.35 | 0.31 | 3 / pass |
| 8 | prose | off | 3 | 29.9 | 56.2 | 1.88× | 86.6 | 157.5 | 0.22 | 0.40 | 3 / pass |
| 9 | prose | off | 4 | 27.2 | 48.8 | 1.79× | 105.9 | 181.7 | 0.21 | 0.55 | 3 / pass |
| 10 | prose | off | 5 | 24.5 | 43.9 | 1.79× | 117.1 | 202.5 | 0.26 | 0.76 | 3 / pass |
| 11 | zh | off | 1 | 32.5 | 65.3 | 2.01× | 32.3 | 64.0 | 0.12 | 0.18 | 3 / pass |
| 12 | zh | off | 2 | 27.1 | 55.8 | 2.06× | 53.5 | 108.0 | 0.18 | 0.30 | 3 / pass |
| 13 | zh | off | 3 | 24.7 | 47.2 | 1.91× | 73.0 | 135.2 | 0.19 | 0.41 | 3 / pass |
| 14 | zh | off | 4 | 22.9 | 42.0 | 1.83× | 89.8 | 158.7 | 0.23 | 0.50 | 3 / pass |
| 15 | zh | off | 5 | 21.0 | 40.2 | 1.91× | 100.6 | 177.6 | 0.23 | 0.64 | 3 / pass |
| 16 | code | on | 1 | 64.0 | 131.4 | 2.05× | 63.1 | 125.6 | 0.12 | 0.19 | 3 / pass |
| 17 | prose | on | 1 | 39.9 | 89.1 | 2.23× | 39.6 | 86.5 | 0.13 | 0.18 | 3 / pass |
| 18 | zh | on | 1 | 61.1 | 91.9 | 1.50× | 60.4 | 89.2 | 0.12 | 0.18 | 3 / pass |

</div></div>

**How to read it**

- **Per-req** is the decode speed each request saw, averaged over the concurrent requests.
- **Agg** is all output tokens divided by wall time, across all concurrent requests.
- **TTFT** is the time to first token on these short prompts.
- **Conc** is the number of concurrent requests. **zh** is a Traditional Chinese essay prompt.
- Every value is the median of 3 repetitions after one warm-up call, with 512 output tokens per request.

**What it shows**

- **One request at a time:** with thinking off, Basalt decoded code at 167.8 tok/s against 63.0, and Traditional Chinese at 65.3 against 32.5. Only the Chinese pair (row 11) is free of overlapping traffic.
- **Five requests at a time:** Basalt's aggregate was 202.5 tok/s against 117.1 on prose (row 10) and 177.6 against 100.6 on Chinese (row 15).
- **First token:** SGLang was usually quicker. With four prose requests it took 0.21 s against Basalt's 0.55 s (row 9).

## Caveats

**The load was not matched.** We checked both service logs again after the recipe was published:

- **Rows 1–7:** SGLang was also serving an unrelated agent session with very long prompts. That can slow SGLang down, so don't treat the 2.66× and 2.83× speedups in rows 1 and 6 as clean results. The 2.13 s TTFT in row 5 includes a benchmark request that waited because the agent session held one of the five slots.
- **Rows 8–18:** the SGLang log shows benchmark requests only. The Basalt log shows benchmark requests only for all 18 rows.
- **Rows 16–18:** Basalt capped thinking at 240 tokens in these runs. The SGLang log shows no such cap. We don't know how much that affected speed.
- **Memory:** Basalt ran beside a synthetic 39 GiB memory load that SGLang did not have.

**The setups differ.** SGLang used a `BF16` KV cache and a separate draft model. Basalt used an `int8` KV cache and its own single-file model. This compares two working setups, not two engines running identical math.

**Not tested:** output quality or accuracy, more than five concurrent requests, thinking mode with more than one request, and prompt-processing speed across prompt lengths.

The pinned recipe explains SGLang's lower speed more confidently than the logs support. The [current version of the recipe](https://github.com/slashman413/dgx-spark-field-notes/tree/main/qwen4-35b-a3b) corrects that. The table is the same in both.

## vLLM on DGX Spark for Qwen4-35B-A3B: Docker setup and measured tok/s {#vllm-qwen4-35b}

On **2027-01-01** we ran Qwen4-35B-A3B on the same GB10 with vLLM using the same single-stream and `vllm bench serve` harness as our [vLLM on DGX Spark guide](/blog/vllm-dgx-spark-gb10/).

**Two blockers to avoid first:**
- **Do not use NGC `nvcr.io/nvidia/vllm:26.12-py3`:** its `vLLM 0.35.0+5f81e324.dev` / `transformers 5.25.1` fails immediately on `qwen4_moe` (`The checkpoint you are trying to load has model type 'qwen4_moe' but Transformers does not recognize this architecture`; [failure log](/gb10-measurements/2027-01-01/attempt1-ngc-26.12-unsupported-arch.log.txt)).
- **Add `--language-model-only` on R580 drivers** (the Qwen4 vision encoder needs R595+ / CUDA 13.2) and `--engram-config '{"disk_offload":true}'` to stream the PLE n-gram table from NVMe so the engine fits beside other processes. Full BF16 (`Qwen/Qwen4-35B-A3B`, 105.84 GiB) will not fit alongside resident services (~53 GiB free on our box).

```bash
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

Startup took **167.59 s** (`docker run` → `/health` 200; weights took 22.34 GiB in 33.6 s, FP8 KV cache got 26.92 GiB = 981,479 tokens). `VLLM::EngineCore` peaked at **52,264 MiB** per `nvidia-smi` (0.5 s sampling; host `MemAvailable` low of 9.97 GiB while Basalt and idle ComfyUI stayed resident).

| Workload (vLLM nightly, AWQ 4-bit, thinking off, no MTP) | Conc (reqs) | Prompt / Out tok | Decode (tok/s) | Prefill (tok/s) | Aggregate out (tok/s) | Median TTFT (ms) | P99 TTFT (ms) |
|---|---:|---|---:|---:|---:|---:|---:|
| Single-stream short (`bench_openai_qwen4.py`) | 1 (3) | 845 / 256 | **38.67** | **3,779.41** | — | **223.58** | 321.13 |
| Single-stream long (`bench_openai_qwen4.py`) | 1 (3) | 6,410 / 256 | **40.18** | **4,572.84** | — | **1,401.32** | 1,462.19 |
| `vllm bench serve` random (1k in / 256 out) | 1 (8) | 1,024 / 256 | 40.27 | — | **38.72** | **264.02** | 322.93 |
| `vllm bench serve` random (1k in / 256 out) | 4 (16) | 1,024 / 256 | 29.37 | — | **108.54** | **718.37** | 952.17 |
| `vllm bench serve` random (1k in / 256 out) | 16 (64) | 1,024 / 256 | 15.44 | — | **228.15** | **1,369.38** | 3,818.66 |

Note that vLLM ran without MTP speculative decoding in this table ([MTP results below](#vllm-mtp); unlike Basalt and SGLang's DFlash2 draft model) and used different prompts (1k/6.4k synthetic filler and `vllm bench serve` random 1024/256), so compare trends rather than exact 1:1 ratios. Full raw data: [results.csv](/gb10-measurements/2027-01-01/results.csv) · [run.log.txt](/gb10-measurements/2027-01-01/run.log.txt) · [server-full.log.txt](/gb10-measurements/2027-01-01/server-full.log.txt) · [mem-samples.txt](/gb10-measurements/2027-01-01/mem-samples.txt.txt) · [c=1](/gb10-measurements/2027-01-01/vllm-bench-serve-c1.json) · [c=4](/gb10-measurements/2027-01-01/vllm-bench-serve-c4.json) · [c=16](/gb10-measurements/2027-01-01/vllm-bench-serve-c16.json).

### vLLM with MTP on vs off {#vllm-mtp}

The table above is MTP off. On **2027-01-01** we also ran MTP off and on back to back, with the same image (`vllm/vllm-openai:nightly`, digest `sha256:4d78546766722235b0869b5e0132bd6e9a8dc5f2ee4469e7af2857a392fa5b20`) and the same `docker run` flags as above. The MTP-on run adds `--speculative-config '{"method":"mtp","num_speculative_tokens":3}'`.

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

**Turn MTP on for one user:** output rose from 39.55 to **51.78 tok/s (+31%)**. **At 4 and 8 users it did not help:** aggregate output was 5% and 3% lower, which is close to our run-to-run variation. MTP also cut the KV cache from 550,034 to 263,136 tokens inside the same memory limit. Each configuration ran once.

The [vLLM on DGX Spark guide](/blog/vllm-dgx-spark-gb10/#mtp) covers the method, the vLLM warning we saw, and why this baseline used less memory than the run above. Raw data: [results.csv](/gb10-measurements/2027-01-01-mtp/results.csv) · [MTP-off log](/gb10-measurements/2027-01-01-mtp/mtp-off/run.log.txt) · [MTP-on log](/gb10-measurements/2027-01-01-mtp/mtp-on/run.log.txt)

## Which one to pick

- **Pick Basalt** if decode speed matters most, for one user or up to 5 concurrent agents. It led SGLang in every row (65.3–167.8 tok/s single-stream, up to 305.8 tok/s aggregate at 5 streams).
- **Pick vLLM** if you want a standard OpenAI-compatible Docker server scaling past 5 streams (16 concurrent users hit **228.15 output tok/s** with 981k tokens of FP8 KV cache headroom) or need `compressed-tensors` AWQ weights on a shared GB10. See [vLLM on DGX Spark (GB10)](/blog/vllm-dgx-spark-gb10/) for full Qwen3-4B and Qwen4-35B-A3B vLLM tuning.
- **Pick SGLang** if you need the `RadixArk` NVFP4 + DFlash2 draft checkpoint with a `BF16` KV cache or SGLang-only features. Measure it on your own prompts first.

Hosted Qwen4-35B-A3B is cheap, so running it yourself may not save money. Our [DGX Spark vs cloud API cost comparison](/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/) has the break-even figures. Price is only part of it: [running a home LLM server instead of a cloud API](/blog/home-llm-server-vs-cloud/) also makes you responsible for updates, monitoring and recovery.

## Related reading

- [Which LLMs fit a DGX Spark (128 GB)? A measured fit table](/blog/dgx-spark-which-llms-fit-128gb/): seven other model setups on the same box, from 4B to 120B
- [Ollama vs vLLM on DGX Spark (GB10)](/blog/dgx-spark-ollama-vs-vllm/): one small model on three engines, at 1, 4 and 8 users
- [vLLM on DGX Spark (GB10)](/blog/vllm-dgx-spark-gb10/): the container, memory settings and measured speed
- [GB10 local LLM server: a DGX Spark setup checklist](/blog/gb10-local-llm-server-checklist/): memory budget, systemd and readiness checks
- [Self-hosting AI models: the DGX Spark guide](/blog/self-hosting-llm-dgx-spark-complete-guide/): hardware choices and serving options
- [DGX Spark dual-model kit](/blog/dgx-spark-kit/): our paid kit for running two models on vLLM. It does not cover Basalt, and you don't need it for this guide.
