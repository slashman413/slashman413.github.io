---
title: "DGX Spark（GB10）本地 LLM 部署指南：自架 AI 的評價與實測數據"
seo_title: "DGX Spark 評價與本地 LLM 部署指南：GB10 自架 AI 實測"
description: "DGX Spark 值得買來自架 AI 嗎？用自家 GB10 的實測數據說明：128 GB 跑得動哪些模型、Ollama 與 vLLM 怎麼選、部署步驟，以及和雲端 API 相比多久回本。"
date: 2026-08-03
lastmod: 2026-12-28
slug: self-hosting-llm-dgx-spark-complete-guide
tags: [ai, llm, self-hosting, dgx, vllm, 自架ai, 本地llm部署]
keywords: ["DGX Spark 評價", "本地 LLM 部署", "自架 AI", "DGX Spark 本地 LLM", "GB10 vLLM"]
faq:
  - q: "NVIDIA DGX Spark 可以跑本地 LLM 嗎？"
    a: "可以。我們在一台 GB10 上測試的七種配置全部成功載入，從 Qwen3-4B 到 gpt-oss-120b。gpt-oss-120b（MXFP4）的記憶體峰值為 61,177 MiB，Llama 3.3 70B（Q4_K_M）為 46,221 MiB。標示 128 GB 的記憶體，作業系統實際看到的是 121 GiB。"
  - q: "DGX Spark 適合跑哪個 LLM？"
    a: "重視速度就選混合專家（MoE）模型。在我們的 GB10 上，以 Basalt 執行 Qwen4-35B-A3B，單一請求生成英文文章的速度為 81.1 tok/s。稠密的 Llama 3.3 70B 也放得下，但生成速度只有 4.55 tok/s，用來聊天太慢。我們測的是速度與記憶體，沒有測回答品質。"
  - q: "DGX Spark 上該選 Ollama 還是 vLLM？"
    a: "只有一人使用時，Ollama 就夠了：4-bit 的 Qwen3-4B 生成速度為 65.0 tok/s，vLLM 為 66.4。同時有 8 個請求時 vLLM 較快，總吞吐量為 386.5 對 321.6 tok/s。若要用 Ollama 服務多人，請設定 OLLAMA_NUM_PARALLEL；未設定時，總吞吐量停在 61.8 tok/s。"
  - q: "用 DGX Spark 自架 AI 會比雲端 API 便宜嗎？"
    a: "如果雲端有同一個模型，就不會。我們在 2026-12-28 查價時，Qwen4-35B-A3B 在 Alibaba Cloud 和 DeepInfra 上每百萬輸出 tokens 為 0.36 美元，而主機價格以 6,950 美元計算。只有用它取代大量使用、且單價高出許多的模型時，才可能在幾個月內回本。"
---

**先說結論：** 可以，一台 DGX Spark（GB10）就能全天候提供實用的本地 LLM 服務。建議從 4-bit 的混合專家（MoE）模型開始。只有自己用就選 Ollama；會有多人或多個 Agent 同時呼叫，就選 vLLM。伺服器交給 systemd 管理，並且只綁定 `127.0.0.1`。

我們在自家 GB10 上的實測結果：

- **放得下什麼：** 我們載入的模型全部放得下，最大的是 gpt-oss-120b，記憶體峰值 61,177 MiB（[模型適配實測表，英文](/blog/dgx-spark-which-llms-fit-128gb/)）。
- **速度多快：** 以 Basalt 執行 Qwen4-35B-A3B，單一請求生成英文文章為 81.1 tok/s，五個請求同時進行時總吞吐量為 202.5 tok/s（[18 組實測](/zh-tw/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)）。
- **成本多少：** 如果雲端有同一個模型，在我們計算的每種用量下都是雲端比較便宜（[成本比較](/zh-tw/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)）。

> **最後更新：2026-12-28。** 我們把本頁的估計值換成自家 GB10 的實測結果，每一節都附上測試方法與原始紀錄的來源頁。RTX 與 Mac 的速度、記憶體規劃表、雙模型 vLLM 指令，以及舊的回本說法都已移除，因為我們沒有公開的實測資料可以佐證。11 月的一次速度測試也一併移除，因為當時沒有公開原始紀錄。

## 128 GB 記憶體跑得動哪些 LLM？

