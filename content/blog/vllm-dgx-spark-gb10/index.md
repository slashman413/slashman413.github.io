---
title: "vLLM on DGX Spark (GB10): Docker Command, Memory Use and Measured tok/s"
seo_title: "vLLM on DGX Spark (GB10): Docker Command, Memory and tok/s"
description: "vLLM on DGX Spark, measured: the NGC 26.12 Docker command for Qwen3-4B in BF16 and AWQ 4-bit on GB10, memory use in GiB, and tok/s at 1-16 users."
date: "2026-12-25T21:00:00+08:00"
lastmod: "2027-01-01T00:05:00+08:00"
draft: false
slug: "vllm-dgx-spark-gb10"
author: "Wayne Chang"
tags: ["vllm", "gb10", "dgx-spark", "local-llm", "docker", "benchmark"]
keywords: ["dgx spark vllm", "vllm dgx spark", "gb10 vllm", "spark vllm docker", "vllm on dgx spark", "dgx spark vllm playbook", "vllm gpu-memory-utilization unified memory", "vllm awq dgx spark", "qwen3-4b-awq vllm"]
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
    a: "For one user on a small model, not in our runs. llama.cpp generated 57.8 tokens/s on Qwen3-4B Q4_K_M, against 21.1 for vLLM on Qwen3-4B BF16. That gap is mostly the weights (2.32 GiB Q4 against 7.49 GiB BF16 read per token), not the engine. vLLM's advantage is concurrency: 16 concurrent requests reached 260.22 output tokens/s on the same box."
  - q: "How long does vLLM take to start on a DGX Spark?"
    a: "From docker run to /health returning 200 took 166.9 s for Qwen3-4B. Loading the 7.49 GiB of weights took only 2.91 s. Most of the startup went into torch.compile (9.40 s) and CUDA graph capture (38 s and then 76 s). The engine's own init line reported 135.95 s."
---

**Short answer:** vLLM runs on a DGX Spark without a source build. We used NVIDIA's NGC container `nvcr.io/nvidia/vllm:26.12-py3`. On our GB10 it ran Qwen3-4B (BF16) and reported compute capability **(12, 1)**, which is sm_121. With `--gpu-memory-utilization 0.25` vLLM took **30.41 GiB** of the 121.63 GiB pool, and **21.27 GiB** of that went to the KV cache (154,880 tokens). It started in **166.9 s**. One user got a median **21.1 tok/s** of generation. At 16 concurrent requests the same server produced **260.22 output tok/s**. In a second test, a 4-bit AWQ checkpoint ran **3.1× faster for one user** than BF16; the [AWQ quick run](#awq-4-bit) has the command. Every number comes from one GB10: the BF16 figures from 2026-12-25 and the AWQ comparison from 2026-12-27. The raw logs are linked at the bottom.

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

## Related reading

- [Which LLMs fit a DGX Spark (128 GB)? A measured fit table](/blog/dgx-spark-which-llms-fit-128gb/): seven models from 4B to 120B on llama.cpp and SGLang
- [Ollama vs vLLM on DGX Spark (GB10)](/blog/dgx-spark-ollama-vs-vllm/): the same BF16 weights on vLLM, llama.cpp and Ollama at 1, 4 and 8 users
- [GB10 local LLM server: a DGX Spark setup checklist](/blog/gb10-local-llm-server-checklist/): memory budget, serving stack, systemd and readiness probe
- [Docker vs systemd on a GB10: reboots, logs and GPU memory](/blog/docker-vs-systemd-gb10/)
- [DGX Spark dual-model vLLM deployment kit](/blog/dgx-spark-kit/): systemd units and memory planning for running two vLLM models on one Spark
- [Self-hosting AI models in 2026: the complete local LLM and DGX Spark guide](/blog/self-hosting-llm-dgx-spark-complete-guide/)
