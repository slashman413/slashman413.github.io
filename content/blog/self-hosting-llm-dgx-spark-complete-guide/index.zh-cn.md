---
title: "DGX Spark（GB10）本地部署大模型指南：自托管 LLM 的评测与实测数据"
seo_title: "DGX Spark 本地部署大模型指南：GB10 自托管 LLM 实测"
description: "DGX Spark 值得买来本地部署大模型吗？用自家 GB10 的实测数据说明：128 GB 能跑哪些模型、Ollama 与 vLLM 怎么选、部署步骤，以及和云端 API 相比多久回本。"
date: 2026-08-03
lastmod: 2026-12-28
slug: self-hosting-llm-dgx-spark-complete-guide
tags: [ai, llm, self-hosting, dgx, vllm]
keywords: ["DGX Spark 本地部署大模型", "DGX Spark 评测", "本地 LLM 部署", "自托管 LLM", "GB10 vLLM"]
faq:
  - q: "NVIDIA DGX Spark 可以跑本地 LLM 吗？"
    a: "可以。我们在一台 GB10 上测试的七种配置全部成功加载，从 Qwen3-4B 到 gpt-oss-120b。gpt-oss-120b（MXFP4）的内存峰值为 61,177 MiB，Llama 3.3 70B（Q4_K_M）为 46,221 MiB。标称 128 GB 的内存，操作系统实际看到的是 121 GiB。"
  - q: "DGX Spark 适合跑哪个 LLM？"
    a: "重视速度就选混合专家（MoE）模型。在我们的 GB10 上，以 Basalt 运行 Qwen4-35B-A3B，单一请求生成英文文章的速度为 81.1 tok/s。稠密的 Llama 3.3 70B 也放得下，但生成速度只有 4.55 tok/s，用来聊天太慢。我们测的是速度与内存，没有测回答质量。"
  - q: "DGX Spark 上该选 Ollama 还是 vLLM？"
    a: "只有一个人使用时，Ollama 就够了：4-bit 的 Qwen3-4B 生成速度为 65.0 tok/s，vLLM 为 66.4。同时有 8 个请求时 vLLM 较快，总吞吐量为 386.5 对 321.6 tok/s。若要用 Ollama 服务多个用户，请设置 OLLAMA_NUM_PARALLEL；未设置时，总吞吐量停在 61.8 tok/s。"
  - q: "用 DGX Spark 自托管 LLM 会比云端 API 便宜吗？"
    a: "如果云端有同一个模型，就不会。我们在 2026-12-28 查价时，Qwen4-35B-A3B 在 Alibaba Cloud 和 DeepInfra 上每百万输出 tokens 为 0.36 美元，而主机价格以 6,950 美元计算。只有用它取代大量使用、且单价高出许多的模型时，才可能在几个月内回本。"
---

**先说结论：** 可以，一台 DGX Spark（GB10）就能全天候提供实用的本地 LLM 服务。建议从 4-bit 的混合专家（MoE）模型开始。只有自己用就选 Ollama；如果有多人或多个 Agent 同时调用，就选 vLLM。服务器交给 systemd 管理，并且只绑定 `127.0.0.1`。

我们在自家 GB10 上的实测结果：

- **放得下什么：** 我们加载的模型全部放得下，最大的是 gpt-oss-120b，内存峰值 61,177 MiB（[模型适配实测表，英文](/blog/dgx-spark-which-llms-fit-128gb/)）。
- **速度多快：** 以 Basalt 运行 Qwen4-35B-A3B，单一请求生成英文文章为 81.1 tok/s，五个请求同时进行时总吞吐量为 202.5 tok/s（[18 组实测](/zh-cn/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)）。
- **成本多少：** 如果云端有同一个模型，在我们计算的每种用量下都是云端更便宜（[成本对比](/zh-cn/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)）。

> **最后更新：2026-12-28。** 我们把本页的估计值换成自家 GB10 的实测结果，每一节都附上测试方法与原始记录的来源页。RTX 与 Mac 的速度、内存规划表、双模型 vLLM 命令，以及旧的回本说法都已移除，因为我们没有公开的实测数据可以佐证。11 月的一次速度测试也一并移除，因为当时没有公开原始记录。

## 128 GB 内存能跑哪些 LLM？

