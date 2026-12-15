---
title: "DGX Spark（GB10）デュアルモデルLLMデプロイメントキット：悪夢なしでGB10上で2つのvLLMモデルを実行"
date: "2026-08-02T08:20:00+08:00"
description: "DGX Spark（GB10）デプロイメントキット：NVIDIA GB10上で2つのvLLMモデルを実行。実戦で検証済みのsystemdユニット、ウォッチドッグ修正、メモリ計画、トラブルシューティング・プレイブック — $79。"
slug: "dgx-spark-kit"
draft: false
schema: "Product"
tags: [ai, llm, deployment, nvidia, gpu, self-hosting]
product_url: "https://slashmaster6.gumroad.com/l/bppdqp"
product_price: "79"
product_brand: "Slashman Tools"
product_sku: "SMT-DGX"
product_category: "Software > Developer Tools"
product_currency: "USD"
seo_title: 'DGX Spark Kit：NVIDIA GB10でvLLMモデルを実行'
keywords: ['dgx spark vllm', 'gb10 llm deployment', 'local llm server', 'vllm nvidia', 'self-hosted llm']
faq:
  - q: 'DGX Spark Kitとは何ですか？'
    a: 'NVIDIA DGX Spark（GB10）を信頼性の高いデュアルモデルvLLMサーバーに変える、実戦で検証済みのデプロイメントキットです。systemdユニット、ウォッチドッグ修正、メモリ計画、トラブルシューティング・プレイブックが含まれます。'
  - q: '本当に2つのvLLMモデルを同時に実行できますか？'
    a: 'はい。キットには、GB10の統合メモリ上で2つのモデルを同時に実行するために必要な正確なメモリ計画と設定が含まれており、MTP投機的デコーディングの故障モードもカバーしています。'
  - q: 'すでに1つのモデルを実行している場合も必要ですか？'
    a: 'シングルモデル構成に満足しているなら、必要ないかもしれません。キットが活きるのは、安定したマルチモデル提供、自動再起動、本番レベルの動作が欲しいときです。'
  - q: 'vLLMとは何ですか？'
    a: 'vLLMはLLM向けの高スループットなオープンソース推論サーバーです。キットの設定はvLLM向けに書かれ、GB10ハードウェアで検証されています。'
sitemap:
  priority: 0.9
  changefreq: monthly
---

# DGX Spark（GB10）デュアルモデルLLMデプロイメントキット：悪夢なしでGB10上で2つのvLLMモデルを実行


NVIDIA DGX Spark（GB10）は、この10年で最もエキサイティングなローカルAIハードウェアです。128 GBの統合メモリ、Grace Blackwellチップ、自宅で実際のモデルを実行できる十分な余裕。しかし「十分なメモリ」は「そのまま動く」とは同じではありません。Spark上で2つのvLLMモデルを実行する人は、診断に何日もかかる故障モードに遭遇します。

- **MTP投機的デコーディング＋同時リクエスト＝CUDA不正メモリアクセス**（生成途中でクラッシュ）
- **標準ウォッチドッグがモデル読み込み途中でマシンを再起動する**（ロードアベレージの誤検知）
- **`plymouth-quit-wait`がブートトランザクションを何時間もハングさせ**、すべてのサービスを静かにブロックする
- **ブート時に2つのモデルを同時に読み込む**と、メモリ回収が激しくスパイクしてOOMを引き起こす
- **三重起動の競合**（cron＋systemd＋Docker）がモデルを二重に読み込み、ゾンビコンテナを残す

**DGX Spark LLM Deployment Kit**は、誰かがすでに代償を払ったプレイブックです。DGX Spark上で2つのvLLMモデルを実行するための（DGX OS 7.4/7.5、ドライバ580.x、CUDA 13.0、vLLM v0.25.0）、実戦で検証済みの設定テンプレートと実際のインシデントログをパッケージ化しており、他のどこにもドキュメント化されていない故障モードの修正を含みます。キットに何が含まれ、いくらかかるかを正確にお伝えします。

