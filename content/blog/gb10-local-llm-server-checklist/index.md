---
title: "GB10 Local LLM Server: A DGX Spark Setup Checklist"
seo_title: "GB10 Local LLM Server: 9-Step DGX Spark Setup Checklist"
description: "Set up a GB10 local LLM server that stays up: memory budget, model size, vLLM or SGLang, systemd, health checks. Tested on our DGX Spark, with real tok/s."
date: "2026-09-14T08:00:00+08:00"
lastmod: "2027-01-01T00:05:00+08:00"
draft: false
slug: "gb10-local-llm-server-checklist"
author: "Wayne Chang"
tags: ["vllm", "sglang", "gb10", "dgx-spark", "local-llm", "systemd", "quantization"]
keywords: ["gb10 local llm server", "dgx spark local llm setup", "gb10 llm checklist", "dgx spark vllm setup", "nvfp4 model sizing"]
faq:
  - q: "How do I set up a local LLM server on a GB10 or DGX Spark?"
    a: "Verify the GPU is visible inside a container, budget the 128 GB unified memory pool with a fixed OS reserve, pick one quantized checkpoint that fits that budget with your context length, run vLLM or SGLang as a foreground container owned by a systemd unit bound to 127.0.0.1 with an API key, add a readiness probe on /health and /v1/models, then benchmark and time a cold start before you point clients at it."
  - q: "How much of the 128GB unified memory can the model use?"
    a: "Not all of it. CPU, GPU, kernel, container runtime and page cache share one pool. On our DGX Spark the OS reports about 121 GiB total, and a 27B NVFP4 model with a 131k-token context runs with SGLang's mem-fraction-static at 0.75 (about 90 GiB for weights plus KV cache) while leaving roughly 20 GiB for the host. Size against the post-reserve figure, never the sticker number."
  - q: "What model size fits on a single GB10?"
    a: "Weights take about params x bits / 8. At 4-bit (NVFP4 or MXFP4) a 70B dense model is roughly 39 GB and a ~120B mixture-of-experts model roughly 65 GB, so both fit with room for KV cache. At FP8 a 70B model is about 70 GB and still fits with a moderate context. BF16 70B (about 140 GB) does not fit on one box."
  - q: "Should I use vLLM, SGLang or llama.cpp on a DGX Spark?"
    a: "Use vLLM or SGLang for an always-on OpenAI-compatible server with several concurrent clients and NVFP4/FP8 checkpoints; both have DGX Spark builds. Use llama.cpp when you want GGUF models, a small dependency footprint or fast experimentation. LM Studio and Ollama are fine for a desktop chat UI but give you less control over memory limits and restart behavior."
  - q: "How fast is a local LLM on a GB10?"
    a: "Single-stream decode is limited by the roughly 273 GB/s memory bandwidth, so speed depends mostly on how many bytes of weights are read per token. On our box a Qwen3.8-27B NVFP4 model on SGLang with speculative decoding measured 22.4 tokens per second end to end on a 512-token reply, three runs out of three. Mixture-of-experts models with few active parameters decode much faster; large dense BF16 models much slower."
  - q: "Is Docker slower than running vLLM directly on a GB10?"
    a: "The container adds little GPU overhead; the real cost is startup work. Use a foreground container managed by systemd so you keep journald logging and restart policy while still getting the prebuilt CUDA environment."
  - q: "How do I stop clients hanging when the local server is down?"
    a: "Give local requests a short timeout and route failures to a fallback endpoint in the client itself. A watchdog can restart the service, but it cannot unblock a job that is already waiting on a dead socket."
---

The GB10 in a DGX Spark is not a discrete GPU with its own VRAM. It is a Grace Blackwell superchip where a 20-core Arm CPU and the Blackwell GPU share one pool of 128 GB LPDDR5X unified memory. That single fact breaks most advice you will find for running a local LLM server, because `nvidia-smi` cannot even report a memory figure you can hand to the model. This checklist assumes one box, one GPU, one shared pool, and a server you actually want to stay up.

