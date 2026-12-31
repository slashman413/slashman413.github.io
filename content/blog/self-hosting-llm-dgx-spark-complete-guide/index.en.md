---
title: "Self-Hosting an LLM on DGX Spark (GB10): A Local LLM Guide With Measured Numbers"
seo_title: "DGX Spark Local LLM Guide: Self-Hosting on GB10, Measured"
description: "Self-host an LLM on a DGX Spark: which models fit in 128 GB, Ollama vs vLLM speed, a systemd setup and break-even cost, with numbers from our own GB10."
date: 2026-08-03
lastmod: 2027-01-01
slug: self-hosting-llm-dgx-spark-complete-guide
tags: [ai, llm, self-hosting, dgx, vllm, local-llm]
keywords: ["self hosting llm dgx spark", "dgx spark local llm guide", "dgx spark local llm", "gb10 local llm server", "dgx spark vllm"]
faq:
  - q: "Can an NVIDIA DGX Spark run a local LLM?"
    a: "Yes. All seven setups in our fit test loaded on one GB10, from Qwen3-4B to gpt-oss-120b. gpt-oss-120b in MXFP4 peaked at 61,177 MiB, and Llama 3.3 70B in Q4_K_M peaked at 46,221 MiB. The operating system sees 121 GiB of the 128 GB."
  - q: "Which LLM is best for a DGX Spark?"
    a: "For speed, a mixture-of-experts model. On our GB10, Qwen4-35B-A3B on Basalt decoded English prose at 81.1 tok/s for one request. The dense Llama 3.3 70B fits too, but it generated only 4.55 tok/s, which is slow for chat. We measured speed and memory, not answer quality."
  - q: "Should I use Ollama or vLLM on a DGX Spark?"
    a: "For one user, Ollama is enough: with 4-bit Qwen3-4B it decoded 65.0 tok/s against 66.4 for vLLM. For 8 simultaneous requests vLLM led, 386.5 tok/s in total against 321.6. Set OLLAMA_NUM_PARALLEL if you serve several people with Ollama. Without it, the total stayed at 61.8 tok/s."
  - q: "Is self-hosting on a DGX Spark cheaper than a cloud API?"
    a: "Not if a cloud provider hosts the same model. Qwen4-35B-A3B cost $0.36 per million output tokens on Alibaba Cloud and DeepInfra when we checked on 2026-12-28, and we used $6,950 as the price of the box. It pays back in months only when it replaces heavy use of a much more expensive model."
---

**Short answer:** yes, one DGX Spark (GB10) can serve a useful LLM around the clock. Start with a mixture-of-experts model in a 4-bit format. Use Ollama if you are the only user, and vLLM if several people or agents will call it at once. Run the server under systemd, and keep it bound to `127.0.0.1`.

On our own GB10:

- **What fits:** everything we loaded, up to gpt-oss-120b, which peaked at 61,177 MiB ([fit table](/blog/dgx-spark-which-llms-fit-128gb/)).
- **How fast:** Qwen4-35B-A3B on Basalt decoded English prose at 81.1 tok/s for one request, and produced 202.5 tok/s in total for five ([18-case benchmark](/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)).
- **What it costs:** if the cloud hosts the same model, the cloud is cheaper at every usage level we worked out ([cost comparison](/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)).

> **Last updated 2026-12-28.** We replaced the estimates on this page with results measured on our own GB10, and each section links to the page with the method and raw logs. We removed the RTX and Mac speeds, the memory-planning table, the two-model vLLM commands and the old payback claim, because we had no published measurement behind them. We also dropped a November speed test whose raw logs we never published.

## Which LLMs fit in 128 GB?

The operating system on our DGX Spark sees **121 GiB**, not 128 GB, and the CPU and GPU share it. Your model, its context, the OS and everything else you run come out of that one pool.

<div style="overflow-x:auto"><div style="min-width:560px">

