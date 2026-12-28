---
title: "DGX Spark vs Cloud API Cost: Measured Speed, Power and Break-Even"
seo_title: "DGX Spark vs Cloud API Cost: Measured Break-Even"
description: "DGX Spark vs cloud API cost, using throughput and GPU power measured on one GB10. Break-even months for light, medium and heavy use at December 2026 prices."
date: "2026-08-06T08:00:00+08:00"
lastmod: "2026-12-28T13:19:15+08:00"
draft: false
hide_dgx_offer: true
slug: "dgx-spark-vs-cloud-llm-services-analysis-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "cloud-api", "cost", "qwen", "basalt", "benchmark"]
keywords: ["dgx spark vs cloud api cost", "dgx spark break even", "dgx spark cost per million tokens", "dgx spark power consumption", "local llm vs api cost"]
faq:
  - q: "Is a DGX Spark cheaper than a cloud API?"
    a: "Not if you can use the same model in the cloud. Qwen4-35B-A3B costs $0.06 per million input tokens and $0.36 per million output tokens on Alibaba Cloud and DeepInfra (read 2026-12-28). At 300 million input and 100 million output tokens a month that is $54, so a $6,950 DGX Spark takes more than ten years to pay back even with free electricity. It can pay back in months only if it replaces heavy use of an expensive model, and only if the local model is good enough for that work."
  - q: "How much power does a DGX Spark use while generating text?"
    a: "nvidia-smi reported an average GPU power of 33.6 W while Basalt generated text with Qwen4-35B-A3B on our GB10, with a peak sample of 40.1 W, and 9.5 W idle before the run. That is GPU power only, not wall power. We had no wall meter. The supplied power adapter is rated at 240 W."
  - q: "How big does my API bill have to be before a DGX Spark pays for itself?"
    a: "At a hardware price of $6,950, and assuming the box draws its full 240 W all month at $0.1864 per kWh, you need to replace about $322 of API spending a month to break even in 24 months, or about $225 a month for 36 months."
---

**Short answer:** if a cloud provider hosts the same model, **the cloud is cheaper at every usage level we worked out**. Qwen4-35B-A3B costs $0.36 per million output tokens on Alibaba Cloud and DeepInfra. A DGX Spark costs $6,950 before it generates anything. At 100 million output tokens a month, the hosted bill is $54, and the hardware needs more than ten years to pay back.

The box can pay for itself in months only when it replaces heavy use of a far more expensive model, such as Claude Opus 5.6 or GPT-6.2 Sol. **Those models and the 35B model we run locally are not equal in quality**, so that comparison only holds for work the smaller model does well enough.

The speeds and GPU power below were measured on our own DGX Spark (GB10). All prices were read on 2026-12-28.

## Prices we used

