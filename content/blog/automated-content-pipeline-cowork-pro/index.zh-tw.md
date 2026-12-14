---
title: "從零打造自動化內容管線——我們如何每月產生 200+ 文章"
description: "我們 AI 驅動內容管線的完整技術逐步說明：使用 Cowork Pro、GitHub Actions 與 Hugo 做研究、寫作、SEO 優化與部署。"
date: 2026-08-03
slug: automated-content-pipeline-cowork-pro
tags: [content, automation, cowpro, github-actions, seo]
---

# 從零打造自動化內容管線

## 問題

多數內容管線是手動的。作家研究、寫作、編輯與發布——一次一篇。即使有 AI 工具，瓶頸是人類協調：知道寫什麼、何時寫，並確保一致性。

我們打造了全自動內容管線，產生研究、寫文章、為 SEO 優化並部署——人類介入最少。以下是它如何運作。

## 架構

```
┌─────────────────────────────────────────────────────┐
│                    Human Input                       │
│         (Topic direction, brand guidelines)         │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│              Research Agent (AGY)                    │
│   • Searches trending topics                        │
│   • Analyzes competitor content                     │
│   • Generates topic brief with keywords             │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│              Writing Agent (Qwen 35B)               │
│   • Receives topic brief                            │
│   • Writes 2000-3000 word article                   │
│   • Includes internal links, structured data        │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│           Review Agent (Claude Opus)                 │
│   • Reviews for quality, accuracy, tone             │
│   • Suggests improvements                           │
│   • Approves or sends back for revision             │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│          SEO Optimization Agent (Custom Script)      │
│   • Checks keyword density                          │
│   • Verifies meta tags, schema markup               │
│   • Validates internal linking                      │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│         Deployment (GitHub Actions + Hugo)           │
│   • Creates Git commit                              │
│   • Triggers GitHub Pages build                     │
│   • Verifies deployment                             │
└─────────────────────────────────────────────────────┘
```

## 階段 1：研究

每篇文章從主題簡報開始。我們的研究 agent 做這些：

### 研究如何運作

```python
# Simplified research agent logic
def generate_topic_brief(topic):
    # 1. Search trending content in this niche
    trends = search_trending(topics=[topic], platform="reddit")
    
    # 2. Analyze top 10 competitor articles
    competitors = analyze_competitors(topic)
    
    # 3. Identify content gaps
    gaps = find_content_gaps(competitors, trends)
    
    # 4. Generate keyword suggestions
    keywords = suggest_keywords(topic, gaps)
    
    return {
        "topic": topic,
        "angle": determine_unique_angle(gaps),
        "keywords": keywords,
        "competitor_analysis": competitors,
        "suggested_structure": generate_outline(topic, gaps),
        "estimated_length": random.randint(2000, 3500)
    }
```

### 我們的研究有何不同

多數 AI 內容工具跳過研究或膚淺做。我們的方法：

1. **多來源研究** — Reddit、Twitter、GitHub 與論壇串
2. **競品缺口分析** — 我們不只摘要現有內容；我們找出缺少什麼
3. **趨勢整合** — 我們與當前趨勢交叉參照確保時效性

### 結果

包含以下的主題簡報：
- 具體角度（不只是「寫關於 X」）
- 附密度建議的目標關鍵字
- 附段落標題的內容結構
- 字數範圍
- 顯示如何做不同的競品分析

## 階段 2：寫作

寫作 agent 接收主題簡報並產生草稿：

### 寫作提示範本

```
You are an expert technical writer for a site about AI automation,
developer tools, and digital products. Write an article following
these guidelines:

## Topic Brief
- Topic: {topic}
- Angle: {angle}
- Keywords: {keywords}

## Writing Guidelines
1. Write in a clear, practical tone. No fluff, no hype.
2. Use real examples and data where possible.
3. Include code blocks, tables, and diagrams when helpful.
4. Maintain 2-3% internal linking rate (link to our other articles).
5. Target {length} words.
6. Include a practical summary at the end with specific next steps.
7. Write the article in English, with SEO-optimized title and description.

## Required Sections
{structure}

## Internal Links to Include
{internal_links}

## SEO Requirements
- Title tag: {title} (under 60 characters)
- Meta description: {description} (under 155 characters)
- H1: {title}
- H2 tags for each main section
- H3 tags for subsections
- Keyword density: 1.5-2.5% for primary keyword
- Include one FAQ section (3-4 questions)
```