| Model | Format | Engine | Peak memory (MiB) | Prefill (tok/s) | Generation (tok/s) |
|---|---|---|---:|---:|---:|
| Qwen3-4B | Q4_K_M | llama.cpp | 5,476 | 3,885 | 57.8 |
| Qwen3-8B | Q4_K_M | llama.cpp | 7,553 | 1,730 | 36.9 |
| gpt-oss-20b (MoE) | MXFP4 | llama.cpp | 12,050 | 3,499 | 71.4 |
| Qwen3.8-27B | NVFP4 | SGLang | 64,519 | 1,637 | 20.8 |
| Llama 3.3 70B | Q4_K_M | llama.cpp | 46,221 | 286.33 | **4.55** |
| gpt-oss-120b (MoE) | MXFP4 | llama.cpp | 61,177 | 591.34 | 29.15 ± 8.33 |

</div></div>

*Measured 2026-12-23 with short or empty context. Source: [which LLMs fit a DGX Spark 128 GB](/blog/dgx-spark-which-llms-fit-128gb/), which also has the long-context results and raw logs. The 70B and 120B rows were measured with our production model stopped.*

What this means when you choose:

- **Prefer mixture-of-experts (MoE) models.** They read only part of their weights for each token. gpt-oss-120b generated far faster than the dense Llama 3.3 70B, although it needs more memory. Its speed varied a lot between runs, so treat 29.15 as a rough figure.
- **A dense 70B model fits, but it is slow.** 4.55 tok/s is fine for overnight batch work and frustrating for chat.
- **Peak memory is not always need.** SGLang reserved most of the 64,519 MiB for the 27B model's KV cache up front. The weights took 18.79 GB.
- **Leave room for context.** Going from 8,192 to 32,768 tokens added 3,480 MiB for Qwen3-8B.

To work out the budget for a model that isn't listed, use the sizing steps in the [GB10 local LLM server checklist](/blog/gb10-local-llm-server-checklist/).

## Ollama or vLLM?

We ran the same small model, Qwen3-4B, on three engines on the same box:

<div style="overflow-x:auto"><div style="min-width:560px">

| Engine | Format | 1 user, decode (tok/s) | 4 requests, total (tok/s) | 8 requests, total (tok/s) |
|---|---|---:|---:|---:|
| vLLM | AWQ 4-bit | 66.4 | 232.2 | **386.5** |
| llama.cpp | Q4_K_M | 65.9 | 222.6 | 342.8 |
| Ollama, `OLLAMA_NUM_PARALLEL=8` | Q4_K_M | 65.0 | 216.1 | 321.6 |
| Ollama, variable unset | Q4_K_M | 63.9 | 62.3 | **61.8** |
| vLLM | BF16 | 21.4 | 97.8 | 181.4 |
| Ollama, `OLLAMA_NUM_PARALLEL=8` | BF16 | 28.2 | 91.5 | 156.8 |

</div></div>

*Measured 2026-12-27, median of five runs, 512 tokens in and 256 out. AWQ and Q4_K_M are different 4-bit formats. Source: [Ollama vs vLLM on DGX Spark](/blog/dgx-spark-ollama-vs-vllm/).*

