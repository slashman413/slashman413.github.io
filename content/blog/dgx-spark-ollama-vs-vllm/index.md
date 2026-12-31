---
title: "Ollama vs vLLM on DGX Spark (GB10): Measured at 1, 4 and 8 Users"
seo_title: "Ollama vs vLLM on DGX Spark (GB10): Measured tok/s"
description: "Ollama vs vLLM on DGX Spark, measured on one GB10 with Qwen3-4B: tok/s, time to first token, and throughput at 4 and 8 users, with llama.cpp and raw logs."
date: "2026-12-27T03:00:00+08:00"
lastmod: "2027-01-01T00:05:00+08:00"
draft: false
slug: "dgx-spark-ollama-vs-vllm"
author: "Wayne Chang"
tags: ["ollama", "vllm", "llama-cpp", "gb10", "dgx-spark", "local-llm", "benchmark"]
keywords: ["dgx spark ollama vs vllm", "ollama vs vllm gb10", "dgx spark ollama", "dgx spark vllm", "llama.cpp vs vllm dgx spark", "OLLAMA_NUM_PARALLEL"]
faq:
  - q: "Is Ollama or vLLM faster on a DGX Spark?"
    a: "It depends on the number of users and the quantization. With Qwen3-4B at the same BF16 precision on our GB10, Ollama decoded 28.2 tok/s for one user and vLLM 21.4. At 8 simultaneous requests vLLM produced 181.4 tok/s in total and Ollama 156.8. With 4-bit models the two are close for one user (vLLM with AWQ 66.4 tok/s, Ollama with Q4_K_M 65.0), and vLLM leads at 8 requests, 386.5 tok/s against 321.6."
  - q: "Can Ollama handle several users at once on a DGX Spark?"
    a: "Yes, if you give it parallel slots. With OLLAMA_NUM_PARALLEL=8, Ollama 0.40.25 served 8 simultaneous Qwen3-4B Q4_K_M requests at 321.6 tok/s in total. With the variable unset, the same test gave 61.8 tok/s and the median wait for a first token was 14.6 seconds."
  - q: "Is Ollama slower than llama.cpp on a DGX Spark?"
    a: "Only slightly in our runs. On Qwen3-4B Q4_K_M, Ollama decoded 65.0 tok/s for one user against 65.9 for llama-server, and 321.6 against 342.8 tok/s in total at 8 requests. Ollama 0.40.25 starts its own bundled llama-server, so similar speed is expected."
  - q: "When should I use vLLM on a DGX Spark?"
    a: "Use vLLM when you serve several clients at once and have a safetensors checkpoint, ideally a 4-bit one. It had the highest throughput at 8 requests both at BF16 (181.4 tok/s) and at 4 bits with AWQ (386.5 tok/s). For one user at BF16, Ollama and llama.cpp were faster. At 4 bits all three were within about 2% of each other."
---

**Short answer:** for one user, run Ollama or llama.cpp: at 4 bits they were within about 2% of vLLM, and they start much faster. For 8 simultaneous requests, vLLM was the fastest, by about 10% over llama.cpp at BF16 and 13% at 4 bits. The choice of quantization mattered more than the choice of engine: moving vLLM from BF16 to a 4-bit AWQ checkpoint raised its total at 8 requests from 181.4 to 386.5 tok/s, and Ollama with a 4-bit model reached 321.6. And set `OLLAMA_NUM_PARALLEL`, because without it Ollama's throughput stayed at 61.8 tok/s.

## Results: Qwen3-4B on one GB10

Each request had 512 tokens in and 256 out. The figures are medians of five measured runs, taken on 2026-12-27.

| Engine | Quantization | 1 user, decode tok/s | 1 user, TTFT (ms) | 4 requests, aggregate tok/s | 8 requests, aggregate tok/s |
|---|---|---|---|---|---|
| vLLM | BF16 | 21.4 | 92 | 97.8 | 181.4 |
| vLLM | AWQ 4-bit (`Qwen/Qwen3-4B-AWQ`) | 66.4 | 98 | 232.2 | 386.5 |
| llama.cpp (llama-server) | BF16 | 28.2 | 116 | 93.7 | 164.5 |
| Ollama | BF16 | 28.2 | 153 | 91.5 | 156.8 |
| llama.cpp (llama-server) | Q8_0 | 48.7 | 118 | 161.8 | 264.9 |
| Ollama | Q8_0 | 48.2 | 154 | 156.6 | 251.4 |
| llama.cpp (llama-server) | Q4_K_M | 65.9 | 125 | 222.6 | 342.8 |
| Ollama | Q4_K_M | 65.0 | 171 | 216.1 | 321.6 |