| Item | Price | Source |
|---|---:|---|
| NVIDIA DGX Spark, 128 GB / 4 TB | $6,950 | [NVIDIA Marketplace](https://marketplace.nvidia.com/en-us/enterprise/personal-ai-supercomputers/dgx-spark/) (see note) |
| Qwen4-35B-A3B, Alibaba Cloud (International) | $0.06 in / $0.36 out | [Alibaba Cloud Model Studio](https://www.alibabacloud.com/help/en/model-studio/model-pricing) |
| Qwen4-35B-A3B, DeepInfra | $0.06 in / $0.36 out | [DeepInfra](https://deepinfra.com/Qwen/Qwen4-35B-A3B) |
| Claude Haiku 5.5, prompts up to 100,000 tokens | $0.10 in / $0.50 out | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| Claude Sonnet 5.6 | $2 in / $10 out | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| Claude Opus 5.6 | $4 in / $20 out | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| GPT-6 Luna, prompts up to 272,000 tokens | $0.10 in / $0.50 out | [OpenAI](https://developers.openai.com/api/docs/pricing) |
| GPT-6.2 Sol, prompts up to 272,000 tokens | $2 in / $10 out | [OpenAI](https://developers.openai.com/api/docs/pricing) |
| Electricity, US average home rate, October 2026 | $0.1864 per kWh | [US EIA, table 5.6.A](https://www.eia.gov/electricity/monthly/epm_table_grapher.php?t=epmt_5_6_a) |

API prices are US dollars per million tokens, at standard rates without batch or prompt-cache discounts. Tax and shipping are left out.

**Note on the hardware price:** NVIDIA's store blocks automated page loads, so the $6,950 price comes from a search tool's summary of its listing, not from the page itself. The summary said that listing was for one unit and marked out of stock. [The Register](https://www.theregister.com/a/5300622) reported the same $6,950 price in October. The same summary said that an [NVIDIA store category page](https://marketplace.nvidia.com/en-us/enterprise/personal-ai-supercomputers/) listed one unit at $6,499.99 and a two-unit bundle at $6,950. We could not settle the conflict. Check the live price, then put it in the formula below.

## What we measured: speed and GPU power

The two speed columns are the Basalt results from our [18-case Qwen4-35B-A3B benchmark](https://github.com/slashman413/dgx-spark-field-notes/tree/777cc474d9b014c3b9384743a46ac28f34324392/qwen4-35b-a3b), measured on 2026-12-25. On 2026-12-28 we ran the same 18 cases again and logged GPU power with `nvidia-smi` twice a second.

<div style="overflow-x:auto"><div style="min-width:860px">

| # | Prompt | Thinking | Conc | Basalt per-req (tok/s) | Basalt agg (tok/s) | GPU W | J per token | Electricity per 1M output (GPU only) | Flag |
|---:|---|---|---:|---:|---:|---:|---:|---:|---|
| 1 | code | off | 1 | 167.8 | 157.8 | 30.5 | 0.18 | $0.009 | a |
| 2 | code | off | 2 | 117.7 | 196.1 | 30.8 | 0.13 | $0.007 | a |
| 3 | code | off | 3 | 90.8 | 239.9 | 32.5 | 0.11 | $0.006 | a |
| 4 | code | off | 4 | 78.4 | 279.0 | 34.1 | 0.10 | $0.005 | a |
| 5 | code | off | 5 | 70.1 | 305.8 | 35.6 | 0.09 | $0.005 | a |
| 6 | prose | off | 1 | 81.1 | 78.8 | 31.7 | 0.33 | $0.017 | a |
| 7 | prose | off | 2 | 65.1 | 123.4 | 32.8 | 0.23 | $0.012 | a |
| 8 | prose | off | 3 | 56.2 | 157.5 | 34.9 | 0.19 | $0.010 |  |
| 9 | prose | off | 4 | 48.8 | 181.7 | 33.7 | 0.16 | $0.008 |  |
| 10 | prose | off | 5 | 43.9 | 202.5 | 33.6 | 0.14 | $0.007 |  |
| 11 | zh | off | 1 | 65.3 | 64.0 | 32.7 | 0.45 | $0.023 |  |
| 12 | zh | off | 2 | 55.8 | 108.0 | 33.7 | 0.28 | $0.014 |  |
| 13 | zh | off | 3 | 47.2 | 135.2 | 35.5 | 0.23 | $0.012 |  |
| 14 | zh | off | 4 | 42.0 | 158.7 | 34.2 | 0.19 | $0.010 |  |
| 15 | zh | off | 5 | 40.2 | 177.6 | 34.0 | 0.17 | $0.009 |  |
| 16 | code | on | 1 | 131.4 | 125.6 | 33.4 | 0.21 | $0.011 | b |
| 17 | prose | on | 1 | 89.1 | 86.5 | 33.1 | 0.33 | $0.017 | b |
| 18 | zh | on | 1 | 91.9 | 89.2 | 33.0 | 0.34 | $0.018 | b |

</div></div>

- **Per-req** is the decode speed each request saw. **Agg** is all output tokens divided by wall time, across all concurrent requests (**Conc**). **zh** is a Traditional Chinese essay prompt.
- **GPU W** is the average GPU power while that case ran. **J per token** is GPU energy per output token, using the speed of the power run.
- **Electricity** turns that GPU energy into dollars per million output tokens.

**Flags**

- **a (rows 1–7):** in the original benchmark, SGLang was handling unrelated traffic during these rows. The Basalt speeds shown here are not affected, but the Basalt-to-SGLang speedups in the recipe are not clean for these rows.
- **b (rows 16–18):** Basalt capped thinking at 240 tokens in the original run, so these rows may not match longer reasoning.
- **All rows:** the original run shared the box with a synthetic 39 GiB memory load. The power run did not, and it was 3% to 27% faster in total throughput. Where break-even and generation time depend on speed, they use the slower 25 December speeds. J per token and electricity per 1M output use the 28 December power run.

### GPU power is not wall power

While generating, the GPU averaged **33.6 W**, with a highest sample of 40.1 W. It idled at 9.5 W before the run and 10.8 W after it.

**This is GPU power only.** The GB10 gave us no reading for the whole system, and we had no wall meter. The CPU, memory, SSD, network, fans and power-supply losses are not included, so the real figure at the wall is higher.

To avoid guessing, the break-even table uses two limits:

- **Lowest possible cost:** free electricity.
- **Highest possible cost:** the full [240 W rating of NVIDIA's power adapter](https://docs.nvidia.com/dgx/dgx-spark/hardware.html), all day, every day. That is 172.8 kWh in a 30-day month, or $32.21.

Your real result falls between the two.

## The break-even formula

```text
API bill per month  = (input tokens × input price + output tokens × output price) ÷ 1,000,000
electricity / month = average watts ÷ 1000 × 720 hours × price per kWh
break-even months   = hardware price ÷ (API bill per month − electricity per month)
```

If the API bill is smaller than the electricity bill, the box never pays back.

## Results for light, medium and heavy use

We assumed three input tokens for every output token. That ratio is our assumption, not a measurement.

| Use | Input / month | Output / month | Generation time on the Spark |
|---|---:|---:|---:|
| Light | 3 million | 1 million | 1.4 hours |
| Medium | 30 million | 10 million | 13.7 hours |
| Heavy | 300 million | 100 million | 137.2 hours |

Generation time uses 202.5 tok/s, the total for five English prose requests at once (row 10). Reading the input takes extra time, which we did not measure.

<div style="overflow-x:auto"><div style="min-width:600px">

| Compared with | Use | API bill / month | Break-even, free electricity | Break-even, 240 W nonstop |
|---|---|---:|---:|---:|
| Qwen4-35B-A3B on Alibaba or DeepInfra | Light | $0.54 | Over 100 years | Never |
| Qwen4-35B-A3B on Alibaba or DeepInfra | Medium | $5.40 | Over 100 years | Never |
| Qwen4-35B-A3B on Alibaba or DeepInfra | Heavy | $54.00 | 128.7 months | 319.0 months |
| Claude Haiku 5.5 or GPT-6 Luna | Light | $0.80 | Over 100 years | Never |
| Claude Haiku 5.5 or GPT-6 Luna | Medium | $8.00 | 868.8 months | Never |
| Claude Haiku 5.5 or GPT-6 Luna | Heavy | $80.00 | 86.9 months | 145.4 months |
| Claude Sonnet 5.6 or GPT-6.2 Sol | Light | $16.00 | 434.4 months | Never |
| Claude Sonnet 5.6 or GPT-6.2 Sol | Medium | $160.00 | 43.4 months | 54.4 months |
| Claude Sonnet 5.6 or GPT-6.2 Sol | Heavy | $1,600.00 | 4.3 months | 4.4 months |
| Claude Opus 5.6 | Light | $32.00 | 217.2 months | Never |
| Claude Opus 5.6 | Medium | $320.00 | 21.7 months | 24.1 months |
| Claude Opus 5.6 | Heavy | $3,200.00 | 2.2 months | 2.2 months |

</div></div>

"Never" means the API costs less per month than 240 W of nonstop electricity.

**A quick rule:** with electricity at the 240 W limit, the box has to replace about **$322 of API spending a month** to pay back in 24 months, or about **$225 a month** for 36 months.

## Where the cloud is cheaper

- **The same model, at any of these levels.** Even heavy use costs $54 a month hosted.
- **The same model, with the Spark running flat out.** At 202.5 tok/s around the clock, the box makes about 525 million output tokens in a month. Those cost $188.96 at $0.36 per million, so payback takes 36.8 to 44.3 months, counting output tokens only.
- **Small, low-priced models.** Against Claude Haiku 5.5 or GPT-6 Luna, heavy use takes more than seven years to pay back.
- **Light use of anything.** Even Claude Opus 5.6 costs $32 a month at the light level.

Electricity is not what makes the Spark expensive. At the 240 W limit it adds about $0.06 per million output tokens at 202.5 tok/s. The hardware is the cost: spread over 36 months of nonstop generation, it works out at about $0.37 per million output tokens, roughly the hosted price on its own.

## Where a DGX Spark can be cheaper

- **Heavy use of an expensive model, moved to the local one.** At the heavy level, payback is 4.3 to 4.4 months against Claude Sonnet 5.6 or GPT-6.2 Sol, and 2.2 months against Claude Opus 5.6.
- **Medium use of the most expensive one.** Against Claude Opus 5.6, payback is 21.7 to 24.1 months.

**These rows do not compare equal models.** Qwen4-35B-A3B is a 35-billion-parameter open model, and we run a 4-bit version of it. We did not test its answer quality against Claude or GPT models. Try your own tasks on the hosted Qwen4-35B-A3B first. It costs cents, and it tells you whether the local model could replace what you pay for now.

There are also reasons to buy one that this page does not price: keeping data on your own hardware, working offline, fine-tuning, or running jobs other than text generation.

## What this comparison leaves out {#caveats}

- **Prompt caching.** Cached input costs far less on most APIs, and coding agents resend a lot of input. That lowers the cloud bill and makes break-even slower.
- **Prompt-processing time.** The benchmark used short prompts, so we don't know how long 300 million input tokens would take on the Spark.
- **Your time, repairs and resale value.** Setup and upkeep add cost. Selling the box later would reduce it.
- **Price changes.** Every price here can change. The formula will still work.
- **Other hosts.** [OpenRouter](https://openrouter.ai/qwen/qwen4-35b-a3b) lists providers for the same model from $0.02 in / $0.15 out, which makes the cloud cheaper still.
- **One machine, one model, one engine.** We measured Qwen4-35B-A3B on Basalt v0.11.0, with at most five requests at once.

## If you still want to run it locally

Our guide to [deploying Qwen4-35B-A3B on a DGX Spark](/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/) has the Basalt install, the config, a systemd unit and the full comparison with SGLang. If you have a different model in mind, check [which LLMs fit in the DGX Spark's 128 GB](/blog/dgx-spark-which-llms-fit-128gb/) before you buy. Bigger models run slower, which pushes break-even further out.

## Raw data

- Power: [nvidia-smi log](/gb10-measurements/2026-12-28/basalt-gpu-power.csv) · [results by case](/gb10-measurements/2026-12-28/power-by-case.csv) · [start and end of every run](/gb10-measurements/2026-12-28/bench-events.json) · [Basalt server log for the same period](/gb10-measurements/2026-12-28/basalt-server-log.txt)
- Cost: [break-even results](/gb10-measurements/2026-12-28/cost-model.csv) · [price sources and dates](/gb10-measurements/2026-12-28/price-sources.txt)
- Scripts: [power_run.sh](/gb10-measurements/2026-12-28/power_run.sh.txt) · [power_run.py](/gb10-measurements/2026-12-28/power_run.py.txt) · [analyze_power.py](/gb10-measurements/2026-12-28/analyze_power.py.txt) · [cost_model.py](/gb10-measurements/2026-12-28/cost_model.py.txt)

## Related reading

- [Ollama vs vLLM on DGX Spark (GB10)](/blog/dgx-spark-ollama-vs-vllm/): one small model on three engines, at 1, 4 and 8 users
- [Self-hosting AI models: the DGX Spark guide](/blog/self-hosting-llm-dgx-spark-complete-guide/): hardware choices and serving options
- [DGX Spark dual-model kit](/blog/dgx-spark-kit/): our paid kit for running two models on vLLM. It does not cover Basalt, and it does not change the numbers on this page.
