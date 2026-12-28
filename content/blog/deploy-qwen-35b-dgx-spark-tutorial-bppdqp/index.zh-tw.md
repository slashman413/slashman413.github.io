---
title: "在 DGX Spark（GB10）部署 Qwen4-35B-A3B：SGLang 與 Basalt 實測比較"
seo_title: "DGX Spark 部署 Qwen4-35B-A3B：SGLang vs Basalt 實測"
description: "在一台 DGX Spark（GB10）上執行 Qwen4-35B-A3B：Basalt 安裝步驟、設定檔、systemd 服務，以及 SGLang 與 Basalt 共 18 組實測的生成速度與首字延遲。"
date: "2026-08-05T08:00:00+08:00"
lastmod: "2026-12-28T13:18:18+08:00"
draft: false
slug: "deploy-qwen-35b-dgx-spark-tutorial-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "qwen", "basalt", "sglang", "systemd", "benchmark"]
keywords: ["DGX Spark Qwen4-35B-A3B", "DGX Spark Qwen 35B", "Basalt DGX Spark", "SGLang Basalt 比較", "GB10 本地 LLM"]
faq:
  - q: "Qwen4-35B-A3B 在一台 DGX Spark 上有多快？"
    a: "使用 Basalt v0.11.0 並關閉 thinking 時，單一請求的生成速度為：程式碼 167.8 tok/s、英文散文 81.1 tok/s、繁體中文 65.3 tok/s。五個並行請求的總吞吐量依序為 305.8、202.5 與 177.6 tok/s。以上皆為 2026-12-25 在一台 GB10 上重複 3 次的中位數。"
  - q: "在 DGX Spark 上，Basalt 比 SGLang 快嗎？"
    a: "以生成速度來說，我們的 18 組測試都是 Basalt 較快。在 SGLang 沒有其他流量干擾、且關閉 thinking 的 8 組中，Basalt 的單請求速度是 SGLang 的 1.79 至 2.06 倍。首字延遲則是 SGLang 在 18 組中的 14 組較低。兩個引擎測試時的負載並不相同，模型檔與 KV cache 格式也不同。"
  - q: "Qwen4-35B-A3B 在 DGX Spark 上可以用多長的 context？"
    a: "兩個引擎都設定為 262,144 tokens 的 context，最多同時處理 5 個請求。兩者也都能從 209,052 tokens 的提示詞中找回預先埋入的字串。"
---

**重點：** 一台 DGX Spark（GB10，128 GB 統一記憶體）就能執行 Qwen4-35B-A3B，context 可達 262,144 tokens，最多同時處理 5 個請求。我們在兩個推論引擎上跑了相同的 18 組測試，**生成速度全部由 Basalt 領先**。其中第 8–15 列關閉 thinking，且 SGLang 沒有其他 LLM 流量干擾，Basalt 的單請求速度是 SGLang 的 **1.79 至 2.06 倍**。首字延遲則是 SGLang 在 18 組中的 14 組較低。

