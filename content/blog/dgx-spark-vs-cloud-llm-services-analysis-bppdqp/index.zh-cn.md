---
title: "DGX Spark 与云端 API 成本对比：实测摘要"
seo_title: "DGX Spark vs 云端 API 成本：实测回本时间"
description: "用一台 GB10 实测的速度和 GPU 功耗，对比 DGX Spark 与云端 API 的成本和回本时间。本页为摘要，完整内容见英文版。"
date: "2026-08-06T08:00:00+08:00"
lastmod: "2026-12-28T13:19:15+08:00"
draft: false
hide_dgx_offer: true
slug: "dgx-spark-vs-cloud-llm-services-analysis-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "cloud-api", "cost", "qwen", "basalt", "benchmark"]
---

本页是摘要。价格来源、计算公式和全部 18 组数据，请看[英文完整版](https://slashmantools.us/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)。

**结论：** 如果云端有同一个模型可用，在我们计算的每种用量下都是云端更便宜。DGX Spark 的标价是 6,950 美元。Qwen4-35B-A3B 在 Alibaba Cloud 和 DeepInfra 上每百万输出 tokens 只要 0.36 美元。所有价格均于 2026-12-28 查阅。

下表按每月 3 亿输入、1 亿输出 tokens 计算。较短的时间假设电费为零，较长的时间假设整机以 240 W 全天运行：

| 对比对象 | 每月 API 费用 | 回本时间 |
|---|---:|---:|
| 云端 Qwen4-35B-A3B | $54 | 128.7 至 319.0 个月 |
| Claude Sonnet 5.6 或 GPT-6.2 Sol | $1,600 | 4.3 至 4.4 个月 |
| Claude Opus 5.6 | $3,200 | 2.2 个月 |

- 后两行对比的模型质量并不相等。只有当本地的 35B 模型足以胜任你的工作时，这个回本时间才有意义。
- 生成时 GPU 平均功耗为 33.6 W。这只是 GPU 功耗，不是插座端的整机功耗。
- 用量较小时，云端几乎总是更便宜。

引用这些数字之前，请先看英文版中的[未计入项目](https://slashmantools.us/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/#caveats)。
