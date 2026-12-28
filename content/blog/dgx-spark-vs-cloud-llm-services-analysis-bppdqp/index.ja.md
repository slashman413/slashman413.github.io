---
title: "DGX Spark とクラウド API のコスト比較：実測まとめ"
seo_title: "DGX Spark vs クラウド API：実測コストと回収期間"
description: "1台の GB10 で実測した速度と GPU 消費電力をもとに、DGX Spark とクラウド API のコストと回収期間を比較した要約です。全文は英語版にあります。"
date: "2026-08-06T08:00:00+08:00"
lastmod: "2026-12-28T13:19:15+08:00"
draft: false
hide_dgx_offer: true
slug: "dgx-spark-vs-cloud-llm-services-analysis-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "cloud-api", "cost", "qwen", "basalt", "benchmark"]
---

このページは要約です。価格の出典、計算式、全18ケースの結果は[英語版の全文](https://slashmantools.us/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/)をご覧ください。

**結論：** 同じモデルをクラウドで使えるなら、計算したすべての利用量でクラウドのほうが安くなりました。DGX Spark の価格は 6,950 ドルです。一方、Qwen4-35B-A3B は Alibaba Cloud と DeepInfra で出力100万トークンあたり 0.36 ドルです。価格はすべて 2026-12-28 に確認しました。

次の表は、月に入力3億トークン、出力1億トークンを使う場合です。短いほうの期間は電気代ゼロ、長いほうは本体が 240 W で24時間動き続ける場合の計算です。

| 比較対象 | 月額 API 料金 | 回収期間 |
|---|---:|---:|
| クラウドの Qwen4-35B-A3B | $54 | 128.7〜319.0 か月 |
| Claude Sonnet 5.6 または GPT-6.2 Sol | $1,600 | 4.3〜4.4 か月 |
| Claude Opus 5.6 | $3,200 | 2.2 か月 |

- 下の2行は、品質が同等のモデルどうしの比較ではありません。ローカルの 35B モデルで十分にこなせる作業にだけ当てはまります。
- 生成中の GPU の平均消費電力は 33.6 W でした。これは GPU だけの値で、コンセントで測った本体全体の消費電力ではありません。
- 利用量が少ない場合は、ほぼ常にクラウドのほうが安くなります。

数字を引用する前に、英語版の[計算に含めていない項目](https://slashmantools.us/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/#caveats)を確認してください。