兩個引擎**並不是在相同負載下測試**，引用倍數之前請先看[測試限制](#caveats)。

以下是 Basalt 的安裝步驟、我們實際使用的設定檔與 systemd 服務，以及完整的數據表。內容都來自我們在 [GitHub 上的 Qwen4-35B-A3B 部署紀錄（固定在 commit 777cc47）](https://github.com/slashman413/dgx-spark-field-notes/tree/777cc474d9b014c3b9384743a46ac28f34324392/qwen4-35b-a3b)，裡面也有測試腳本與兩個引擎的原始 JSON。

## 測試環境

| 項目 | 內容 |
|---|---|
| 硬體 | 一台 NVIDIA DGX Spark（GB10，aarch64），128 GB 統一記憶體，作業系統可用約 121 GiB |
| 驅動程式 / CUDA | NVIDIA driver 580.173.02、CUDA 13.0、cuBLAS 13.1.1 |
| Basalt | v0.11.0，原生 `linux-arm64` 版本，`int8` KV cache |
| Basalt 模型檔 | [`jesdga/Qwen4-35B-A3B-Basalt`](https://huggingface.co/jesdga/Qwen4-35B-A3B-Basalt) 的 `Qwen4-35B-A3B-NVFP4.basalt` |
| SGLang | `0.5.24.dev1+gcd1dc28` 容器，`BF16` KV cache |
| SGLang 模型檔 | `RadixArk/Qwen4-35B-A3B-NVFP4`，搭配草稿模型 `RadixArk/Qwen4-35B-A3B-Dflash2` |
| 測試日期 | 兩個引擎皆為 2026-12-25 |

## 步驟 1：安裝 Basalt v0.11.0

機器上需要先有 `uv` 與 CUDA 13 函式庫。下載 Arm64 版本，用部署紀錄中的 SHA256 核對，再由 `uv` 建立已鎖定版本的 Python 環境：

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

`basalt doctor` 會檢查驅動程式、GPU、cuBLAS 與 Python 套件。請先排除它回報的問題，再下載模型。

版本、檢查碼與路徑以部署紀錄為準，步驟 1 與步驟 2 的指令則依照該版本隨附的安裝說明。我們在 2026-12-28 於同一台 GB10 的空目錄重跑過這個步驟，`doctor` 沒有回報任何問題。

## 步驟 2：下載並核對模型

模型是單一檔案，大小為 34,384,266,513 bytes。請在同一個 `current` 目錄執行：

```bash
uv tool run --from huggingface-hub hf download jesdga/Qwen4-35B-A3B-Basalt \
  Qwen4-35B-A3B-NVFP4.basalt --local-dir models
echo "09bc931b1a7b8e2544fcc2b9d8c567f72e778fd4b4cbad0d7c21f7a74e3d07c0  models/Qwen4-35B-A3B-NVFP4.basalt" | sha256sum -c -
```

## 步驟 3：建立 `basalt_config.json`

將以下內容存到 `current` 目錄，並把 `<CACHE_DIR>` 換成 NVMe 硬碟上的目錄。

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

在 GB10 上最重要的幾個設定：

- **`"max-context": 262144` 與 `"max-running": 5`**：context 長度與同時處理的請求數。測試時就是用這組上限。
- **`"kv": "int8"`**：以 8 位元儲存 KV cache，長 context 佔用的統一記憶體較少。
- **`"ple-io": "direct"`**：直接從 NVMe 讀取模型的 n-gram 表，不常駐在記憶體。
- **`"resident-budget-gib": 0.5`**：限制固定在記憶體中的快取大小。GB10 的 CPU 與 GPU 共用同一塊記憶體，在 RAM 裡多放一份 expert 只是浪費。
- **`"host": "127.0.0.1"`**：只接受本機連線。除非你能控管誰連得到這個連接埠，否則不要更改。

## 步驟 4：設定成 systemd 使用者服務

把 API 金鑰寫在檔案的第一行，並將檔案權限設為只有自己能讀，再用該檔案的路徑取代 `<PATH_TO_API_KEY_FILE>`。將服務檔存為 `~/.config/systemd/user/basalt-qwen4.service`：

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

啟動服務，並讓它在沒有登入時也能繼續執行：

```bash
systemctl --user daemon-reload
systemctl --user enable --now basalt-qwen4.service
loginctl enable-linger "$USER"
journalctl --user -u basalt-qwen4 -f
```

## 步驟 5：確認服務正常回應

```bash
curl -s http://127.0.0.1:8001/health

curl -sS http://127.0.0.1:8001/v1/chat/completions \
  -H "Authorization: Bearer $(head -n1 <PATH_TO_API_KEY_FILE>)" \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen4-35b-a3b","messages":[{"role":"user","content":"Reply with the word ready."}],"max_tokens":32,"reasoning_effort":"none"}'
```

等到 `/health` 顯示 `"loaded": true` 就可以使用。任何相容 OpenAI API 的用戶端都能連到 `http://127.0.0.1:8001/v1`，模型名稱填 `qwen4-35b-a3b`。

## SGLang 與 Basalt：18 組完整數據

下表的數字與部署紀錄完全相同，由腳本從原始 JSON 產生，這裡只翻譯了欄位名稱。螢幕較窄時，請左右捲動查看全部 12 欄。

<div style="overflow-x:auto"><div style="min-width:1000px">

| # | 提示詞 | Thinking | 並行數 | SGLang 單請求 (tok/s) | Basalt 單請求 (tok/s) | 單請求倍數 | SGLang 總吞吐 (tok/s) | Basalt 總吞吐 (tok/s) | SGLang 首字延遲 (s) | Basalt 首字延遲 (s) | 重複次數 / 結果 |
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

**欄位說明**

- **單請求**：每個請求實際得到的生成速度，取所有並行請求的平均。
- **總吞吐**：所有並行請求的輸出 tokens 總數除以實際經過時間。
- **首字延遲**：在這些短提示詞下，收到第一個 token 所需的時間。
- **提示詞**：code 是寫程式，prose 是英文散文，zh 是繁體中文文章。
- 每個數值都是暖機一次後重複 3 次的中位數，每個請求輸出 512 tokens。

**數據重點**

- **單一請求：** 關閉 thinking 時，Basalt 寫程式碼為 167.8 tok/s，SGLang 為 63.0；繁體中文為 65.3 對 32.5。這兩組中，只有繁體中文（第 11 列）沒有受到其他流量干擾。
- **五個並行請求：** 英文散文的總吞吐量為 202.5 對 117.1 tok/s（第 10 列），繁體中文為 177.6 對 100.6 tok/s（第 15 列），都是 Basalt 較高。
- **首字延遲：** 多數情況是 SGLang 較快。四個並行的英文散文請求，SGLang 為 0.21 秒，Basalt 為 0.55 秒（第 9 列）。

## 測試限制 {#caveats}

**兩邊的負載並不相同。** 部署紀錄發布後，我們重新檢查了兩個服務的紀錄檔：

- **第 1–7 列：** SGLang 當時還在處理另一個提示詞很長的 Agent 工作，速度可能因此變慢。第 1 列的 2.66× 與第 6 列的 2.83× 不能當成乾淨的結果。第 5 列的 2.13 秒首字延遲，也包含一個測試請求的排隊時間，因為該 Agent 工作佔用了五個處理名額之一。
- **第 8–18 列：** SGLang 的紀錄中只有測試請求。Basalt 則是 18 列全部只有測試請求。
- **第 16–18 列：** Basalt 在這幾組把 thinking 限制在 240 tokens，SGLang 的紀錄中沒有這個限制。我們不清楚這對速度的影響有多大。
- **記憶體：** Basalt 測試時，機器上另有 39 GiB 的模擬記憶體負載，SGLang 測試時沒有。

**兩邊的設定也不同。** SGLang 使用 `BF16` KV cache 與獨立的草稿模型，Basalt 使用 `int8` KV cache 與自己的單一模型檔。這裡比較的是兩套可用的部署方式，不是兩個引擎執行完全相同的運算。

**沒有測試的項目：** 輸出品質與準確度、超過五個並行請求、thinking 模式下的並行請求，以及不同提示詞長度的處理速度。

固定版本的部署紀錄在解釋 SGLang 為何較慢時，說得比紀錄檔能證明的更肯定。[最新版部署紀錄](https://github.com/slashman413/dgx-spark-field-notes/tree/main/qwen4-35b-a3b)已更正這一段，兩個版本的數據表相同。

## 該選哪一個

- **選 Basalt：** 最在意生成速度，使用者只有自己或少數幾個 Agent。它在每一列都領先，包括沒有流量干擾的那幾列。
- **選 SGLang：** 需要 `RadixArk` 的模型檔搭配 `BF16` KV cache、需要容器，或需要 SGLang 獨有的功能。請先用自己的提示詞實測。

雲端版的 Qwen4-35B-A3B 很便宜，自己架設不一定省錢。回本時間請見 [DGX Spark 與雲端 API 成本比較](/zh-tw/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)。

## 延伸閱讀

- [自架 AI 與本地 LLM 部署完整指南](/zh-tw/blog/self-hosting-llm-dgx-spark-complete-guide/)：硬體選擇、執行環境比較與 DGX Spark 實測
- [哪些 LLM 裝得進 128 GB 的 DGX Spark？（英文）](/blog/dgx-spark-which-llms-fit-128gb/)：同一台機器上另外七種模型設定的實測，從 4B 到 120B
- [DGX Spark 上的 Ollama 與 vLLM 比較（英文）](/blog/dgx-spark-ollama-vs-vllm/)：同一個小型模型在三個引擎上的 1、4、8 人並行實測
- [DGX Spark 雙模型部署套件](/zh-tw/blog/dgx-spark-kit/)：以 vLLM 同時執行兩個模型的付費套件。內容不包含 Basalt，照本文操作也不需要購買。
