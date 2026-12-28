---
title: "在 DGX Spark（GB10）上部署 Qwen4-35B-A3B：SGLang 与 Basalt 实测摘要"
seo_title: "DGX Spark 部署 Qwen4-35B-A3B：SGLang vs Basalt 实测"
description: "在一台 DGX Spark（GB10）上运行 Qwen4-35B-A3B 的实测摘要：SGLang 与 Basalt 的生成速度和首字延迟对比，完整安装步骤见英文版。"
date: "2026-08-05T08:00:00+08:00"
lastmod: "2026-12-28T12:49:00+08:00"
draft: false
slug: "deploy-qwen-35b-dgx-spark-tutorial-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "qwen", "basalt", "sglang", "benchmark"]
---

本页是摘要。安装步骤、配置文件、systemd 服务和全部 18 组数据，请看[英文完整指南](https://slashmantools.us/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)。

我们于 2026-12-25 在一台 DGX Spark（GB10，128 GB 统一内存）上，用同一个测试脚本测量了 Qwen4-35B-A3B 在 SGLang 和 Basalt 上的表现。两个引擎的上下文都设为 262,144 tokens，最多同时处理 5 个请求。

下面是关闭 thinking、且 SGLang 没有其他流量干扰的部分结果（3 次重复的中位数）：

| 测试 | SGLang | Basalt |
|---|---:|---:|
| 繁体中文，1 个请求，单请求速度（tok/s） | 32.5 | 65.3 |
| 繁体中文，5 个并发，总吞吐量（tok/s） | 100.6 | 177.6 |
| 英文散文，5 个并发，总吞吐量（tok/s） | 117.1 | 202.5 |
| 英文散文，4 个并发，首字延迟（秒） | 0.21 | 0.55 |

- 18 组测试的生成速度都是 Basalt 更快，但首字延迟有 14 组是 SGLang 更低。
- 两个引擎并不是在相同负载下测试的，模型文件和 KV cache 格式也不同。引用倍数之前，请先看英文指南中的[测试限制](https://slashmantools.us/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/#caveats)。

原始数据和测试脚本在 [GitHub 上的部署记录（commit 777cc47）](https://github.com/slashman413/dgx-spark-field-notes/tree/777cc474d9b014c3b9384743a46ac28f34324392/qwen4-35b-a3b)。
