---
title: "Deploy Qwen4-35B-A3B on a DGX Spark (GB10): SGLang vs Basalt, Measured"
seo_title: "Qwen4-35B-A3B on DGX Spark: SGLang vs Basalt, Measured"
description: "Run Qwen4-35B-A3B on one DGX Spark (GB10): Basalt install, config and systemd unit, plus 18 measured SGLang vs Basalt cases with tok/s and TTFT."
date: "2026-08-05T08:00:00+08:00"
lastmod: "2027-01-01T00:05:00+08:00"
draft: false
slug: "deploy-qwen-35b-dgx-spark-tutorial-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "qwen", "basalt", "sglang", "systemd", "benchmark"]
keywords: ["qwen4-35b-a3b dgx spark", "qwen 35b dgx spark", "basalt dgx spark", "sglang vs basalt", "gb10 qwen4", "dgx spark tokens per second"]
faq:
  - q: "How fast is Qwen4-35B-A3B on one DGX Spark?"
    a: "With Basalt v0.11.0 and thinking off, a single request decoded at 167.8 tok/s on a code prompt, 81.1 tok/s on English prose and 65.3 tok/s on Traditional Chinese. With five concurrent requests, aggregate throughput was 305.8, 202.5 and 177.6 tok/s. Each figure is the median of 3 repetitions on one GB10, measured on 2026-12-25."
  - q: "Is Basalt faster than SGLang on a DGX Spark?"
    a: "In our test, yes for decode speed: Basalt was faster in all 18 cases. In the eight thinking-off cases where SGLang had no overlapping traffic, Basalt was 1.79× to 2.06× faster per request. SGLang had the lower time to first token in 14 of the 18 cases. The two engines were not tested under matched load, and they used different model files and KV cache types."
  - q: "How much context can Qwen4-35B-A3B use on a DGX Spark?"
    a: "Both engines were configured for 262,144 tokens of context and up to five concurrent requests. Both recalled a planted string from a 209,052-token prompt."
---

**Short answer:** Qwen4-35B-A3B runs on one DGX Spark (GB10, 128 GB unified memory) with a 262,144-token context and up to five concurrent requests. We measured the same 18 cases on two engines. **Basalt decoded faster than SGLang in all 18.** In the eight thinking-off cases where SGLang had the box's LLM traffic to itself (rows 8–15), Basalt was **1.79× to 2.06×** faster per request. SGLang returned the first token sooner in 14 of the 18 cases.

The two engines were **not tested under matched load**, so read [the caveats](#caveats) before you quote a ratio.

Below are the Basalt install, the config and systemd unit we run, and the full table. Everything comes from our [Qwen4-35B-A3B recipe on GitHub, pinned to commit 777cc47](https://github.com/slashman413/dgx-spark-field-notes/tree/777cc474d9b014c3b9384743a46ac28f34324392/qwen4-35b-a3b), which also holds the benchmark script and the raw JSON for both engines.

## What we ran

| Item | Value |
|---|---|
| Hardware | One NVIDIA DGX Spark (GB10, aarch64), 128 GB unified memory, about 121 GiB usable by the OS |
| Driver / CUDA | NVIDIA driver 580.173.02, CUDA 13.0, cuBLAS 13.1.1 |
| Basalt | v0.11.0, native `linux-arm64` build, `int8` KV cache |
| Basalt model file | `Qwen4-35B-A3B-NVFP4.basalt` from [`jesdga/Qwen4-35B-A3B-Basalt`](https://huggingface.co/jesdga/Qwen4-35B-A3B-Basalt) |
| SGLang | `0.5.24.dev1+gcd1dc28` container, `BF16` KV cache |
| SGLang model files | `RadixArk/Qwen4-35B-A3B-NVFP4` plus the `RadixArk/Qwen4-35B-A3B-Dflash2` draft model |
| Benchmark date | 2026-12-25, both engines |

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

## Which one to pick

- **Pick Basalt** if decode speed matters most, for one user or a few agents. It led in every row, including the rows without overlapping traffic.
- **Pick SGLang** if you need the `RadixArk` checkpoint with a `BF16` KV cache, a container, or SGLang-only features. Measure it on your own prompts first.
- **Look at vLLM** if you serve a small model to several clients. We have not run Qwen4-35B-A3B on it, but [vLLM on this GB10](/blog/vllm-dgx-spark-gb10/) reached 386.5 tok/s in total at 8 requests with Qwen3-4B AWQ.

Hosted Qwen4-35B-A3B is cheap, so running it yourself may not save money. Our [DGX Spark vs cloud API cost comparison](/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/) has the break-even figures.

## Related reading

- [Which LLMs fit a DGX Spark (128 GB)? A measured fit table](/blog/dgx-spark-which-llms-fit-128gb/): seven other model setups on the same box, from 4B to 120B
- [Ollama vs vLLM on DGX Spark (GB10)](/blog/dgx-spark-ollama-vs-vllm/): one small model on three engines, at 1, 4 and 8 users
- [vLLM on DGX Spark (GB10)](/blog/vllm-dgx-spark-gb10/): the container, memory settings and measured speed
- [GB10 local LLM server: a DGX Spark setup checklist](/blog/gb10-local-llm-server-checklist/): memory budget, systemd and readiness checks
- [Self-hosting AI models: the DGX Spark guide](/blog/self-hosting-llm-dgx-spark-complete-guide/): hardware choices and serving options
- [DGX Spark dual-model kit](/blog/dgx-spark-kit/): our paid kit for running two models on vLLM. It does not cover Basalt, and you don't need it for this guide.