DGX Spark 标称 128 GB，但我们的操作系统看到的是 **121 GiB**，而且由 CPU 与 GPU 共享。模型、context、操作系统和其他程序，全都从这一个内存池分配。

<div style="overflow-x:auto"><div style="min-width:560px">

| 模型 | 格式 | 引擎 | 内存峰值（MiB） | 预填充 prefill（tok/s） | 生成（tok/s） |
|---|---|---|---:|---:|---:|
| Qwen3-4B | Q4_K_M | llama.cpp | 5,476 | 3,885 | 57.8 |
| Qwen3-8B | Q4_K_M | llama.cpp | 7,553 | 1,730 | 36.9 |
| gpt-oss-20b（MoE） | MXFP4 | llama.cpp | 12,050 | 3,499 | 71.4 |
| Qwen3.8-27B | NVFP4 | SGLang | 64,519 | 1,637 | 20.8 |
| Llama 3.3 70B | Q4_K_M | llama.cpp | 46,221 | 286.33 | **4.55** |
| gpt-oss-120b（MoE） | MXFP4 | llama.cpp | 61,177 | 591.34 | 29.15 ± 8.33 |

</div></div>

*2026-12-23 测量，context 很短或为空。来源：[DGX Spark 128 GB 模型适配实测（英文）](/blog/dgx-spark-which-llms-fit-128gb/)，内含长 context 结果与原始记录。70B 与 120B 两行是在停用生产环境模型后测量的。*

挑选模型时可以这样看：

- **优先选混合专家（MoE）模型。** 这类模型生成每个 token 时只读取部分权重。gpt-oss-120b 用的内存比稠密的 Llama 3.3 70B 多，生成却快得多。不过它每次测试的速度差异很大，29.15 只能当成粗略参考。
- **稠密的 70B 模型放得下，但很慢。** 4.55 tok/s 适合夜间批量工作，用来聊天会很痛苦。
- **内存峰值不等于实际需求。** 27B 那一行的 64,519 MiB，大部分是 SGLang 预先保留的 KV cache，权重只占 18.79 GB。
- **要给 context 预留空间。** Qwen3-8B 的 context 从 8,192 增加到 32,768 tokens，内存多用了 3,480 MiB。

表中没有的模型，可以用 [GB10 本地 LLM 服务器检查清单（英文）](/blog/gb10-local-llm-server-checklist/)的步骤估算内存。

## 该选 Ollama 还是 vLLM？

我们在同一台机器上，用三种引擎运行同一个小模型 Qwen3-4B：

<div style="overflow-x:auto"><div style="min-width:560px">

| 引擎 | 格式 | 1 人，生成速度（tok/s） | 4 个请求，总吞吐量（tok/s） | 8 个请求，总吞吐量（tok/s） |
|---|---|---:|---:|---:|
| vLLM | AWQ 4-bit | 66.4 | 232.2 | **386.5** |
| llama.cpp | Q4_K_M | 65.9 | 222.6 | 342.8 |
| Ollama，`OLLAMA_NUM_PARALLEL=8` | Q4_K_M | 65.0 | 216.1 | 321.6 |
| Ollama，未设置该变量 | Q4_K_M | 63.9 | 62.3 | **61.8** |
| vLLM | BF16 | 21.4 | 97.8 | 181.4 |
| Ollama，`OLLAMA_NUM_PARALLEL=8` | BF16 | 28.2 | 91.5 | 156.8 |

</div></div>

*2026-12-27 测量，五次运行的中位数，每个请求输入 512 tokens、输出 256 tokens。AWQ 与 Q4_K_M 是不同的 4-bit 格式。来源：[DGX Spark 上 Ollama 与 vLLM 实测对比（英文）](/blog/dgx-spark-ollama-vs-vllm/)。*

- **只有一个人使用：** 选 Ollama。4-bit 模型在三种引擎上的速度差距约在 2% 以内，而 Ollama 最省事。
- **多人或多个 Agent：** 选 vLLM，搭配 4-bit 模型。
- **用 Ollama 服务多个用户：** 一定要设置 `OLLAMA_NUM_PARALLEL`。未设置时请求会排队，总吞吐量不会增加。确切设置与内存代价请见 [Ollama 并行设置指南（英文）](/blog/ollama-gb10-num-parallel/)。