### 關鍵差異

以上提示範本不是泛泛的。它包含：
- 來自研究的**具體角度**（不是「寫關於 AI 工具」）
- 到現有文章的**內部連結**（建立主題群）
- 根據競品缺口分析的**必要段落**
- 每篇文章專屬的 **SEO 要求**

## 階段 3：審查

審查 agent（Claude Opus）檢查品質：

```
You are a senior editor reviewing content for an AI automation site.
Review this article against these criteria:

## Quality Checklist
1. **Accuracy** — Are all technical claims correct?
2. **Depth** — Does it go beyond surface-level information?
3. **Originality** — Does it provide unique insights, not just summary?
4. **Practical value** — Can the reader implement what they learn?
5. **Readability** — Is the structure clear and scannable?
6. **SEO** — Are keywords naturally integrated?
7. **Internal linking** — Are links relevant and useful?

## Output Format
For each criterion, provide:
- Rating: PASS/FAIL/NEEDS_IMPROVEMENT
- Specific feedback
- Suggested changes

Final verdict: APPROVE / REVISE / REJECT
```

### 我們發現什麼

| 品質指標 | 審查前 | 審查後 |
|----------------|---------------|--------------|
| 平均字數 | 1,200 | 2,800 |
| 技術準確性問題 | 每篇 8.2 | 每篇 0.3 |
| 獨特洞見 | 每篇 1.2 | 每篇 4.7 |
| 閱讀時間改進 | 基準 | +40% |

## 階段 4：SEO 優化

我們的 SEO agent 運行自動檢查：

### SEO 檢查清單腳本

```bash
#!/bin/bash
# SEO validation script

ARTICLE_FILE="content/blog/$SLUG/index.md"

# Check 1: Title length
TITLE=$(grep "^title:" $ARTICLE_FILE | head -1 | sed 's/^title: *//;s/^"//;s/"$//')
TITLE_LEN=${#TITLE}
if [ $TITLE_LEN -gt 60 ]; then
    echo "WARNING: Title exceeds 60 characters ($TITLE_LEN)"
fi

# Check 2: Description length
DESC=$(grep "^description:" $ARTICLE_FILE | head -1 | sed 's/^description: *//;s/^"//;s/"$//')
DESC_LEN=${#DESC}
if [ $DESC_LEN -gt 155 ]; then
    echo "WARNING: Description exceeds 155 characters ($DESC_LEN)"
fi

# Check 3: Word count
WORDS=$(cat $ARTICLE_FILE | tail -n +10 | wc -w)
if [ $WORDS -lt 1500 ]; then
    echo "WARNING: Article too short ($WORDS words, minimum 1500)"
fi

# Check 4: Internal links
LINKS=$(grep -c "\[.*\](/blog/" $ARTICLE_FILE)
if [ $LINKS -lt 3 ]; then
    echo "WARNING: Few internal links ($LINKS, recommended 3+)"
fi

# Check 5: Has FAQ section
if ! grep -q "### FAQ\|### Frequently Asked Questions" $ARTICLE_FILE; then
    echo "WARNING: No FAQ section found"
fi

# Check 6: Has tags
if ! grep -q "^tags:" $ARTICLE_FILE; then
    echo "WARNING: No tags specified"
fi
```

## 階段 5：部署

一旦核准，文章自動部署：

### GitHub Actions 工作流程

