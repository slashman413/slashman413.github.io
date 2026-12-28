---
title: "DGX Spark 與雲端 API 成本比較：實測速度、功耗與回本時間"
seo_title: "DGX Spark vs 雲端 API 成本：實測回本時間"
description: "以一台 GB10 實測的生成速度與 GPU 功耗，比較 DGX Spark 與雲端 API 的成本，並依 2026 年 12 月價格計算輕度、中度與重度使用的回本月數。"
date: "2026-08-06T08:00:00+08:00"
lastmod: "2026-12-28T13:19:15+08:00"
draft: false
hide_dgx_offer: true
slug: "dgx-spark-vs-cloud-llm-services-analysis-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "cloud-api", "cost", "qwen", "basalt", "benchmark"]
keywords: ["DGX Spark 雲端 API 成本", "DGX Spark 回本", "DGX Spark 功耗", "本地 LLM 成本", "DGX Spark 值得買嗎"]
faq:
  - q: "DGX Spark 比雲端 API 便宜嗎？"
    a: "如果雲端有同一個模型可用，就不會比較便宜。Qwen4-35B-A3B 在 Alibaba Cloud 與 DeepInfra 的價格都是每百萬輸入 tokens 0.06 美元、每百萬輸出 tokens 0.36 美元（2026-12-28 查閱）。每月 3 億輸入加 1 億輸出 tokens 只要 54 美元，6,950 美元的 DGX Spark 就算電費全免，也要十年以上才能回本。只有在它取代大量的高價模型用量，而且本地模型足以勝任時，才可能在幾個月內回本。"
  - q: "DGX Spark 生成文字時耗電多少？"
    a: "在我們的 GB10 上，Basalt 以 Qwen4-35B-A3B 生成文字時，nvidia-smi 回報的 GPU 平均功耗為 33.6 W，最高取樣值為 40.1 W，測試前閒置時為 9.5 W。這只是 GPU 功耗，不是插座端的整機功耗，我們沒有電表可量測。原廠電源供應器的額定功率為 240 W。"
  - q: "API 帳單要多高，買 DGX Spark 才划算？"
    a: "以硬體價格 6,950 美元計算，並假設整個月都以 240 W 滿載、電價每度 0.1864 美元，每月要省下約 322 美元的 API 費用才能在 24 個月回本；若以 36 個月計算，則約為 225 美元。"
---

**重點：** 如果雲端有同一個模型可用，**在我們計算的每一種用量下，都是雲端比較便宜**。Qwen4-35B-A3B 在 Alibaba Cloud 與 DeepInfra 的價格是每百萬輸出 tokens 0.36 美元，而 DGX Spark 還沒開始生成就要先付 6,950 美元。每月 1 億輸出 tokens 的雲端帳單是 54 美元，硬體要十年以上才能回本。

只有在它取代大量的高價模型用量時，例如 Claude Opus 5.6 或 GPT-6.2 Sol，才可能在幾個月內回本。**但這些模型與我們在本地執行的 35B 模型，品質並不相等**，所以這種比較只適用於小模型也能做好的工作。

以下的速度與 GPU 功耗，都是在我們自己的 DGX Spark（GB10）上實測。所有價格都在 2026-12-28 查閱，並以美元計價。

## 使用的價格