NVIDIA's [DGX Spark playbooks](https://build.nvidia.com/spark) get you to a first chat completion. This page covers what comes after that: the memory budget, sizing, the choice of serving stack, supervision, a benchmark you can reproduce, and what happens when the server is down.

## The checklist at a glance

1. **Verify the box:** GPU visible on the host *and* inside a container, NVMe mounted, real memory total written down.
2. **Budget memory:** total minus a fixed host reserve equals the model budget.
3. **Size the model:** weights plus KV cache for your context length must fit inside that budget.
4. **Pick the serving stack:** vLLM or SGLang for a shared API server, llama.cpp for GGUF.
5. **Supervise it:** a foreground container owned by a systemd unit, bound to `127.0.0.1`, with an API key.
6. **Probe readiness:** check `/health` *and* `/v1/models`, not just that the TCP port is open.
7. **Benchmark:** decode tokens/s with a fixed prompt, three runs, recorded next to the config.
8. **Time cold and warm starts**, and give every client a timeout and a fallback.
9. **Lock it down:** firewall, no public bind, log size limits.

> **Tested on:** a DGX Spark (GB10, driver 580.173.02, CUDA 13.0, aarch64) serving Qwen3.8-27B NVFP4 through SGLang 24/7. Every number on this page marked *measured* comes from that box on 2026-12-23. Nothing is copied from a spec sheet unless it says so.

## 1. Verify the box before you install anything

Five commands, and you write down the output. Most first-week failures trace back to one of them.

```bash
uname -m                         # expect aarch64: pull arm64 images, not amd64
nvidia-smi                       # expect "NVIDIA GB10"; Memory-Usage shows "Not Supported" — normal on unified memory
free -g                          # the real total the OS sees; on our unit: 121
df -h /mnt/nvme                  # weights + HF cache belong on local NVMe, not a network mount
docker run --rm --gpus all nvidia/cuda:13.0.0-base-ubuntu24.04 nvidia-smi   # GPU visible INSIDE a container
```

If the last command fails, fix the NVIDIA container toolkit now. Debugging GPU visibility through a systemd unit later is far more painful. Also note the architecture: some third-party images still only publish `linux/amd64`, and on an Arm host they either fail to start or crawl under emulation.

## 2. Budget unified memory: the GPU fraction is not the whole box

On a discrete card, `--gpu-memory-utilization 0.90` means 90% of VRAM. On unified memory it means 90% of a pool the Linux host also needs. Set it too high and the kernel reclaims pages under pressure; your server either gets OOM-killed or starts swapping, and a swapped model turns every decode step into a disk read.

The procedure:

1. Boot the box idle and read the total from `free -g`. Our "128 GB" unit reports **121 GiB** (*measured*).
2. Subtract a fixed reserve for the kernel, container runtime, page cache and whatever else lives on the box (an SSH session, a browser, monitoring). Do not go below about 10 GiB on a box you also log into.
3. Set the engine's memory fraction against the total so that *fraction × total* lands inside the post-reserve budget.
4. Cap the container itself with `--memory` so a leak in the server cannot take the host with it.
5. After the first start, read `free -g` again under load. If "available" falls into single digits, lower the fraction or the context.

vLLM's `--gpu-memory-utilization` works the same way: on our box, 0.25 meant 30.41 GiB, and [the vLLM on GB10 guide](/blog/vllm-dgx-spark-gb10/) shows how it split between weights and KV cache.

What this looks like on our box (*measured*, SGLang):

| Item | Value |
|---|---|
| Total visible (`free -g`) | 121 GiB |
| SGLang `--mem-fraction-static` | 0.75 → about 90 GiB for weights + KV cache pool |
| Container cap (`docker run --memory`) | 110 GiB |
| Left for the host while serving | about 20 GiB available |
| Context length served | 131,072 tokens, up to 4 concurrent requests |