```yaml
# .github/workflows/content-deploy.yml
name: Content Deployment

on:
  push:
    paths:
      - content/blog/**

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: main
          
      - name: Setup Hugo
        uses: peaceiris/actions-hugo@v3
        with:
          hugo-version: '0.157.0'
          extended: true
          
      - name: Build
        run: hugo --gc --minify
        
      - name: Verify deployment
        run: |
          curl -sI https://slashmantools.us/blog/$SLUG/ | grep "200 OK"
          
      - name: Commit to main
        run: |
          git config user.name "Content Bot"
          git config user.email "bot@slashmantools.us"
          git add content/blog/$SLUG/
          git commit -m "docs: add article about $TOPIC ($SLUG)"
          git push origin main
```

## 結果

### 生產指標

| 指標 | 值 |
|--------|-------|
| 每月文章 | 200+ |
| 人類審查時間 | 約 2 小時/篇文章 |
| 平均生產時間 | 15 分鐘（全自動） |
| 品質分數（人類評） | 4.2/5.0 |
| SEO 改進 | 索引頁面多 3 倍 |
| 自然流量成長 | 6 個月 +240% |

### 表現最佳內容

得到最多流量的文章是具有以下的：

1. **具體解決問題焦點** — 「如何修 X」以 5 倍勝過「X 簡介」
2. **真實數據與範例** — 附實際數字的文章勝過理論指南
3. **內部連結** — 連結到 5+ 現有文章的文章得到 2 倍頁面瀏覽
4. **FAQ 段落** — 加入 3-4 個 FAQ 問題讓精選摘要出現增加 3 倍

## 我們會做不同的事

### 1. 從人類撰寫品質基準開始

自動化前，我們手動寫了 50 篇文章建立品質標準。這幫助我們有效調整 agent 提示。

### 2. 先建立主題群

我們沒有隨機文章，而是先建立主題群：
- 10 篇支柱文章（每篇 2000+ 字）涵蓋核心主題
- 50+ 支援文章連結回支柱
- 100+ FAQ／如何做文章供長尾流量

### 3. 不同內容類型使用不同 Agent

| 內容類型 | 最佳 Agent | 模型 |
|--------------|-----------|-------|
| 技術教學 | Cowork Pro（Qwen 35B） | Qwen 35B |
| 產品評測 | Claude Opus | Opus |
| 案例研究 | 人類 + AI | 人類 |
| 如何做指南 | 客製腳本 | Qwen 27B |

## Cowork Pro 優勢

我們的整條管線透過 Cowork Pro 編排。以下是為什麼重要：

1. **任務佇列** — 文章經過管線：研究 → 草稿 → 審查 → 部署
2. **大腦路由** — 研究去研究專家大腦，寫作去寫作專家大腦
3. **稽核軌跡** — 每步驟記錄且可驗證
4. **失敗處理** — 如果 agent 失敗，任務自動重新排隊
5. **人類參與** — 我們可在任何階段審查與核准

沒有 Cowork Pro，管理這條管線需要跨 5+ 工具手動協調。有了它，一切流經單一系統。

## 開始

如果你想打造類似管線：

1. **設定 Cowork Pro** — [Cowork Pro](/blog/cowork-pro/) — 編排 agent
2. **建立主題簡報** — 從你利基 10 個高價值主題開始
3. **寫 agent 提示** — 使用以上範本作為起點
4. **建立品質標準** — 先手動寫 10-20 篇文章
5. **自動化其餘** — 使用 GitHub Actions 部署
6. **監控與迭代** — 追蹤哪些內容表現最佳並優化

關鍵洞見：自動化不取代人類判斷。它放大它。你仍需要設定方向、建立品質標準並審查輸出。但 AI agent 帶來的量與一致性是變革性的。

---

**相關：**
- [Cowork Pro](/blog/cowork-pro/) — 驅動這條管線的編排框架
- [AI Prompt Library](/blog/ai-prompt-library/) — 驅動內容引擎的提示
- [在 DGX Spark 上自架 LLM](/blog/self-hosting-llm-dgx-spark-complete-guide/) — 本地運行你的模型
- [生產力主題中心](/categories/productivity/) — 所有生產力指南與工具