DGX Spark 標示 128 GB，但我們的作業系統看到的是 **121 GiB**，而且由 CPU 與 GPU 共用。模型、context、作業系統和其他程式，全都從這一池記憶體分配。

<div style="overflow-x:auto"><div style="min-width:560px">

| 模型 | 格式 | 引擎 | 記憶體峰值（MiB） | 預填 prefill（tok/s） | 生成（tok/s） |
|---|---|---|---:|---:|---:|
| Qwen3-4B | Q4_K_M | llama.cpp | 5,476 | 3,885 | 57.8 |
| Qwen3-8B | Q4_K_M | llama.cpp | 7,553 | 1,730 | 36.9 |
| gpt-oss-20b（MoE） | MXFP4 | llama.cpp | 12,050 | 3,499 | 71.4 |
| Qwen3.8-27B | NVFP4 | SGLang | 64,519 | 1,637 | 20.8 |
| Llama 3.3 70B | Q4_K_M | llama.cpp | 46,221 | 286.33 | **4.55** |
| gpt-oss-120b（MoE） | MXFP4 | llama.cpp | 61,177 | 591.34 | 29.15 ± 8.33 |

</div></div>

*2026-12-23 測量，context 很短或為空。來源：[DGX Spark 128 GB 模型適配實測（英文）](/blog/dgx-spark-which-llms-fit-128gb/)，內含長 context 結果與原始紀錄。70B 與 120B 兩列是在停用生產環境模型後測量的。*

挑選模型時可以這樣看：

- **優先選混合專家（MoE）模型。** 這類模型生成每個 token 時只讀取部分權重。gpt-oss-120b 用的記憶體比稠密的 Llama 3.3 70B 多，生成卻快得多。不過它每次測試的速度差異很大，29.15 只能當成粗略參考。
- **稠密的 70B 模型放得下，但很慢。** 4.55 tok/s 適合夜間批次工作，用來聊天會很痛苦。
- **記憶體峰值不等於實際需求。** 27B 那一列的 64,519 MiB，大部分是 SGLang 預先保留的 KV cache，權重只占 18.79 GB。
- **要替 context 預留空間。** Qwen3-8B 的 context 從 8,192 增加到 32,768 tokens，記憶體多用了 3,480 MiB。

表中沒有的模型，可以用 [GB10 本地 LLM 伺服器檢查清單（英文）](/blog/gb10-local-llm-server-checklist/)的步驟估算記憶體。

## 該選 Ollama 還是 vLLM？

我們在同一台機器上，用三種引擎執行同一個小模型 Qwen3-4B：

<div style="overflow-x:auto"><div style="min-width:560px">

| 引擎 | 格式 | 1 人，生成速度（tok/s） | 4 個請求，總吞吐量（tok/s） | 8 個請求，總吞吐量（tok/s） |
|---|---|---:|---:|---:|
| vLLM | AWQ 4-bit | 66.4 | 232.2 | **386.5** |
| llama.cpp | Q4_K_M | 65.9 | 222.6 | 342.8 |
| Ollama，`OLLAMA_NUM_PARALLEL=8` | Q4_K_M | 65.0 | 216.1 | 321.6 |
| Ollama，未設定該變數 | Q4_K_M | 63.9 | 62.3 | **61.8** |
| vLLM | BF16 | 21.4 | 97.8 | 181.4 |
| Ollama，`OLLAMA_NUM_PARALLEL=8` | BF16 | 28.2 | 91.5 | 156.8 |

</div></div>

*2026-12-27 測量，五次執行的中位數，每個請求輸入 512 tokens、輸出 256 tokens。AWQ 與 Q4_K_M 是不同的 4-bit 格式。來源：[DGX Spark 上 Ollama 與 vLLM 實測比較（英文）](/blog/dgx-spark-ollama-vs-vllm/)。*

- **只有一人使用：** 選 Ollama。4-bit 模型在三種引擎上的速度差距約在 2% 以內，而 Ollama 最省事。
- **多人或多個 Agent：** 選 vLLM，搭配 4-bit 模型。
- **用 Ollama 服務多人：** 一定要設定 `OLLAMA_NUM_PARALLEL`。未設定時請求會排隊，總吞吐量不會增加。確切設定與記憶體代價請見 [Ollama 並行設定指南（英文）](/blog/ollama-gb10-num-parallel/)。