- **One user:** pick Ollama. At 4 bits the three engines are within about 2% of each other, and Ollama is the least work.
- **Several users or agents:** pick vLLM with a 4-bit checkpoint. Our [vLLM AWQ quick run](/blog/vllm-dgx-spark-gb10/#awq-4-bit) compares it with BF16 on the same box.
- **Several users on Ollama:** set `OLLAMA_NUM_PARALLEL`. Without it, requests wait in line and the total never rises. Our [Ollama parallel guide](/blog/ollama-gb10-num-parallel/) has the exact settings and their memory cost.

These results are for one 4-billion-parameter model. Larger models may rank differently.

## Our pick for one box: Qwen4-35B-A3B

This is the model we run on our own Spark, on an engine called Basalt. It has 35 billion parameters but is a mixture-of-experts model, so it stays quick:

| Prompt | 1 request, decode (tok/s) | 5 requests, total (tok/s) | Average GPU power, 1 / 5 requests |
|---|---:|---:|---:|
| Code | 167.8 | 305.8 | 30.5 W / 35.6 W |
| English prose | 81.1 | 202.5 | 31.7 W / 33.6 W |
| Traditional Chinese | 65.3 | 177.6 | 32.7 W / 34.0 W |

*Basalt v0.11.0, thinking off. Speed measured 2026-12-25 ([Qwen4-35B-A3B guide](/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)). Power measured in a separate run on 2026-12-28 ([cost page](/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)). It is GPU power only. We had no wall meter, so the whole box draws more.*

Both Basalt and SGLang were set up for a 262,144-token context and up to five requests at once. Basalt decoded faster than SGLang in all 18 cases, but the two were not tested under matched load, so read the caveats on that page before quoting a ratio. It also has the full Basalt install, config file and systemd unit.

If you would rather use the more widely documented engine, follow the vLLM steps below.

## Set up vLLM on a DGX Spark, step by step

### 1. Check the box

```bash
uname -m      # expect aarch64: you need arm64 images
free -g       # write down the real total; ours says 121
docker run --rm --gpus all nvidia/cuda:13.0.0-base-ubuntu24.04 nvidia-smi
```

If the last command does not show the GPU, fix the NVIDIA container toolkit before you go on.

### 2. Download a 4-bit model

```bash
hf download Qwen/Qwen3-4B-AWQ \
  --revision 74d4bd2bd4bff9cafc9345221320bffb08b406a3 \
  --local-dir ~/models/Qwen3-4B-AWQ
```

Start with this small one. It is the checkpoint we benchmarked, so you can compare your speed with the table above before you try something bigger.

### 3. Start the server

```bash
docker run -d --name vllm --gpus all --shm-size=8g \
  -p 127.0.0.1:8010:8000 -v ~/models:/models \
  nvcr.io/nvidia/vllm:26.12-py3 \
  vllm serve /models/Qwen3-4B-AWQ --served-model-name local \
    --gpu-memory-utilization 0.25 --max-model-len 32768 \
    --host 0.0.0.0 --port 8000
```

This is the container and these are the settings from our benchmark, with a simpler model name.

**Do not copy `--gpu-memory-utilization 0.9` from a guide written for a graphics card.** On a DGX Spark the fraction applies to the whole shared pool. In our [vLLM test on GB10](/blog/vllm-dgx-spark-gb10/), 0.25 asked for 30.41 GiB of the 121.63 GiB vLLM could see. Check what is free first, then raise the fraction for a bigger model.

### 4. Check that it answers

```bash
until curl -sf http://127.0.0.1:8010/health; do sleep 2; done

curl -s http://127.0.0.1:8010/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"local","messages":[{"role":"user","content":"Reply with the word ready."}],"max_tokens":32}'
```

Be patient on the first start. With this checkpoint, vLLM took 132 seconds from `docker run` to ready.

### 5. Keep it running with systemd

A detached container is fine for a test. For a server that must survive crashes and reboots, let systemd own it. Remove the test container with `docker rm -f vllm`, put `VLLM_API_KEY=<your key>` in `/etc/vllm/api-key.env`, and save this as `/etc/systemd/system/vllm.service`:

```ini
[Unit]
Description=vLLM server (GB10)
After=network-online.target docker.service
Wants=network-online.target
Requires=docker.service

[Service]
EnvironmentFile=/etc/vllm/api-key.env
ExecStartPre=-/usr/bin/docker rm -f vllm
ExecStart=/usr/bin/docker run --rm --name vllm \
  --gpus all --shm-size=8g \
  -p 127.0.0.1:8010:8000 -v /home/YOUR_USER/models:/models \
  nvcr.io/nvidia/vllm:26.12-py3 \
  vllm serve /models/Qwen3-4B-AWQ --served-model-name local \
    --gpu-memory-utilization 0.25 --max-model-len 32768 \
    --api-key ${VLLM_API_KEY} --host 0.0.0.0 --port 8000
ExecStop=/usr/bin/docker stop -t 30 vllm
Restart=on-failure
RestartSec=15

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now vllm
journalctl -u vllm -f
```

Requests now need an `Authorization: Bearer <your key>` header. We benchmarked the container, not this unit, so test a crash and a reboot yourself before you rely on it. [Docker vs systemd on a GB10](/blog/docker-vs-systemd-gb10/) explains the trade-offs.

> **Want this done for you?** Our [DGX Spark deployment kit ($79)](/blog/dgx-spark-kit/) has systemd units, a memory worksheet and a troubleshooting playbook for running two vLLM models on one Spark. [Get it on Gumroad](https://slashmaster6.gumroad.com/l/bppdqp?utm_source=blog&utm_medium=seo&utm_campaign=self-hosting-inline-callout). You don't need it to follow this guide.

## Before you rely on it

1. **Test real answers, not just the port.** A server can accept connections while the engine is stuck. Send a short prompt on a timer and alert if no text comes back.
2. **Give every client a timeout and a fallback**, so a reboot does not hang your jobs.
3. **Keep it private.** Leave it on `127.0.0.1`, or put a VPN or an authenticated proxy in front.
4. **Pin the image tag.** Move to a new one on purpose, after a test.

The [GB10 server checklist](/blog/gb10-local-llm-server-checklist/) covers all of this with a health-check timer, client fallback code and a benchmark script. For what to log once it is live, see our [home DGX server monitoring design](/blog/watching-a-home-dgx-llm-server/).

## What does it cost, compared with the cloud?

We compared a $6,950 DGX Spark with December 2026 API prices. NVIDIA's listings conflicted when we checked, so look up the current price before you buy. This is **heavy use**: 300 million input and 100 million output tokens a month.

| Replacing | API bill per month | Break-even |
|---|---:|---:|
| The same Qwen4-35B-A3B, hosted | $54 | 128.7 to 319.0 months |
| Claude Sonnet 5.6 or GPT-6.2 Sol | $1,600 | 4.3 to 4.4 months |
| Claude Opus 5.6 | $3,200 | 2.2 months |

*The shorter time assumes free electricity. The longer one assumes 240 W nonstop. Source: [DGX Spark vs cloud API cost](/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/), with the prices, formula, and light and medium use.*

**The last two rows do not compare equal models.** They only hold if the local 35B model does the work well enough, and we have not tested that. Try the hosted version on your own tasks first, because it costs very little.

A quick rule: the box has to replace about **$322 of API spending a month** to pay back in 24 months.

## Is a DGX Spark worth it for local LLMs?

**A good fit if you:**

- need prompts and data to stay on your own hardware
- run several agents or users against one shared server
- want large MoE models on one small box, with NVIDIA's own software stack

**A poor fit if you:**

- only want to save money and could use the same open model in the cloud
- need fast chat with a dense 70B model
- need the answer quality of the top hosted models, which we have not compared

**What we have no published measurements for:** answer quality, FP8 or NVFP4 checkpoints on vLLM, two vLLM models side by side, and power at the wall.

## Next steps

- [Which LLMs fit a DGX Spark 128 GB?](/blog/dgx-spark-which-llms-fit-128gb/): choose a model by memory and speed
- [Ollama vs vLLM on DGX Spark](/blog/dgx-spark-ollama-vs-vllm/): choose an engine
- [Deploy Qwen4-35B-A3B on a DGX Spark](/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/): the setup we run
- [GB10 local LLM server checklist](/blog/gb10-local-llm-server-checklist/): make it reliable
- [DGX Spark vs cloud API cost](/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/): check the money first
- [DGX Spark deployment kit](/blog/dgx-spark-kit/), or [buy it on Gumroad](https://slashmaster6.gumroad.com/l/bppdqp?utm_source=blog&utm_medium=seo&utm_campaign=self-hosting-llm-dgx-spark-complete-guide): paid setup files for two vLLM models
