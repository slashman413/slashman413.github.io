---
title: "AI Workflow Builderで最初のAIワークフローを構築する：完全チュートリアル"
date: "2026-08-03T12:00:00+08:00"
description: "インストールからローンチまでの完全チュートリアル：AI Workflow Builderを使って単一プロンプトを検証済みDAGと実行可能なPythonコードに変えます。Grill-Me Q&A、プリフライト検証、GitHub公開のステップバイステップ操作を含みます。"
slug: "ai-workflow-builder-tutorial"
tags: [ai, workflow, tutorial, grill-me, dag, python, github]
draft: false
schema: "Article"
---

# AI Workflow Builderで最初のAIワークフローを構築する：完全チュートリアル

**SEOキーワード**：AI Workflow Builderチュートリアル、AIワークフローの構築、Grill-Meチュートリアル、マルチエージェント・ワークフローチュートリアル、プロンプトからワークフローへのチュートリアル、AIワークフローチュートリアル

このチュートリアルでは、[AI Workflow Builder](https://slashmaster6.gumroad.com/l/amwkf?utm_source=blog&utm_medium=seo&utm_campaign=aiwb)をインストールから「最初のワークフロー稼働」まで案内します。約30分で、実際に動作するマルチエージェント・ワークフロー、**日次競合価格モニタリング**を構築します。

<div class="product-cta" style="margin:20px 0;padding:16px 18px;background:rgba(99,102,241,.06);border:1px solid rgba(99,102,241,.25);border-radius:12px">
<strong>🎁 何かインストールする前に出力を見たいですか？</strong> <a href="#free-sample-cta">無料AI Workflow Builderサンプル</a>には、実際に検証済みのDAGとそこから生成されたPythonプロジェクトがあり、このチュートリアルが構築するものを正確に調べられます。
</div>

## 前提条件

- Node.js 22.5以上（組み込みの`node:sqlite`を使用）
- npm 10以上
- GitHubアカウント（公開ステップ用、任意）

## ステップ0：インストール

```bash
git clone https://github.com/slashman413/ai-workflow-builder.git
cd ai-workflow-builder
npm install          # install server + web workspaces
npm run dev          # server :4000 + studio :5173
```

http://localhost:5173を開いてください。開発モードではシミュレーションログイン（Continue with GitHub）が提供され、実際の認証情報は不要です。

## ステップ1：最初のプロンプトを入力する

Studioのプロンプト入力に次を入力してください。

```
Build a market research agent that scrapes competitor pricing daily,
analyzes trends, and emails a morning summary to the team
```

**Grill me →**をクリックしてください。AI Workflow Builderはすぐには構築を始めません。まずGrill-Me Q&Aループを起動し、プロンプトの本当に曖昧な部分についてのみ質問します。

## ステップ2：Grill-Meの質問に答える（約3-5問）

次のような質問をされます。

**Q：成功した実行は、どのような単一の具体的な成果物を生まなければなりませんか？**
→ `A daily markdown report with prices for all 10 competitors`

**Q：競合リストはどこから来ますか？**
→ `A URL list I provide in the project settings`

**Q：今回は正しく実行されたことをどう知りますか？**
→ `All 10 competitors have prices, and sampled values match the source pages`

**Q：サイトがスクレイピングをブロックしたらどうなりますか？**
→ `Flag it as needing human review and continue with the rest`

各回答の後、右側のカバレッジインジケーターが更新されます。すべての重要な次元が緑（ready: true）になったら、次のステップへ進めます。

## ステップ3：ワークフローDAGを生成して検証する

**Scaffold**をクリックしてください。システムは次のことを行います。

1. 回答をバージョン管理された仕様（spec.yaml）に組み立てる
2. ワークフローDAGを構築する — およそ次のようになります。

```
[URL List] → [Scraper × 10] → [Parser] → [Compare/Verify] → [Summary Gen] → [Email Send]
                                        ↑                    ↑
                                  [Change Detector]    [Human Review Queue]
```

3. プリフライト静的検証を実行する：サイクル、到達可能性、スキーママッチング、ツール境界、安全境界

DAGに構造的問題がある場合（たとえばパーサーがスキップされ、生HTMLが要約ノードに直接渡される場合）、プリフライトは即座に拒否し、理由を伝えます — **何かを実行する前に**です。

## ステップ4：生成されたPythonコードをレビューする

土台が作られたプロジェクトには次が含まれます。

```
interfaces.py          # Typed interfaces, each node has explicit input/output types
main.py                # Executable entrypoint, resilient main loop with continue_on_error=True
workflow.json          # Validated DAG definition
spec.yaml              # Versioned spec (source of truth)
.github/workflows/ci.yml  # CI from day one
```

LLM呼び出しにはリトライ + フォールバック（`LLM_MAX_RETRIES`、`DEFAULT_AGENT_FALLBACK`）が標準で付きます。LLM呼び出しは本番環境で信頼性が低いため、これはオプションではなく標準機能です。

## ステップ5：ワンクリックでGitHubに公開する（任意）

**Publish**をクリックし、GitHub OAuth（repoスコープ）で認可すると、コンパイルされたワークフローは数秒以内にまったく新しいリポジトリに土台が作られます。CIは即座に実行を開始します。すべての公開は公開台帳に記録され、公開履歴は監査可能です。

## ステップ6：スケジューラーに引き渡す

公開されたワークフローは標準的なPythonプロジェクトです。

```bash
pip install -r requirements.txt
# Run daily via cron or any scheduler
0 9 * * * cd /path/to/workflow && python main.py
```

## よくある質問

**Q：無料ティアでは何を実行できますか？**
A：月10回のGrillセッション + モックプレビュー。Teamティア（月額$99、14日間トライアル）は無制限のGrillとGitHub公開を解放します。永続ソースコードライセンスは完全に無制限で、自分でデプロイします。

**Q：サービスは私のワークフローを実行しますか？**
A：いいえ。Studioは検証とモッキング（mock）のみを担当します。実際の実行は、ローカル／セルフホストで生成されたコード上で行われます。

**Q：LLMキーはどこに保存しますか？**
A：組み込みボールトがエンベロープ暗号化（AES-256-GCM）を使って保存します。平文で表示されることは決してありません。

**Q：Cowork Proと競合しますか？**
A：いいえ。Builderはワークフローを設計して検証し、Cowork Proは実行タスクを長期的にディスパッチします。推奨ワークフローは、Builderが設計 → Coworkが実行です。


<div class="product-cta" style="margin:24px 0;padding:20px;background:rgba(99,102,241,.06);border:1px solid rgba(99,102,241,.25);border-radius:12px;text-align:center">
<p style="font-size:17px;font-weight:800;margin:0 0 6px">独自のマルチエージェント・ワークフローを構築する</p>
<p style="margin:0 0 14px">AI Workflow Builderは、Grill-Me Q&amp;A、プリフライト検証、GitHub公開を備え、プロンプトを検証済みDAGと実行可能なPythonに変えます。永続ソースコードライセンス。</p>
<p style="margin:0"><a href="https://slashmaster6.gumroad.com/l/ai-workflow-builder?utm_source=blog&amp;utm_medium=cta-bottom&amp;utm_campaign=aiwb-tutorial" target="_blank" rel="noopener" style="display:inline-block;padding:10px 22px;background:#a5b4fc;color:#0a0a0f;border-radius:10px;font-weight:700;text-decoration:none">AI Workflow Builderを入手 — $99 →</a></p>
<p style="font-size:13px;margin:10px 0 0">まだ準備できていませんか？まず<a href="#free-sample-cta">無料サンプルワークフローをダウンロード</a>してください。</p>
</div>

## 次のステップ

- [マルチエージェントAIワークフローの設計方法](/ja/blog/designing-multi-agent-ai-workflows-guide/)を読む — 方法論を理解する
- [Grill-Me対話仕様設計](/ja/blog/grill-me-spec-design/)を読む — Q&Aエンジンを理解する
- [AI Workflow Builder（$99）](https://slashmaster6.gumroad.com/l/amwkf?utm_source=blog&utm_medium=seo&utm_campaign=aiwb)を購入して、独自のマルチエージェントシステムの構築を始める
