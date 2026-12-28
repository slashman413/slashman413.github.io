---
title: "DGX Spark（GB10）で Qwen4-35B-A3B を動かす：SGLang と Basalt の実測まとめ"
seo_title: "DGX Spark で Qwen4-35B-A3B：SGLang と Basalt の実測"
description: "1台の DGX Spark（GB10）で Qwen4-35B-A3B を動かした実測のまとめです。SGLang と Basalt の生成速度と初回トークンまでの時間を比較します。手順の全文は英語版にあります。"
date: "2026-08-05T08:00:00+08:00"
lastmod: "2026-12-28T12:49:00+08:00"
draft: false
slug: "deploy-qwen-35b-dgx-spark-tutorial-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "qwen", "basalt", "sglang", "benchmark"]
---

このページは要約です。インストール手順、設定ファイル、systemd ユニット、全18ケースの結果は[英語版の完全ガイド](https://slashmantools.us/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/)をご覧ください。

2026-12-25 に、1台の DGX Spark（GB10、128 GB ユニファイドメモリ）で、同じベンチマークスクリプトを使って SGLang と Basalt の Qwen4-35B-A3B を測定しました。どちらもコンテキスト長は 262,144 トークン、同時リクエスト数は最大5です。

次の表は、thinking をオフにし、SGLang 側にほかのトラフィックがなかったケースの一部です（3回測定の中央値）。

| テスト | SGLang | Basalt |
|---|---:|---:|
| 繁体字中国語、1リクエスト、リクエストあたりの速度（tok/s） | 32.5 | 65.3 |
| 繁体字中国語、5並列、合計スループット（tok/s） | 100.6 | 177.6 |
| 英語の文章、5並列、合計スループット（tok/s） | 117.1 | 202.5 |
| 英語の文章、4並列、最初のトークンまでの時間（秒） | 0.21 | 0.55 |

- 生成速度は18ケースすべてで Basalt が上回りました。最初のトークンまでの時間は、18ケース中14ケースで SGLang のほうが短くなりました。
- 2つのエンジンは同じ負荷条件で測定したものではなく、モデルファイルと KV キャッシュの形式も異なります。倍率を引用する前に、英語版の[注意点](https://slashmantools.us/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/#caveats)を確認してください。

生データとベンチマークスクリプトは [GitHub のレシピ（commit 777cc47）](https://github.com/slashman413/dgx-spark-field-notes/tree/777cc474d9b014c3b9384743a46ac28f34324392/qwen4-35b-a3b)にあります。