| 項目 | 價格 | 來源 |
|---|---:|---|
| NVIDIA DGX Spark，128 GB / 4 TB | $6,950 | [NVIDIA Marketplace](https://marketplace.nvidia.com/en-us/enterprise/personal-ai-supercomputers/dgx-spark/)（見下方說明） |
| Qwen4-35B-A3B，Alibaba Cloud（國際區） | 輸入 $0.06 / 輸出 $0.36 | [Alibaba Cloud Model Studio](https://www.alibabacloud.com/help/en/model-studio/model-pricing) |
| Qwen4-35B-A3B，DeepInfra | 輸入 $0.06 / 輸出 $0.36 | [DeepInfra](https://deepinfra.com/Qwen/Qwen4-35B-A3B) |
| Claude Haiku 5.5，提示詞 100,000 tokens 以內 | 輸入 $0.10 / 輸出 $0.50 | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| Claude Sonnet 5.6 | 輸入 $2 / 輸出 $10 | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| Claude Opus 5.6 | 輸入 $4 / 輸出 $20 | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| GPT-6 Luna，提示詞 272,000 tokens 以內 | 輸入 $0.10 / 輸出 $0.50 | [OpenAI](https://developers.openai.com/api/docs/pricing) |
| GPT-6.2 Sol，提示詞 272,000 tokens 以內 | 輸入 $2 / 輸出 $10 | [OpenAI](https://developers.openai.com/api/docs/pricing) |
| 電價，美國住宅平均，2026 年 10 月 | 每度 $0.1864 | [美國 EIA，表 5.6.A](https://www.eia.gov/electricity/monthly/epm_table_grapher.php?t=epmt_5_6_a) |

API 價格以每百萬 tokens 計，採標準費率，不含批次或提示詞快取折扣，也未計入稅金與運費。

**關於硬體價格：** NVIDIA 的商店會阻擋自動讀取，因此 $6,950 這個價格來自搜尋工具對商品頁的摘要，不是直接從頁面讀取。摘要顯示這是單台價格，並標示為缺貨。[The Register](https://www.theregister.com/a/5300622) 在 10 月報導的價格同樣是 $6,950。同一份摘要也指出，[NVIDIA 商店分類頁](https://marketplace.nvidia.com/en-us/enterprise/personal-ai-supercomputers/)列出單台 $6,499.99、兩台組合 $6,950。我們無法確認哪個才正確。請先查詢即時價格，再代入下方公式。

## 實測結果：速度與 GPU 功耗

表中的兩欄速度，來自我們在 2026-12-25 完成的 [Qwen4-35B-A3B 18 組測試](https://github.com/slashman413/dgx-spark-field-notes/tree/777cc474d9b014c3b9384743a46ac28f34324392/qwen4-35b-a3b)中的 Basalt 數據。我們在 2026-12-28 重跑相同的 18 組測試，並以 `nvidia-smi` 每秒記錄兩次 GPU 功耗。

<div style="overflow-x:auto"><div style="min-width:860px">

| # | 提示詞 | Thinking | 並行數 | Basalt 單請求 (tok/s) | Basalt 總吞吐 (tok/s) | GPU W | 每 token 焦耳 | 每百萬輸出電費（僅 GPU） | 標記 |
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

- **單請求**是每個請求的生成速度。**總吞吐**是所有並行請求的輸出 tokens 除以總時間。提示詞 **zh** 是一篇繁體中文文章。
- **GPU W** 是該組測試期間的平均 GPU 功耗。**每 token 焦耳**是每個輸出 token 消耗的 GPU 能量，以功耗測試當天的速度計算。
- **電費**是把這些 GPU 能量換算成每百萬輸出 tokens 的美元金額。

**標記說明**

- **a（第 1–7 列）：** 原始測試中，SGLang 在這幾列同時處理無關的流量。這裡列出的 Basalt 速度不受影響，但部署紀錄中 Basalt 對 SGLang 的倍數在這幾列並不乾淨。
- **b（第 16–18 列）：** 原始測試中，Basalt 把 thinking 限制在 240 tokens，因此可能無法代表更長的推理。
- **所有列：** 原始測試時，機器上另有 39 GiB 的模擬記憶體負載。功耗測試時沒有，總吞吐量因此高出 3% 至 27%。回本時間與生成時間凡是用到速度的地方，都採用 12 月 25 日較慢的速度；每 token 焦耳與每百萬輸出電費，則採用 12 月 28 日功耗測試的數據。

### GPU 功耗不等於插座端功耗

生成期間，GPU 平均功耗為 **33.6 W**，最高取樣值為 40.1 W。測試前閒置時為 9.5 W，測試後為 10.8 W。

**這只是 GPU 的功耗。** GB10 沒有提供整機功耗讀數，我們也沒有電表。CPU、記憶體、SSD、網路、風扇與電源轉換損耗都不包含在內，所以插座端的實際數字會更高。

為了不用猜測，回本表採用兩個極限值：

- **最低成本：** 電費為零。
- **最高成本：** 以 [NVIDIA 電源供應器的 240 W 額定功率](https://docs.nvidia.com/dgx/dgx-spark/hardware.html)全天候運轉。30 天共 172.8 度，電費為 $32.21。

實際結果會落在兩者之間。

## 回本公式

```text
每月 API 費用 =（輸入 tokens × 輸入單價 + 輸出 tokens × 輸出單價）÷ 1,000,000
每月電費     = 平均瓦數 ÷ 1000 × 720 小時 × 每度電價
回本月數     = 硬體價格 ÷（每月 API 費用 − 每月電費）
```

如果 API 費用比電費還低，這台機器就永遠無法回本。

## 輕度、中度與重度使用的結果

我們假設每 1 個輸出 token 對應 3 個輸入 tokens。這個比例是假設，不是實測。

| 用量 | 每月輸入 | 每月輸出 | Spark 的生成時間 |
|---|---:|---:|---:|
| 輕度 | 300 萬 | 100 萬 | 1.4 小時 |
| 中度 | 3,000 萬 | 1,000 萬 | 13.7 小時 |
| 重度 | 3 億 | 1 億 | 137.2 小時 |

生成時間以 202.5 tok/s 計算，也就是五個英文散文請求並行時的總吞吐量（第 10 列）。讀取輸入還需要額外時間，我們沒有測量。

<div style="overflow-x:auto"><div style="min-width:600px">

| 比較對象 | 用量 | 每月 API 費用 | 回本時間（電費為零） | 回本時間（240 W 全天候） |
|---|---|---:|---:|---:|
| Qwen4-35B-A3B（Alibaba 或 DeepInfra） | 輕度 | $0.54 | 100 年以上 | 無法回本 |
| Qwen4-35B-A3B（Alibaba 或 DeepInfra） | 中度 | $5.40 | 100 年以上 | 無法回本 |
| Qwen4-35B-A3B（Alibaba 或 DeepInfra） | 重度 | $54.00 | 128.7 個月 | 319.0 個月 |
| Claude Haiku 5.5 或 GPT-6 Luna | 輕度 | $0.80 | 100 年以上 | 無法回本 |
| Claude Haiku 5.5 或 GPT-6 Luna | 中度 | $8.00 | 868.8 個月 | 無法回本 |
| Claude Haiku 5.5 或 GPT-6 Luna | 重度 | $80.00 | 86.9 個月 | 145.4 個月 |
| Claude Sonnet 5.6 或 GPT-6.2 Sol | 輕度 | $16.00 | 434.4 個月 | 無法回本 |
| Claude Sonnet 5.6 或 GPT-6.2 Sol | 中度 | $160.00 | 43.4 個月 | 54.4 個月 |
| Claude Sonnet 5.6 或 GPT-6.2 Sol | 重度 | $1,600.00 | 4.3 個月 | 4.4 個月 |
| Claude Opus 5.6 | 輕度 | $32.00 | 217.2 個月 | 無法回本 |
| Claude Opus 5.6 | 中度 | $320.00 | 21.7 個月 | 24.1 個月 |
| Claude Opus 5.6 | 重度 | $3,200.00 | 2.2 個月 | 2.2 個月 |

</div></div>

「無法回本」表示每月 API 費用低於 240 W 全天候運轉的電費。

**簡單的判斷方式：** 電費以 240 W 上限計算時，每月要省下約 **322 美元的 API 費用**才能在 24 個月回本；以 36 個月計算則約為 **225 美元**。

## 雲端比較便宜的情況

- **使用同一個模型，不論上述哪種用量。** 即使是重度使用，雲端每月也只要 $54。
- **使用同一個模型，而且 Spark 全天候滿載。** 以 202.5 tok/s 日夜運轉，一個月約可產生 5.25 億輸出 tokens，以每百萬 $0.36 計算價值 $188.96。只計輸出 tokens 的話，回本需要 36.8 至 44.3 個月。
- **低價的小型模型。** 與 Claude Haiku 5.5 或 GPT-6 Luna 相比，重度使用也要七年以上才能回本。
- **任何模型的輕度使用。** 就算是 Claude Opus 5.6，輕度使用每月也只要 $32。

讓 Spark 變貴的不是電費。以 240 W 上限與 202.5 tok/s 計算，電費大約是每百萬輸出 tokens $0.06。真正的成本是硬體：就算連續 36 個月不停生成，硬體攤提也約為每百萬輸出 tokens $0.37，光這一項就和雲端價格差不多。

## DGX Spark 可能比較便宜的情況

- **把高價模型的重度用量移到本地。** 重度使用時，與 Claude Sonnet 5.6 或 GPT-6.2 Sol 相比，4.3 至 4.4 個月回本；與 Claude Opus 5.6 相比，2.2 個月回本。
- **最高價模型的中度使用。** 與 Claude Opus 5.6 相比，21.7 至 24.1 個月回本。

**這幾列比較的不是品質相等的模型。** Qwen4-35B-A3B 是 350 億參數的開放模型，我們執行的是 4-bit 版本，也沒有測試它的回答品質與 Claude 或 GPT 模型的差距。建議先用雲端版的 Qwen4-35B-A3B 測試自己的工作，只要幾美分，就能知道本地模型能不能取代你現在付費使用的模型。

有些購買理由不在本頁的計算範圍內，例如資料留在自己的機器上、離線使用、微調模型，或執行文字生成以外的工作。

## 這份比較沒有計入的項目 {#caveats}

- **提示詞快取。** 多數 API 對快取的輸入收費低很多，而程式開發 Agent 會重複送出大量輸入。這會降低雲端帳單，讓回本更慢。
- **提示詞處理時間。** 測試使用的是短提示詞，因此我們不知道 Spark 處理 3 億輸入 tokens 要多久。
- **你的時間、維修與轉售價值。** 安裝與維護會增加成本，日後轉售則會降低成本。
- **價格變動。** 這裡的價格都可能改變，但公式仍然適用。
- **其他供應商。** [OpenRouter](https://openrouter.ai/qwen/qwen4-35b-a3b) 上同一個模型最低為輸入 $0.02 / 輸出 $0.15，雲端會更便宜。
- **只有一台機器、一個模型、一個引擎。** 我們測的是 Basalt v0.11.0 上的 Qwen4-35B-A3B，最多同時五個請求。

## 如果還是想在本地執行

[在 DGX Spark 部署 Qwen4-35B-A3B](/zh-tw/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/) 一文有 Basalt 安裝步驟、設定檔、systemd 服務，以及與 SGLang 的完整比較。如果想跑別的模型，購買前請先看[哪些 LLM 裝得進 DGX Spark 的 128 GB（英文）](/blog/dgx-spark-which-llms-fit-128gb/)。模型越大，速度越慢，回本時間也越長。

## 原始資料

- 功耗：[nvidia-smi 紀錄](/gb10-measurements/2026-12-28/basalt-gpu-power.csv) · [各組結果](/gb10-measurements/2026-12-28/power-by-case.csv) · [每次測試的起訖時間](/gb10-measurements/2026-12-28/bench-events.json) · [同時段的 Basalt 伺服器紀錄](/gb10-measurements/2026-12-28/basalt-server-log.txt)
- 成本：[回本計算結果](/gb10-measurements/2026-12-28/cost-model.csv) · [價格來源與日期](/gb10-measurements/2026-12-28/price-sources.txt)
- 腳本：[power_run.sh](/gb10-measurements/2026-12-28/power_run.sh.txt) · [power_run.py](/gb10-measurements/2026-12-28/power_run.py.txt) · [analyze_power.py](/gb10-measurements/2026-12-28/analyze_power.py.txt) · [cost_model.py](/gb10-measurements/2026-12-28/cost_model.py.txt)

## 延伸閱讀

- [DGX Spark 上的 Ollama 與 vLLM 比較（英文）](/blog/dgx-spark-ollama-vs-vllm/)：同一個小型模型在三個引擎上的 1、4、8 人並行實測
- [自架 AI 與本地 LLM 部署完整指南](/zh-tw/blog/self-hosting-llm-dgx-spark-complete-guide/)：硬體選擇與執行環境比較
- [DGX Spark 雙模型部署套件](/zh-tw/blog/dgx-spark-kit/)：以 vLLM 同時執行兩個模型的付費套件。內容不包含 Basalt，也不會改變本頁的數字。