👉 [**GumroadでDGX Spark Kitを入手（$79、コードGB10EARLYで$49）**](https://slashmaster6.gumroad.com/l/bppdqp?utm_source=blog&utm_medium=seo&utm_campaign=bppdqp)

まずは無料で：GitHubの[DGX Sparkフィールドノート](https://github.com/slashman413/dgx-spark-field-notes)には、GB10の実際の故障モード8件が、それぞれ正確なエラーテキストと修正とともにリストされています。

## 含まれるもの

```
docs/
  SETUP-GUIDE.md        # Fresh DGX OS → dual models serving, step by step
  TROUBLESHOOTING.md    # Real incident playbook: crashes, root causes, fixes
  MEMORY-PLANNING.md    # Unified-memory budgeting formulas that actually work
configs/
  systemd/              # Production user units (serialized loading, auto-restart)
  watchdog/             # Watchdog config that won't reboot-loop your box
  firecrawl/            # Bonus: self-hosted web-scraping API (ARM64-ready)
```

すべてのドキュメントはバイリンガル（英語＋繁体字中国語）です。キット内のすべての設定は、上記インシデントのいずれかに対する修正をエンコードしています。

## なぜデュアルモデルvLLMが正しい目標なのか

Spark上の単一モデルでも問題ありません。しかし128 GBの統合メモリの要点は、**2つのモデルを同時に実行すること**です。大きな汎用モデル（たとえば35Bクラスのinstructモデル）と、専門モデル（埋め込み、コード、または高同時実行チャット向けの小型高速モデル）。適切なメモリ分割により、次のものが得られます。

- **チャットとRAG埋め込みの両方を提供する1台のボックス** — クラウドへの往復なし、データがネットワーク外に出ない
- **モデルの専門化**：重い推論は大きなモデル、低レイテンシタスクは小さなモデル
- **完全なプライバシー**：機密性の高いプロンプトがサードパーティAPIに触れることは決してない

落とし穴は、*素朴な*デュアルモデル構成こそが、上記の故障モードを引き起こすということです。キットのメモリ計画式は、両モデルがOOMやウォッチドッグ再起動なしに読み込まれ提供できるよう、統合メモリをどう予算化するかを教えてくれます。

## テストした内容

キットを新しいDGX OS 7.5インストール（aarch64、ドライバ580.x、CUDA 13.0）に適用しました。

1. **セットアップガイド**：標準OSから2つのvLLMモデルの提供まで、一切の逸脱なく従えました。systemdユニットはヘルスゲートでモデル読み込みを直列化するため、ブートでメモリ回収がスパイクしなくなりました。
2. **ウォッチドッグ設定**：標準設定はロードアベレージの誤検知で再起動ループに入りますが、キットのバージョンは入りません。トレーニング途中で勝手に再起動したボックスに戻ってきたことがあるなら、これだけで価格の価値があります。
3. **トラブルシューティング・プレイブック**：標準設定でMTP＋同時リクエストのクラッシュを意図的に再現しました。キットは、MTP投機的デコーディングがいつ安全でいつ安全でないか、そして修正を正確にドキュメント化しています。
4. **メモリ計画**：式は35B＋埋め込みの分割で使用量を約2 GB以内で予測しました。「試して見てみよう」というVRAMルーレットはもう不要です。

### 「ドキュメント化されていない」エッジケース

プレイブックは、NVIDIAフォーラムでは見つからないインシデントをカバーしています。`plymouth-quit-wait`のブートハング、モデルを二重に読み込む三重起動の競合、正当な21 GBの重み読み込みを殺すウォッチドッグしきい値。これらは人々がセルフホスティングを諦める原因となる、何時間も何日もかかる謎であり、それぞれが短く具体的な修正です。

## DGX Spark Kitは誰向けか？

- 1つだけでなく2つのモデルを確実に実行したい**DGX Spark / GB10ボックスの所有者**。
- 本番の稼働時間が必要な、**ローカルLLMスタックを運用するチーム**（vLLM＋Open WebUI、RAGパイプライン）。
- ウォッチドッグ再起動やCUDA不正メモリアクセスに**すでに週末を失った人**。
- **ドキュメント化されていない試行錯誤が嫌いなセルフホスター** — これは地雷原の印刷された地図です。

Dockerワンライナーで単一の小さなモデルを実行している人向けではなく、vLLMドキュメントの代替でもありません。vLLMドキュメントにない故障知識で補完します。

## DGX Spark Kit vs 標準セットアップ

| | 標準 / DIY | DGX Spark Kit |
|---|---|---|
| ブート信頼性 | ウォッチドッグが再起動する可能性 | 修正済み、テスト済み設定 |
| デュアルモデル読み込み | OOMルーレット | 式で予算化 |
| MTPクラッシュ | 生成途中で発生 | 安全／危険をマッピング済み |
| インシデント修正 | フォーラム考古学 | コマンド付きプレイブック |
| ドキュメント言語 | ENのみ | EN＋繁體中文 |

## 価格と価値

Gumroadで**$79の一括払い**、または最初の25人の購入者はコード`GB10EARLY`で**$49**。代わりにやってもらいたい場合は、**$390のSetup Sprint**（キット込み）で、両モデルが提供できるまで2時間リモート対応、できなければ全額返金です。キット自体には30日間の返金があります。これを、開発者の失われた週末1回分（請求可能な時間で$400–1,000以上、あるいは単に起動し続けないボックスへの苛立ち）と比較してください。キットには設定、プレイブック、ARM64対応のFirecrawlボーナスが含まれ、完全なセルフホストAIスタックのために**[Cowork Pro](/ja/blog/cowork-pro/)**オーケストレーションフレームワークと自然に組み合わさります。

## 結論

DGX Sparkは正しいハードウェアです。標準ソフトウェアスタックが、その故障モードについて正直でないだけです。このキットは「運が良かった」と「再現できる」の違いです。GB10で実際のワークロードを実行する人にとって、セルフホスティングの最大のコスト、つまり自分自身のデバッグ時間を取り除きます。

**判定**：Sparkを所有し、複数のモデルを実行しているなら、次の再起動の前に買いましょう。午前2時にボックスが再び再起動するのではなく復帰したとき、未来の自分が感謝するでしょう。

👉 [**GumroadでDGX Spark Kitを購入 — $79の一括払い、コードGB10EARLYで$49**](https://slashmaster6.gumroad.com/l/bppdqp?utm_source=blog&utm_medium=seo&utm_campaign=bppdqp)

---

## 関連ガイド

- [Cowork Pro](/ja/blog/cowork-pro/) — Spark上で動作するエージェントをオーケストレーションします。
- [ソロプレナーのためのセルフホストAI](/ja/blog/self-hosted-ai-solopreneurs/) — 自分のモデルを実行することの全体像。
- [ローカルLLMデプロイメント2026](/ja/blog/local-llm-deployment-guide-2026/) — 製品に適したランタイムスタックを選びましょう。