"Aggregate" is the total output of all simultaneous requests. We did not measure 8-bit models on vLLM.

**4-bit vLLM (added 2026-12-27):** the AWQ checkpoint made vLLM 3.1× faster than BF16 for one user and 2.1× faster in total at 8 requests. Against Ollama with Q4_K_M it was about level for one user (66.4 against 65.0 tok/s) and 20% ahead at 8 requests (386.5 against 321.6). AWQ and Q4_K_M are different 4-bit formats, so this compares two practical 4-bit setups, not identical weights. To run it yourself, copy the [vLLM AWQ 4-bit quick run for GB10](/blog/vllm-dgx-spark-gb10/#awq-4-bit).

Three things stand out:

1. **At the same precision, the winner depends on the load.** With BF16 weights, llama.cpp and Ollama were about 32% faster than vLLM for one user. At 4 requests the three were within 7% of each other. At 8, vLLM led llama.cpp by 10%.
2. **Quantization moves the numbers more than the engine does.** Going from BF16 to Q4_K_M on llama.cpp raised single-user speed 2.3× and 8-request throughput 2.1×.
3. **vLLM starts answering sooner.** Its median time to first token was the lowest of the BF16 rows at every level:

| Median TTFT, BF16 | 1 request | 4 requests | 8 requests |
|---|---|---|---|
| vLLM | 92 ms | 344 ms | 521 ms |
| llama.cpp | 116 ms | 475 ms | 721 ms |
| Ollama | 153 ms | 582 ms | 1131 ms |

## Ollama's parallel setting changes the result

Some published DGX Spark tests show Ollama's total throughput staying nearly flat as users are added, for example [vorluxai's 10-user test](https://vorluxai.com/en/blog/ollama-vs-vllm-small-office-measured-en/) of a 7B model at 16-bit precision. We saw the same pattern when we left `OLLAMA_NUM_PARALLEL` unset:

| Ollama, Q4_K_M | 1 user, decode tok/s | 1 user, TTFT (ms) | 4 requests, aggregate tok/s | 8 requests, aggregate tok/s | Median TTFT at 8 |
|---|---|---|---|---|---|
| `OLLAMA_NUM_PARALLEL=8` | 65.0 | 171 | 216.1 | 321.6 | 1026 ms |
| Variable unset | 63.9 | 164 | 62.3 | 61.8 | 14628 ms |

Without the setting, requests wait in line and are answered one at a time. With it, Ollama reserves a separate context for every slot, so memory use grows with the number of slots. We used 8 slots of 4,096 tokens; see our [Ollama OLLAMA_NUM_PARALLEL tuning guide on GB10](/blog/ollama-gb10-num-parallel/) for the full before/after memory snapshots, GGUF import commands, and per-run ranges across Q4_K_M, Q8_0, and BF16.

If you run Ollama as a service, set it there:

```bash
sudo systemctl edit ollama      # then add the lines below, and restart the service
[Service]
Environment="OLLAMA_NUM_PARALLEL=8"
Environment="OLLAMA_CONTEXT_LENGTH=4096"
```

We passed the same variables on the command line, not through systemd. Once you move vLLM or Ollama from ad-hoc benchmarks into a 24/7 service, compare [running vLLM in Docker versus a systemd unit on a GB10](/blog/docker-vs-systemd-gb10/) for reboot recovery, journald log capture, and unified-memory bounds.

## When to use which

| Your situation | Use | Why, from these runs |
|---|---|---|
| One person, one chat | Ollama, or llama.cpp | 65.0 and 65.9 tok/s with Q4_K_M |
| A few users or agents, and you already have a 4-bit GGUF | Ollama with `OLLAMA_NUM_PARALLEL` set, or `llama-server -np 8` | 321.6 and 342.8 tok/s in total at 8 requests |
| Several clients, and a 4-bit AWQ checkpoint exists | vLLM | 386.5 tok/s in total at 8 requests, the highest in the test |
| Several clients on a full-precision safetensors model | vLLM | 181.4 tok/s at 8 requests, against 164.5 for llama.cpp |
| A fast first token under load matters most | vLLM | 509 ms (AWQ) and 521 ms (BF16) median at 8 requests, the two lowest in the test |
| Little memory to spare | Ollama or llama.cpp | 7,341 and 7,263 MiB with Q4_K_M, against 29,221 MiB for vLLM with AWQ and 32,081 MiB with BF16 |

vLLM's memory figure is a setting, not a need: we asked for 25% of the pool, and it filled the space beyond the weights with KV cache. The AWQ weights themselves took 2.5 GiB, against 7.56 GiB for BF16. The [vLLM on DGX Spark guide](/blog/vllm-dgx-spark-gb10/) explains how to size it.

Startup differs too. vLLM took 134 seconds from `docker run` to ready with BF16 and 132 with AWQ, and `llama-server` took 3.6 seconds with the Q4_K_M file. Ollama loads the model on the first request, and that request waited between 4 and 51 seconds for its first token across our four Ollama runs. Treat these as rough: we did not repeat startup under controlled conditions. For day-to-day uptime tracking, load-time drift, and memory-pressure alerts on a 24/7 box, see our [one-week home DGX LLM server monitoring design](/blog/watching-a-home-dgx-llm-server/).

## How we measured

- **One client for every engine.** A small asyncio script streams `/v1/chat/completions` from each server's OpenAI-compatible endpoint. No engine used its own benchmark tool.
- **One fixed prompt set.** 104 unique prompts, each exactly 512 tokens after the Qwen3 chat template, 256 output tokens, temperature 0, thinking off. Each prompt starts with a different number, so a prefix cache cannot reuse earlier work. Every request returned 256 tokens.
- **Three warmup runs, then five measured runs**, at each concurrency level. One run is a burst of 1, 4 or 8 simultaneous requests. Tables show the median.
- **Decode tok/s** is tokens after the first, divided by the time from first to last token. **Aggregate tok/s** is all output tokens divided by the wall time of the burst, prefill included. **TTFT** is request sent to first token received.
- **One engine on the GPU at a time**, each fully unloaded before the next.
- **The same weights where it matters.** The BF16 GGUF was converted from the exact safetensors files vLLM loads, and the Q8_0 file was quantized from that GGUF. The Q4_K_M file is Qwen's own download.
- **The 4-bit vLLM checkpoint** is Qwen's own AWQ build, [`Qwen/Qwen3-4B-AWQ`](https://huggingface.co/Qwen/Qwen3-4B-AWQ), revision `74d4bd2bd4bff9cafc9345221320bffb08b406a3`. vLLM ran it with its `MarlinLinearKernel`. The container, vLLM flags, prompts, client and concurrency levels were the same as in the BF16 run; only the model path changed. vLLM's memory, sampled once a second, peaked at 29,221 MiB.

| Item | Value |
|---|---|
| System | NVIDIA DGX Spark (OEM "AI TOP ATOM"), GB10, 121 GiB visible to the OS |
| OS / driver | Ubuntu 24.04.4 LTS, DGX OS 7.4.0, driver 580.173.02 (CUDA 13.0) |
| vLLM | `nvcr.io/nvidia/vllm:26.12-py3` (vLLM 0.35.0 dev build) |
| llama.cpp | `b13655`, commit `d7d2761`, CUDA build |
| Ollama | 0.40.25 (snap), which starts its own bundled `llama-server` |
| Also resident | Our production LLM server (23,302 MiB) and an idle ComfyUI (17,079 MiB) |

### The exact commands

```bash
# vLLM, BF16
docker run -d --name vllm-bench --gpus all --shm-size=8g \
  -p 127.0.0.1:8010:8000 -v ~/models:/models \
  nvcr.io/nvidia/vllm:26.12-py3 \
  vllm serve /models/Qwen3-4B --served-model-name qwen3-4b \
    --gpu-memory-utilization 0.25 --max-model-len 32768 \
    --host 0.0.0.0 --port 8000

# vLLM, AWQ 4-bit: the same command with /models/Qwen3-4B-AWQ, downloaded with
hf download Qwen/Qwen3-4B-AWQ \
  --revision 74d4bd2bd4bff9cafc9345221320bffb08b406a3 \
  --local-dir ~/models/Qwen3-4B-AWQ

# llama.cpp: 8 slots of 4,096 tokens each
llama-server -m Qwen3-4B-BF16.gguf --alias qwen3-4b -ngl 99 -fa on \
  -np 8 -c 32768 --jinja --cache-ram 0 --host 127.0.0.1 --port 8012

# Ollama: 8 parallel slots of 4,096 tokens each
OLLAMA_HOST=127.0.0.1:11435 OLLAMA_NUM_PARALLEL=8 \
OLLAMA_CONTEXT_LENGTH=4096 OLLAMA_FLASH_ATTENTION=1 ollama serve
```


## Caveats

- **vLLM's single-user BF16 result looks low.** Each vLLM request decoded at about 25 tok/s when four ran together, faster than the 21.4 tok/s it managed alone. Our [earlier vLLM test](/blog/vllm-dgx-spark-gb10/) showed the same pattern, and we have not found the cause. The AWQ run did not show it: 66.4 tok/s alone, about 63 with four.
- **One small model.** Qwen3-4B is 4 billion parameters. Larger and mixture-of-experts models may rank differently. For a 35-billion-parameter mixture-of-experts model on the same box, see our [Qwen4-35B-A3B setup guide with SGLang and Basalt measurements](/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/).
- **One 4-bit format per engine.** vLLM ran AWQ; Ollama and llama.cpp ran Q4_K_M. FP8 and NVFP4 on vLLM were not measured.
- **Eight requests at most.** That earlier vLLM test reached 260.22 tok/s at 16 requests, with 1,024-token prompts and a different client. We did not run Ollama or llama.cpp at 16.
- **Short prompts.** 512 tokens in and 256 out. Long contexts were not measured here.
- **A shared machine.** Our production model server stayed loaded the whole time. Its log shows no requests during the runs.
- **Not every setting is identical.** We turned off `llama-server`'s host-memory prompt cache (`--cache-ram 0`), and Ollama kept its defaults, including a different batch size. That may explain some of the small gap between those two.
- **Speed only.** We did not compare answer quality between BF16, Q8_0, Q4_K_M and AWQ.

## Raw logs

- Summary: [results.csv](/gb10-measurements/2026-12-27/results.csv) · [env.txt](/gb10-measurements/2026-12-27/env.txt)
- Run logs: [vllm-BF16](/gb10-measurements/2026-12-27/vllm-BF16.log.txt) · [vllm-AWQ](/gb10-measurements/2026-12-27/vllm-AWQ.log.txt) · [llamacpp-BF16](/gb10-measurements/2026-12-27/llamacpp-BF16.log.txt) · [llamacpp-Q8_0](/gb10-measurements/2026-12-27/llamacpp-Q8_0.log.txt) · [llamacpp-Q4_K_M](/gb10-measurements/2026-12-27/llamacpp-Q4_K_M.log.txt) · [ollama-BF16](/gb10-measurements/2026-12-27/ollama-BF16.log.txt) · [ollama-Q8_0](/gb10-measurements/2026-12-27/ollama-Q8_0.log.txt) · [ollama-Q4_K_M](/gb10-measurements/2026-12-27/ollama-Q4_K_M.log.txt) · [ollama-default-Q4_K_M](/gb10-measurements/2026-12-27/ollama-default-Q4_K_M.log.txt)
- Per-run data: [vllm-BF16](/gb10-measurements/2026-12-27/vllm-BF16.jsonl.txt) · [vllm-AWQ](/gb10-measurements/2026-12-27/vllm-AWQ.jsonl.txt) · [vllm-AWQ memory samples](/gb10-measurements/2026-12-27/vllm-AWQ.mem.csv) · [llamacpp-BF16](/gb10-measurements/2026-12-27/llamacpp-BF16.jsonl.txt) · [llamacpp-Q8_0](/gb10-measurements/2026-12-27/llamacpp-Q8_0.jsonl.txt) · [llamacpp-Q4_K_M](/gb10-measurements/2026-12-27/llamacpp-Q4_K_M.jsonl.txt) · [ollama-BF16](/gb10-measurements/2026-12-27/ollama-BF16.jsonl.txt) · [ollama-Q8_0](/gb10-measurements/2026-12-27/ollama-Q8_0.jsonl.txt) · [ollama-Q4_K_M](/gb10-measurements/2026-12-27/ollama-Q4_K_M.jsonl.txt) · [ollama-default-Q4_K_M](/gb10-measurements/2026-12-27/ollama-default-Q4_K_M.jsonl.txt)
- Scripts: [bench_client.py](/gb10-measurements/2026-12-27/bench_client.py.txt) · [make_prompts.py](/gb10-measurements/2026-12-27/make_prompts.py.txt) · [run_one.sh](/gb10-measurements/2026-12-27/run_one.sh.txt) · [watch_mem.sh](/gb10-measurements/2026-12-27/watch_mem.sh.txt) · [run_ollama_default.sh](/gb10-measurements/2026-12-27/run_ollama_default.sh.txt) · [summarize.py](/gb10-measurements/2026-12-27/summarize.py.txt)

We replaced local paths and the production server's name in the logs, and changed nothing else.

## Related reading

- [vLLM on DGX Spark (GB10): Docker command, memory use and measured tok/s](/blog/vllm-dgx-spark-gb10/)
- [Which LLMs fit a DGX Spark (128 GB)? A measured fit table](/blog/dgx-spark-which-llms-fit-128gb/)
- [GB10 local LLM server: a DGX Spark setup checklist](/blog/gb10-local-llm-server-checklist/)
- [DGX Spark dual-model vLLM deployment kit](/blog/dgx-spark-kit/)