Keep models and the Hugging Face cache on NVMe (`HF_HOME=/mnt/nvme/hf`) and set the cache path once so you never re-download a 30 GB checkpoint.

## 3. Size the model and quantization to the pool

Quantization decides what fits. On Blackwell you have three realistic formats, and they differ in *where* the math runs, not just in bit width.

| Format | Bits per weight | Hardware | Typical use |
|---|---|---|---|
| BF16 | 16 | Any | Quality baseline; only small and mid-size models fit |
| FP8 | 8 | Hopper-class or newer (GB10 qualifies) | Best speed/quality tradeoff for dense models |
| NVFP4 / MXFP4 | ~4.5 incl. scales | Blackwell-class | Smallest footprint; many models ship pre-quantized |

**Weight footprint ≈ parameters × bits ÷ 8.** That gives the table below (weights only, rounded):

| Model size | BF16 | FP8 | 4-bit (NVFP4/MXFP4) | Fits one GB10? |
|---|---|---|---|---|
| 8B dense | 16 GB | 8 GB | ~4.5 GB | Yes, at any format |
| 27–32B dense | 54–64 GB | 27–32 GB | 15–18 GB | Yes; 4-bit leaves most of the pool for KV cache |
| 70B dense | 140 GB | 70 GB | ~39 GB | FP8 with modest context, or 4-bit comfortably |
| ~120B MoE | 240 GB | 120 GB | ~65 GB | 4-bit only |
| 230B+ MoE | 460 GB+ | 230 GB+ | 130 GB+ | No — that is a two-Spark job |

Then add the **KV cache**, which grows with context length and concurrency:

```text
KV bytes per token = 2 (K and V) × layers × KV heads × head dim × bytes per element
Example: Llama-3.1-70B = 2 × 80 × 8 × 128 × 2 bytes (FP16) = 327,680 B ≈ 0.31 MiB per token
→ one 32k-token sequence ≈ 10 GiB of KV cache; four of them ≈ 40 GiB
```

Rules of thumb:

