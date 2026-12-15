---
title: "Grill-Me対話仕様設計：AIに正しい質問だけをさせる"
date: "2026-08-03T11:00:00+08:00"
description: "Grill-Me対話仕様ループの完全な設計解説：AIが本当に曖昧な質問だけをどう尋ねるか、次元と重要度フラグが仕様カバレッジをどう追跡するか、そして一度に1つの質問が対話設計の黄金律である理由。"
slug: "grill-me-spec-design"
tags: [ai, grill-me, spec, prompt-engineering, interaction-design, workflow]
draft: false
schema: "Article"
---

# Grill-Me対話仕様設計：AIに正しい質問だけをさせる

**SEOキーワード**：Grill-Me、対話仕様設計、AI Q&A設計、仕様カバレッジ、プロンプトエンジニアリング、仕様駆動開発、AIのための対話設計

「正しい質問をする」ことは、AIシステム設計で最も過小評価されている能力です。

市場にあるほとんどの「AIワークフロー」ツールの対話設計は2種類です。**最初に20個の質問をする**（ユーザーはすぐにタブを閉じます）か、**何も聞かない**（誤解がリリース後に静かに積み重なります）かです。Grill-Meループは第三の道です。**本当に曖昧なことだけを、一度に1つずつ、仕様カバレッジが満ちるまで尋ねる**のです。

本記事ではGrill-Meの設計を分解します。これは[AI Workflow Builder](https://slashmantools.us/ja/blog/ai-workflow-builder/)の中核対話エンジンの仕様でもあります。

## 中核コンセプト：次元と重要度

Grill-Meは「曖昧さ」を6つの次元に構造化します。

| 次元 | 確定すべき質問 |
|-----------|----------------------|
| goal | 成功した実行は、どんな単一の具体的な成果物を生まなければならないか？ |
| inputs | 入力はどこから来るのか？フォーマットは何か？ |
| outputs | 出力の形は何か？どこへ行くのか？ |
| constraints | 硬い制約はあるか？（予算、時間、ツール、規制） |
| success | 正しく実行されたとどう分かるか？いつ出力を拒否すべきか？ |
| edge_cases | 失敗時の挙動は何か？ |

各次元には2つのタグが付きます。**重要度**（criticalかどうか）と**カバレッジ**（回答済みかどうか）です。仕様が準備完了になるのは「すべてのcriticalな次元がカバーされた」ときだけです。これはプログラム可能な完了の定義です。

```json
{
  "coverage": { "goal": true, "inputs": true, "outputs": false,
                "constraints": false, "success": false, "edge_cases": false },
  "ready": false,
  "missing": ["outputs", "success"],
  "warnings": ["constraints", "edge_cases"]
}
```

## 設計原則1：一度に1つの質問

「質問の壁」に対する人間の許容度はゼロです。一度に1つには4つの利点があります。

1. **認知負荷が低い**：各質問にじっくり答えられます
2. **回答の質が高い**：単一の質問 → 単一の焦点 → より正確な回答
3. **適応可能な経路**：前の回答に基づいて次の質問を決められます
4. **離脱コストが低い**：ユーザーは常に「あといくつか」を知っています

## 設計原則2：本当に曖昧なことだけを尋ねる

Grill-Meは嘘発見器ではありません。**差分Q&A**です。

- プロンプトですでに明確な次元 → **スキップ**（例：「team@company.comに送って」は、出力先を再度聞かないことを意味します）
- 部分的に曖昧な次元 → 欠けている部分だけを尋ねる
- 完全に省略されたcriticalな次元 → 必ず尋ねる（critical）

「曖昧さ」の判断は仕様ビルダーから来ます。各次元には閾値があり、不十分な回答はmissingとしてフラグ付けされます。

## 設計原則3：質問は回答可能でなければならない

悪い質問はこうです。「あなたのシステムには優れたスケーラビリティが必要ですか？」— 無意味な質問です。誰がノーと言うでしょうか？

良い質問はこうです。「各実行で何社の競合を扱いますか？10社未満ですか、それとも100社超ですか？」— ユーザーに**具体的で、アーキテクチャに影響する選択**を迫ります。

基準はこうです。回答が「はい」か「いいえ」かでワークフロー構造が変わらないなら、その質問はすべきではありません。

## 設計原則4：回答はバージョン管理された仕様に入る

すべての回答は、バージョン管理された仕様（spec.yaml）にリアルタイムで書き込まれます。仕様が唯一の真実の源です。

- **監査可能**：すべての設計判断に系譜があります
- **再現可能**：同じspec → 同じDAG → 同じコード
- **進化可能**：要件変更 → specを編集 → 再生成。接着コードをいじるのではありません

## 実践：「市場調査」から構築可能な仕様へ

```
Q1 (goal): What single concrete deliverable must a successful execution produce?
A1: A daily Markdown report containing pricing for 5 competitors

Q2 (inputs): Where does the competitor list come from?
A2: I provide a URL list, stored in project settings

Q3 (success): How do you know it ran correctly this time?
A3: All 5 have prices, and a sample matches the source pages

Q4 (edge_cases): What happens when one site blocks scraping?
A4: Flag "pending manual review," do not interrupt the other 4

→ coverage: goal✓ inputs✓ outputs✓(from prompt) success✓ edge_cases✓ → ready: true
```

注：outputsは尋ねられませんでした。プロンプトがすでに「毎日の要約を送って」と言っていたからです。これが**本当に曖昧なことだけを尋ねる**ということです。

## 従来のspec-firstとの違い

| | 従来のspec-first | Grill-Me |
|---|---|---|
| 開始 | 空のドキュメント | 単一のプロンプト |
| 質問 | すべてを一度に列挙（壁） | 一度に1つ（適応的） |
| 曖昧さの処理 | すべてを尋ねる | 欠けているものだけを尋ねる |
| 完了の定義 | 人間の判断 | カバレッジベース（プログラム的） |
| 仕様の進化 | ドキュメントを書き直す | バージョン管理された増分 |

## Grill-Meを使わないとき

正直に言います。目標が明確で、入力と出力が固定され、失敗経路がないタスク（例：「このCSVをJSONに変換して」）にはQ&Aは不要です。Grill-Meの価値は曖昧さの高いタスクにあります。マルチエージェントシステム、自動化パイプライン、リサーチエージェントです。基準は、プロンプト自体がすでに完全な仕様なら、直接構築することです。

## 始める

Grill-Meエンジンは[AI Workflow Builder](https://slashmaster6.gumroad.com/l/amwkf?utm_source=blog&utm_medium=seo&utm_campaign=aiwb)のオープンソースの中核（MITライセンス）で、ドメイン層にはフレームワーク依存がゼロです。ソースを直接読んで学んだり、フォークして自分のQ&Aエンジンを構築したりできます。

さらに読む：[マルチエージェントAIワークフローの設計方法](/ja/blog/designing-multi-agent-ai-workflows-guide/) · [AI Workflow Builderで最初のAIワークフローを構築する](/ja/blog/ai-workflow-builder-tutorial/)