以上只測了一個 40 億參數的模型，更大的模型排名可能不同。

## 一台機器的首選：Qwen4-35B-A3B

這是我們自己的 Spark 正在執行的模型，使用的引擎叫 Basalt。它有 350 億個參數，但屬於混合專家模型，所以速度仍然很快：

| 提示詞 | 1 個請求，生成速度（tok/s） | 5 個請求，總吞吐量（tok/s） | GPU 平均功耗，1 個／5 個請求 |
|---|---:|---:|---:|
| 程式碼 | 167.8 | 305.8 | 30.5 W／35.6 W |
| 英文文章 | 81.1 | 202.5 | 31.7 W／33.6 W |
| 繁體中文 | 65.3 | 177.6 | 32.7 W／34.0 W |

*Basalt v0.11.0，關閉 thinking。速度於 2026-12-25 測量（[Qwen4-35B-A3B 部署指南](/zh-tw/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)），功耗於 2026-12-28 另行測量（[成本比較](/zh-tw/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)）。這只是 GPU 功耗。我們沒有插座電表，整機耗電會更高。*

Basalt 與 SGLang 都設定為 262,144 tokens 的 context，最多同時處理五個請求。18 組測試的生成速度都是 Basalt 較快，但兩者並非在相同負載下測試，引用倍數之前請先看該頁的測試限制。該頁也有完整的 Basalt 安裝步驟、設定檔與 systemd 服務。

如果想用文件資源較多的引擎，請照下面的 vLLM 步驟進行。

## 在 DGX Spark 上部署 vLLM：逐步教學

### 1. 檢查機器

```bash
uname -m      # 應為 aarch64，需要 arm64 映像檔
free -g       # 記下實際總量，我們的機器顯示 121
docker run --rm --gpus all nvidia/cuda:13.0.0-base-ubuntu24.04 nvidia-smi
```

如果最後一個指令沒有顯示 GPU，請先修好 NVIDIA Container Toolkit 再繼續。

### 2. 下載 4-bit 模型

```bash
hf download Qwen/Qwen3-4B-AWQ \
  --revision 74d4bd2bd4bff9cafc9345221320bffb08b406a3 \
  --local-dir ~/models/Qwen3-4B-AWQ
```

先從這個小模型開始。它就是我們測試用的版本，你可以先和上表比對速度，再換成更大的模型。

### 3. 啟動伺服器

```bash
docker run -d --name vllm --gpus all --shm-size=8g \
  -p 127.0.0.1:8010:8000 -v ~/models:/models \
  nvcr.io/nvidia/vllm:26.12-py3 \
  vllm serve /models/Qwen3-4B-AWQ --served-model-name local \
    --gpu-memory-utilization 0.25 --max-model-len 32768 \
    --host 0.0.0.0 --port 8000
```

容器與參數都和我們的測試相同，只把模型名稱改得簡單一點。

**不要直接照抄獨立顯示卡教學裡的 `--gpu-memory-utilization 0.9`。** 在 DGX Spark 上，這個比例是以整個共用記憶體池計算的。在我們的 [GB10 vLLM 測試（英文）](/blog/vllm-dgx-spark-gb10/)中，vLLM 看到 121.63 GiB，設為 0.25 就要求了 30.41 GiB。請先確認還剩多少記憶體，再為更大的模型調高比例。

### 4. 確認能正常回應

```bash
until curl -sf http://127.0.0.1:8010/health; do sleep 2; done

curl -s http://127.0.0.1:8010/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"local","messages":[{"role":"user","content":"Reply with the word ready."}],"max_tokens":32}'
```

第一次啟動請耐心等候。以這個模型來說，從 `docker run` 到就緒，vLLM 花了 132 秒。

### 5. 用 systemd 維持運作

背景執行的容器適合測試。如果伺服器必須在當機或重新開機後自動恢復，就交給 systemd 管理。先用 `docker rm -f vllm` 移除測試容器，把 `VLLM_API_KEY=<你的金鑰>` 寫入 `/etc/vllm/api-key.env`，再將以下內容存成 `/etc/systemd/system/vllm.service`：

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

之後的請求都要加上 `Authorization: Bearer <你的金鑰>` 標頭。我們測過的是容器，不是這個 systemd 服務，正式依賴它之前，請自行測試當機與重新開機的情況。兩種做法的取捨請見 [GB10 上 Docker 與 systemd 的比較（英文）](/blog/docker-vs-systemd-gb10/)。