- Prefer a checkpoint quantized by its publisher (or by NVIDIA's ModelOpt) over one you quantize yourself at 2am. The model card tells you the format; our SGLang unit needs `--quantization modelopt_fp4` for an NVFP4 ModelOpt checkpoint.
- If no 4-bit checkpoint exists and its quality loss is unproven for your task, run FP8 and shrink the context instead. Context is the cheaper dial to turn.
- Mixture-of-experts models read only their *active* parameters per token, so they decode far faster than a dense model of the same file size. They still need the *total* size in memory.

The table above is arithmetic. For **measured** results from this box (load success, peak memory, and prefill and decode tokens/s at two context lengths per model), see [Which LLMs fit a DGX Spark (128 GB): a measured fit table](/blog/dgx-spark-which-llms-fit-128gb/).

## 4. Pick a serving stack

Every vendor playbook covers one stack. For an always-on server the choice comes down to concurrency, checkpoint format, and how much control you need over memory.

| Stack | Checkpoints | Concurrency | Pick it when |
|---|---|---|---|
| **vLLM** | HF safetensors, FP8, NVFP4 | Continuous batching, many clients | You want the most common OpenAI-compatible server; NVIDIA ships a [DGX Spark vLLM playbook](https://build.nvidia.com/spark/vllm); our [measured vLLM on DGX Spark guide](/blog/vllm-dgx-spark-gb10/) has the exact `docker run` |
| **SGLang** | HF safetensors, FP8, NVFP4 | Continuous batching, radix prefix cache | Agent workloads that reuse long prompts; speculative decoding. This is what we run |
| **llama.cpp** (`llama-server`) | GGUF | Modest; slot-based | GGUF models, minimal dependencies, quick experiments ([NVIDIA playbook](https://build.nvidia.com/spark/llama-cpp)) |
| **LM Studio / Ollama** | GGUF (+ MLX elsewhere) | Light | A desktop chat UI and one user; see [Ollama vs vLLM on DGX Spark, measured at 1, 4 and 8 users](/blog/dgx-spark-ollama-vs-vllm/) |
| **TensorRT-LLM / NIM** | Engine builds, NIM containers | High | Maximum throughput on a fixed model you will not swap weekly |

If you do run Ollama for more than one concurrent client or agent on GB10, leave room in your memory budget for parallel slots and read our [Ollama OLLAMA_NUM_PARALLEL tuning guide on GB10](/blog/ollama-gb10-num-parallel/) so 8 simultaneous requests do not queue behind a single slot.

Whatever you pick, expose one OpenAI-compatible endpoint and give it a stable `--served-model-name`. Clients then never care which engine is behind it, and you can [swap models without downtime](/blog/single-gpu-model-swap-without-downtime/) later.

## 5. Run it as docker-in-systemd

Docker gives you the prebuilt engine image, CUDA libraries and tokenizer dependencies in one artifact. Systemd gives you native restart policy, journald logging, boot ordering and a health-check contract. Use both: a systemd unit that owns a *foreground* container, not a detached one. The trade-offs are covered in depth in [Docker vs systemd on a GB10](/blog/docker-vs-systemd-gb10/).

```ini
# /etc/systemd/system/vllm.service
[Unit]
Description=vLLM OpenAI-compatible server (GB10)
After=network-online.target docker.service
Wants=network-online.target

[Service]
Restart=on-failure
RestartSec=15
TimeoutStartSec=1200
EnvironmentFile=/etc/vllm/api-key.env
ExecStartPre=-/usr/bin/docker rm -f vllm
ExecStart=/usr/bin/docker run --rm --name vllm \
  --gpus all --ipc=host --shm-size=16g \
  --memory=110g --memory-swap=110g \
  --env HF_HOME=/mnt/nvme/hf \
  -v /mnt/nvme/hf:/mnt/nvme/hf \
  -p 127.0.0.1:8000:8000 \
  vllm/vllm-openai:latest \
  --model /mnt/nvme/hf/models/your-model \
  --served-model-name local \
  --max-model-len 32768 \
  --gpu-memory-utilization 0.75 \
  --api-key ${VLLM_API_KEY} \
  --port 8000 --host 0.0.0.0
ExecStop=/usr/bin/docker stop -t 30 vllm

[Install]
WantedBy=multi-user.target
```

Notes that matter on this box:

- `--memory` equal to `--memory-swap` caps the container *and* forbids it from swapping.
- `--ipc=host` and `--shm-size` avoid shared-memory failures during startup.
- Publishing on `127.0.0.1` keeps the endpoint off the LAN unless you deliberately put a reverse proxy in front.
- `--api-key` stops other hosts from borrowing your GPU, and the key lives in an `EnvironmentFile`, not in the unit text.
- `ExecStartPre=-docker rm -f` clears a stale container left by a crash, which otherwise blocks the restart with a name conflict.
- Use the image tag the NVIDIA playbook lists for DGX Spark (arm64) rather than an amd64-only build.

The SGLang equivalent is the same shape. Our production flags are `--quantization modelopt_fp4 --mem-fraction-static 0.75 --context-length 131072 --max-running-requests 4 --sleep-on-idle`. Without `--sleep-on-idle`, the idle scheduler pins a CPU core at 100%.

## 6. Add a health check that tests readiness, not liveness

A port that accepts TCP connections tells you nothing. The engine initialises, loads weights and captures CUDA graphs before it can serve. Poll the readiness endpoint, and treat startup as a special case rather than a failure.

```bash
#!/usr/bin/env bash
# /usr/local/bin/vllm-healthcheck.sh
set -euo pipefail
MODEL=${1:-local}
if curl -fsS --max-time 5 http://127.0.0.1:8000/health >/dev/null \
   && curl -fsS --max-time 10 http://127.0.0.1:8000/v1/models \
        -H "Authorization: Bearer $VLLM_API_KEY" | grep -q "$MODEL"; then
  exit 0
fi
exit 1
```

Run it from a systemd timer:

```ini
# /etc/systemd/system/vllm-healthcheck.service
[Unit]
Description=Probe vLLM readiness
[Service]
Type=oneshot
EnvironmentFile=/etc/vllm/api-key.env
ExecStart=/usr/local/bin/vllm-healthcheck.sh local

# /etc/systemd/system/vllm-healthcheck.timer
[Unit]
Description=Run vLLM probe every 30s
[Timer]
OnBootSec=5min
OnUnitActiveSec=30s
[Install]
WantedBy=timers.target
```

Have a failed probe write to the journal and restart the unit after N consecutive failures. What you must avoid is a probe that passes because the socket is open while the engine is still loading, or one that restarts a server that is just slow to load. To track model-swap drift, unified-memory pressure, and watchdog restarts over time without alert fatigue, follow our [one-week home DGX LLM server monitoring design](/blog/watching-a-home-dgx-llm-server/).

## 7. Benchmark it with a reproducible command

Single-stream decode on a GB10 is bound by memory bandwidth (NVIDIA's spec sheet lists about 273 GB/s). Each generated token reads every *active* weight once, so a rough ceiling is bandwidth ÷ active weight bytes. A 27B model at ~4.5 bits is about 15 GB, which puts the ceiling near 18 tokens/s without tricks. That is why speculative decoding and MoE models matter so much on this box.

Measure instead of guessing. This script sends a fixed prompt three times and reports end-to-end tokens per second from the server's own `usage` counts:

```bash
#!/usr/bin/env bash
# bench.sh — usage: BASE=http://127.0.0.1:8000/v1 MODEL=local KEY=... ./bench.sh 512
N=${1:-512}
for i in 1 2 3; do
  t0=$(date +%s.%N)
  out=$(curl -s "$BASE/chat/completions" -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
    -d "{\"model\":\"$MODEL\",\"max_tokens\":$N,\"temperature\":0,
         \"messages\":[{\"role\":\"user\",\"content\":\"Write a detailed 600-word explanation of how a systemd unit restarts a crashed service.\"}]}")
  t1=$(date +%s.%N)
  python3 - "$out" "$t0" "$t1" <<'PY'
import json, sys
d = json.loads(sys.argv[1]); u = d["usage"]; dt = float(sys.argv[3]) - float(sys.argv[2])
print(f"prompt={u['prompt_tokens']} completion={u['completion_tokens']} wall={dt:.2f}s => {u['completion_tokens']/dt:.1f} tok/s")
PY
done
```

Our result (*measured* 2026-12-23, Qwen3.8-27B NVFP4, SGLang with DFlash speculative decoding, thinking disabled, 32-token prompt, 512 output tokens):

```text
prompt=32 completion=512 wall=22.84s => 22.4 tok/s
prompt=32 completion=512 wall=22.95s => 22.3 tok/s
prompt=32 completion=512 wall=22.82s => 22.4 tok/s
```

That is above the naive 18 tokens/s ceiling, because speculative decoding verifies several draft tokens per pass over the weights. Record your three lines next to the unit file, together with the exact flags. When a later upgrade "feels slower", you then have a number to compare against instead of a feeling.

## 8. Budget the load time, and decide what happens when the server is down

Two timings matter. **Cold start** is reading weights from disk plus CUDA graph capture. **Warm start** benefits from the page cache and is much faster. Time `systemctl start` until the readiness probe passes, twice: once after a reboot, once right after a stop. Our SGLang unit took **3 min 47 s** from `Started` to "ready to roll" on its last cold start (*measured* from the journal), so its `TimeoutStartSec` is 1200 s. For the full method, see [Plan model load time so the server comes up predictably](/blog/plan-model-load-time/).

Then write down the fallback before you need it:

- **Client side:** every call to the local endpoint gets a short timeout and a fallback path. Never let a 20-minute OS update silently turn into a hung production job.

```python
import os, httpx

LOCAL = "http://127.0.0.1:8000/v1"
REMOTE = os.environ["REMOTE_BASE_URL"]

def complete(payload: dict) -> dict:
    headers = {"Authorization": f"Bearer {os.environ['LOCAL_API_KEY']}"}
    try:
        r = httpx.post(f"{LOCAL}/chat/completions", json=payload,
                       headers=headers, timeout=20.0)
        r.raise_for_status()
        return r.json()
    except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError):
        r = httpx.post(f"{REMOTE}/chat/completions", json=payload,
                       headers={"Authorization": f"Bearer {os.environ['REMOTE_API_KEY']}"},
                       timeout=60.0)
        r.raise_for_status()
        return r.json()
```

- **Server side:** keep a smaller always-resident model as a degraded mode, or accept the outage and surface an explicit error instead of a hang. Both are valid; pretending you have five nines is not. If the box also runs other GPU jobs, budget them as described in [One GPU box, four workloads](/blog/one-gpu-box-multiple-workloads/).

## 9. Lock it down

- Bind to `127.0.0.1` or a VPN interface only, and open the port in the host firewall for the hosts that need it, nothing more.
- Never bind a container port to a public IP "just for testing".
- Cap journald (`SystemMaxUse=`) and Docker's `json-file` log size: a chatty engine at debug level fills a disk faster than you expect.
- Pin the image tag once it works. `latest` is for the test unit, not the production one.

If you want the systemd units, memory-planning worksheet, watchdog and a troubleshooting playbook for exactly this hardware already assembled, the DGX Spark LLM Deployment Kit is a one-time download built for vLLM on the GB10. It is the same material as above, filled in and debugged, for people who would rather not retype it.

## What to do next

1. Run the five commands in section 1 and write down the real memory total. Subtract your host reserve: that is your memory budget, not the sticker figure.
2. Use the sizing table to choose one quantized checkpoint, confirm its format on the model card, and set the context length to the smallest value your workload tolerates.
3. Write the unit from section 5, set `HF_HOME` to NVMe, and start it with `Restart=on-failure` plus a generous `TimeoutStartSec`.
4. Install the readiness probe and timer, then kill the server deliberately and confirm it recovers without help.
5. Run `bench.sh`, time one cold and one warm start, and record all three numbers in the unit file. Set client timeouts below the warm-start figure.

## Get DGX Spark LLM Deployment Kit

[**DGX Spark LLM Deployment Kit**](https://slashmaster6.gumroad.com/l/bppdqp?utm_source=blog&utm_medium=article&utm_campaign=gb10-local-llm-server-checklist) — **$79** (or $49 with code GB10EARLY), one-time payment, instant download. See the full breakdown on the [review page](/blog/dgx-spark-kit/).

## Related reading

- [Which LLMs fit a DGX Spark (128 GB)? A measured fit table](/blog/dgx-spark-which-llms-fit-128gb/)
- [vLLM on DGX Spark (GB10): the Docker command, memory use and measured tok/s](/blog/vllm-dgx-spark-gb10/)
- [Ollama vs vLLM on DGX Spark (GB10): 1, 4 and 8 users measured](/blog/dgx-spark-ollama-vs-vllm/)
- [Self-hosting AI models in 2026: the complete local LLM and DGX Spark guide](/blog/self-hosting-llm-dgx-spark-complete-guide/)
- [Docker vs systemd on a GB10: reboots, logs and GPU memory](/blog/docker-vs-systemd-gb10/)
- [Plan model load time so the server comes up predictably](/blog/plan-model-load-time/)
- [Local GPU vs cloud API: a cost model you can actually run](/blog/local-gpu-vs-cloud-api-cost/)