以上只测了一个 40 亿参数的模型，更大的模型排名可能不同。

## 单台机器的首选：Qwen4-35B-A3B

这是我们自己的 Spark 正在运行的模型，使用的引擎叫 Basalt。它有 350 亿个参数，但属于混合专家模型，所以速度仍然很快：

| 提示词 | 1 个请求，生成速度（tok/s） | 5 个请求，总吞吐量（tok/s） | GPU 平均功耗，1 个／5 个请求 |
|---|---:|---:|---:|
| 代码 | 167.8 | 305.8 | 30.5 W／35.6 W |
| 英文文章 | 81.1 | 202.5 | 31.7 W／33.6 W |
| 繁体中文 | 65.3 | 177.6 | 32.7 W／34.0 W |

*Basalt v0.11.0，关闭 thinking。速度于 2026-12-25 测量（[Qwen4-35B-A3B 实测摘要](/zh-cn/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)），功耗于 2026-12-28 另行测量（[成本对比](/zh-cn/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)）。这只是 GPU 功耗。我们没有功率计，整机耗电会更高。*

Basalt 与 SGLang 都设置为 262,144 tokens 的 context，最多同时处理五个请求。18 组测试的生成速度都是 Basalt 较快，但两者并非在相同负载下测试，引用倍数之前，请先看[测试限制（英文）](https://slashmantools.us/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/#caveats)。完整的 Basalt 安装步骤、配置文件与 systemd 服务，请看[英文完整指南](https://slashmantools.us/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)。

如果想用文档资源较多的引擎，请照下面的 vLLM 步骤进行。

## 在 DGX Spark 上部署 vLLM：分步教程

### 1. 检查机器

```bash
uname -m      # 应为 aarch64，需要 arm64 镜像
free -g       # 记下实际总量，我们的机器显示 121
docker run --rm --gpus all nvidia/cuda:13.0.0-base-ubuntu24.04 nvidia-smi
```

如果最后一条命令没有显示 GPU，请先修好 NVIDIA Container Toolkit 再继续。

### 2. 下载 4-bit 模型

```bash
hf download Qwen/Qwen3-4B-AWQ \
  --revision 74d4bd2bd4bff9cafc9345221320bffb08b406a3 \
  --local-dir ~/models/Qwen3-4B-AWQ
```

先从这个小模型开始。它就是我们测试用的版本，你可以先和上表对比速度，再换成更大的模型。

### 3. 启动服务器

```bash
docker run -d --name vllm --gpus all --shm-size=8g \
  -p 127.0.0.1:8010:8000 -v ~/models:/models \
  nvcr.io/nvidia/vllm:26.12-py3 \
  vllm serve /models/Qwen3-4B-AWQ --served-model-name local \
    --gpu-memory-utilization 0.25 --max-model-len 32768 \
    --host 0.0.0.0 --port 8000
```

容器与参数都和我们的测试相同，只把模型名称改得简单一点。

**不要直接照抄独立显卡教程里的 `--gpu-memory-utilization 0.9`。** 在 DGX Spark 上，这个比例是以整个共享内存池计算的。在我们的 [GB10 vLLM 测试（英文）](/blog/vllm-dgx-spark-gb10/)中，vLLM 看到 121.63 GiB，设为 0.25 就要求了 30.41 GiB。请先确认还剩多少内存，再为更大的模型调高比例。

### 4. 确认能正常响应

```bash
until curl -sf http://127.0.0.1:8010/health; do sleep 2; done

curl -s http://127.0.0.1:8010/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"local","messages":[{"role":"user","content":"Reply with the word ready."}],"max_tokens":32}'
```

第一次启动请耐心等候。以这个模型来说，从 `docker run` 到就绪，vLLM 花了 132 秒。

### 5. 用 systemd 保持运行

后台运行的容器适合测试。如果服务器必须在崩溃或重启后自动恢复，就交给 systemd 管理。先用 `docker rm -f vllm` 移除测试容器，把 `VLLM_API_KEY=<你的密钥>` 写入 `/etc/vllm/api-key.env`，再将以下内容保存为 `/etc/systemd/system/vllm.service`：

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

之后的请求都要加上 `Authorization: Bearer <你的密钥>` 请求头。我们测过的是容器，不是这个 systemd 服务，正式依赖它之前，请自行测试崩溃与重启的情况。两种做法的取舍请见 [GB10 上 Docker 与 systemd 的比较（英文）](/blog/docker-vs-systemd-gb10/)。

> **不想自己动手？** 我们的 [DGX Spark 部署套件（$79）](/zh-cn/blog/dgx-spark-kit/)提供 systemd 配置、内存规划表与故障排除手册，用来在一台 Spark 上运行两个 vLLM 模型。按本指南操作并不需要购买。

## 正式使用前的检查

1. **测试真正的回答，不要只测端口。** 引擎卡住时，服务器仍可能接受连接。请定时发送一个短提示词，没有收到文本就发出告警。
2. **每个客户端都要设置超时与备用方案**，重启时才不会卡住工作。
3. **不要对外公开。** 保持绑定 `127.0.0.1`，或在前面加上 VPN 或需要验证的代理服务器。
4. **固定镜像标签。** 测试过后，再主动换到新版本。

[GB10 服务器检查清单（英文）](/blog/gb10-local-llm-server-checklist/)涵盖以上各项，并附上健康检查定时器、客户端备用方案代码与基准测试脚本。上线后该记录哪些数据，请见[家用 DGX 服务器监控设计（英文）](/blog/watching-a-home-dgx-llm-server/)。

## 和云端 API 相比，成本如何？

我们以 6,950 美元的 DGX Spark，对照 2026 年 12 月的 API 价格。查价时 NVIDIA 的商品页信息互相矛盾，购买前请确认最新价格。下表为**重度使用**：每月 3 亿输入、1 亿输出 tokens。

| 取代对象 | 每月 API 费用 | 回本时间 |
|---|---:|---:|
| 云端的同一个 Qwen4-35B-A3B | $54 | 128.7 至 319.0 个月 |
| Claude Sonnet 5.6 或 GPT-6.2 Sol | $1,600 | 4.3 至 4.4 个月 |
| Claude Opus 5.6 | $3,200 | 2.2 个月 |

*较短的时间假设电费为零，较长的时间假设整机以 240 W 全天候运行。来源：[DGX Spark 与云端 API 成本对比摘要](/zh-cn/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)。价格来源、计算公式，以及轻度与中度使用的结果，请看[英文完整版](https://slashmantools.us/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)。*

**最后两行比较的模型质量并不相等。** 只有本地的 35B 模型足以胜任你的工作时，这个回本时间才成立，而这一点我们没有测试。建议先用云端版本试跑自己的工作，花费很低。

简单的判断方式：这台机器每月要取代约 **322 美元的 API 费用**，才能在 24 个月内回本。

## DGX Spark 评价：值得买来自托管 LLM 吗？

**适合：**

- 提示词与数据必须留在自己的硬件上
- 有多个 Agent 或多人共享一台服务器
- 想在一台小型主机上运行大型 MoE 模型，并使用 NVIDIA 自家的软件生态

**不适合：**

- 只想省钱，而且能在云端使用同一个开源模型
- 需要用稠密的 70B 模型快速聊天
- 需要顶级云端模型的回答质量（我们没有做过这项比较）

**我们没有公开实测数据的项目：** 回答质量、vLLM 上的 FP8 或 NVFP4 模型、两个 vLLM 模型并行，以及插座端的整机功耗。

## 下一步

- [DGX Spark 128 GB 能跑哪些 LLM？（英文）](/blog/dgx-spark-which-llms-fit-128gb/)：按内存与速度挑选模型
- [Ollama 与 vLLM 实测对比（英文）](/blog/dgx-spark-ollama-vs-vllm/)：挑选引擎
- [在 DGX Spark 部署 Qwen4-35B-A3B](/zh-cn/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)：我们自己使用的配置
- [GB10 本地 LLM 服务器检查清单（英文）](/blog/gb10-local-llm-server-checklist/)：让服务更可靠
- [DGX Spark 与云端 API 成本对比](/zh-cn/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)：先算清楚成本
- [DGX Spark 部署套件](/zh-cn/blog/dgx-spark-kit/)：运行两个 vLLM 模型的付费配置文件