> **不想自己動手？** 我們的 [DGX Spark 部署套件（$79）](/zh-tw/blog/dgx-spark-kit/)提供 systemd 設定、記憶體規劃表與故障排除手冊，用來在一台 Spark 上執行兩個 vLLM 模型。照著本指南操作並不需要購買。

## 正式使用前的檢查

1. **測試真正的回答，不要只測連接埠。** 引擎卡住時，伺服器仍可能接受連線。請定時送出一個短提示詞，沒有收到文字就發出警示。
2. **每個客戶端都要設定逾時與備援**，重新開機時才不會卡住工作。
3. **不要對外公開。** 維持綁定 `127.0.0.1`，或在前面加上 VPN 或需要驗證的代理伺服器。
4. **固定映像檔標籤。** 測試過後，再主動換到新版本。

[GB10 伺服器檢查清單（英文）](/blog/gb10-local-llm-server-checklist/)涵蓋以上各項，並附上健康檢查計時器、客戶端備援程式碼與測速腳本。上線後該記錄哪些資料，請見[家用 DGX 伺服器監控設計（英文）](/blog/watching-a-home-dgx-llm-server/)。

## 和雲端 API 相比，成本如何？

我們以 6,950 美元的 DGX Spark，對照 2026 年 12 月的 API 價格。查價時 NVIDIA 的商品頁資訊互相矛盾，購買前請確認最新價格。下表為**重度使用**：每月 3 億輸入、1 億輸出 tokens。

| 取代對象 | 每月 API 費用 | 回本時間 |
|---|---:|---:|
| 雲端的同一個 Qwen4-35B-A3B | $54 | 128.7 至 319.0 個月 |
| Claude Sonnet 5.6 或 GPT-6.2 Sol | $1,600 | 4.3 至 4.4 個月 |
| Claude Opus 5.6 | $3,200 | 2.2 個月 |

*較短的時間假設電費為零，較長的時間假設整機以 240 W 全天候運作。來源：[DGX Spark 與雲端 API 成本比較](/zh-tw/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)，內含價格來源、計算公式，以及輕度與中度使用的結果。*

**最後兩列比較的模型品質並不相等。** 只有本地的 35B 模型足以勝任你的工作時，這個回本時間才成立，而這一點我們沒有測試。建議先用雲端版本試跑自己的工作，花費很低。

簡單的判斷方式：這台機器每月要取代約 **322 美元的 API 費用**，才能在 24 個月內回本。

## DGX Spark 評價：值得買來自架 AI 嗎？

**適合：**

- 提示詞與資料必須留在自己的硬體上
- 有多個 Agent 或多人共用一台伺服器
- 想在一台小型主機上執行大型 MoE 模型，並使用 NVIDIA 自家的軟體生態

**不適合：**

- 只想省錢，而且能在雲端使用同一個開源模型
- 需要用稠密的 70B 模型快速聊天
- 需要頂尖雲端模型的回答品質（我們沒有做過這項比較）

**我們沒有公開實測數據的項目：** 回答品質、vLLM 上的 FP8 或 NVFP4 模型、兩個 vLLM 模型並行，以及插座端的整機功耗。

## 下一步

- [DGX Spark 128 GB 跑得動哪些 LLM？（英文）](/blog/dgx-spark-which-llms-fit-128gb/)：依記憶體與速度挑選模型
- [Ollama 與 vLLM 實測比較（英文）](/blog/dgx-spark-ollama-vs-vllm/)：挑選引擎
- [在 DGX Spark 部署 Qwen4-35B-A3B](/zh-tw/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)：我們自己使用的配置
- [GB10 本地 LLM 伺服器檢查清單（英文）](/blog/gb10-local-llm-server-checklist/)：讓服務更可靠
- [DGX Spark 與雲端 API 成本比較](/zh-tw/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)：先算清楚成本
- [DGX Spark 部署套件](/zh-tw/blog/dgx-spark-kit/)，或[前往 Gumroad 購買](https://slashmaster6.gumroad.com/l/bppdqp?utm_source=blog&utm_medium=seo&utm_campaign=self-hosting-zhtw)：執行兩個 vLLM 模型的付費設定檔
