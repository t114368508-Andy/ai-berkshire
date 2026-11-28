# AI Berkshire — 项目指令

## 项目概述

基于 Claude Code 的价值投资研究 Skill 合集。四大师框架：巴菲特、芒格、段永平、李录。
GitHub: t114368508-Andy/ai-berkshire（fork 自 xbtlin/ai-berkshire）

## 新電腦 clone（2026-11-28 補）

- 這個 repo 在**另一個 GitHub 帳號** `t114368508-Andy`，本機用 SSH 別名 `github-ntut` 連（remote：`git@github-ntut:t114368508-Andy/ai-berkshire.git`），不是 `hj110b13-Andy` 那個帳號的 https。
- 新電腦先產生或複製該帳號的 SSH 金鑰（公鑰要加在 t114368508-Andy 的 GitHub → Settings → SSH keys），再在 `~/.ssh/config` 加：
  ```
  Host github-ntut
      HostName github.com
      User git
      IdentityFile ~/.ssh/<該帳號的私鑰檔>
      IdentitiesOnly yes
  ```
- 然後 `git clone git@github-ntut:t114368508-Andy/ai-berkshire.git`，主分支 `main`。
- `tools/_scan_resume.py`、`tools/_tw_scan.json`、`tools/_tw_universe.json` 是本機掃描暫存（gitignore），新電腦不需要；`skills/` 要用時照下方說明複製到 `~/.claude/commands/`。

## 项目结构

```
skills/          — 投研 Skill 定义（.md），复制到 ~/.claude/commands/ 使用
tools/           — 辅助工具（financial_rigor.py 精确计算、twstock_data.py 台股FinMind取数）
reports/         — 投资研究报告输出
assets/          — 图片等静态资源
```

## 报告目录结构

### 本人產出的報告一律存放於 `reports/andy1/`（最高優先級）

本倉庫 fork 自上游專案，`reports/` 根目錄下混有上游原作者的既有報告。
為區隔兩者，**本人（andy1）使用 skill 產出的所有報告一律存入 `reports/andy1/`**，
上游原作者的既有報告維持原位不動、不改寫、不搬移。

下方命名規範中所有 `reports/` 開頭的路徑，實際存檔時皆應理解為 `reports/andy1/`。
例如個股 checklist 存為 `reports/andy1/{公司名}/{公司名}-checklist-{YYYYMMDD}.md`，
行業漏斗報告存為 `reports/andy1/{行業名}-funnel-{YYYYMMDD}.md`。

**「放根目錄」一律指 `reports/andy1/` 的根，不是 `reports/` 的根。**
下方結構圖與命名規範表格中標註「（根目录）」的項目——行業報告、漏斗報告、
主題判斷報告、多公司報告、以及 `portfolio-latest.md` 組合報告——全部適用本規則，
沒有例外。skill 文件本身寫的路徑（如 `portfolio-review` 指定
`reports/portfolio-latest.md`）**不構成放在 `reports/` 根目錄的理由**，
本規範優先於各 skill 文件的路徑規定。

工作日報已移出本倉庫，改置於 `D:\Claude\金融AI\日報\`（獨立 git 倉庫），
因其涵蓋範圍為工作區底下所有專案，不限本專案。相關規範見 `D:\Claude\金融AI\CLAUDE.md`。

---

所有报告按**公司名**建文件夹，公司相关的所有报告放在对应文件夹内：

```
reports/
├── AI产业研究/              — AI产业链全景研究（置顶）
│   ├── AI五层蛋糕-产业全景研究-20260605.md
│   └── AI五层蛋糕-公众号-20260605.md
├── 腾讯/                    — 腾讯所有研究报告
│   ├── 腾讯-research-20260408.md
│   ├── 腾讯-earnings-2025Q4.md
│   ├── 腾讯-management-20260409.md
│   └── 腾讯-thesis.md
├── 拼多多/                  — 拼多多所有研究报告
├── 泡泡玛特/                — 泡泡玛特所有研究报告
├── 核电-industry-20260409.md — 行业报告放根目录
├── AI算力-funnel-20260509.md  — 漏斗筛选报告放根目录
├── AI-轮动判断-20260509.md    — 主题级综合判断报告放根目录
├── portfolio-latest.md       — 组合报告放根目录
└── 多公司对比-checklist-20260408.md — 多公司报告放根目录
```

## 报告命名规范

| Skill | 文件命名格式 | 示例 |
|------|---------|------|
| /investment-team | `{公司名}/` 目录内含4个视角+最终报告 | `reports/拼多多/最终报告.md` |
| /investment-research | `{公司名}-research-{YYYYMMDD}.md` | `reports/腾讯/腾讯-research-20260408.md` |
| /investment-checklist | `{公司名}-checklist-{YYYYMMDD}.md` | `reports/腾讯/腾讯-checklist-20260408.md` |
| /industry-research | `{行业名}-industry-{YYYYMMDD}.md`（根目录） | `reports/核电-industry-20260409.md` |
| /industry-funnel | `{行业名}-funnel-{YYYYMMDD}.md`（根目录） | `reports/AI算力-funnel-20260509.md` |
| /private-company-research | `{公司名}-private-{YYYYMMDD}.md` | `reports/字节跳动/字节跳动-private-20260408.md` |
| /earnings-review | `{公司名}-earnings-{期间}.md` | `reports/腾讯/腾讯-earnings-2025Q4.md` |
| /earnings-team | `{公司名}/` 目录内含4个大师视角+研究底稿+公众号文章+读者评审 | `reports/腾讯/腾讯-earnings-2025Q4.md`（公众号定稿） |
| /thesis-tracker | `{公司名}-thesis.md`（长期维护） | `reports/腾讯/腾讯-thesis.md` |
| /portfolio-review | `portfolio-latest.md`（根目录，持续更新） | `reports/portfolio-latest.md` |
| /management-deep-dive | `{公司名}-management-{YYYYMMDD}.md` | `reports/腾讯/腾讯-management-20260409.md` |
| /ask | 依路由到的 skill 各自命名規範存檔 | 路由到 checklist 就存 `reports/國巨/國巨-checklist-20260811.md` |

## /investment-team 文件结构

```
reports/{公司名}/
├── README.md                         — 研究框架概览+核心结论
├── 01-商业模式分析-段永平视角.md
├── 02-财务估值分析-巴菲特视角.md
├── 03-行业竞争分析-芒格视角.md
├── 04-风险管理层评估-李录视角.md
└── 最终报告.md                       — Team Lead 综合报告
```

## Skill 客製化與自然語言路由（最高優先級）

### Skill 修改後必須同步（否則不生效）

倉庫的 `skills/` 是原始碼，但 Claude Code 實際讀取的是 `~/.claude/commands/`。
**改完 `skills/*.md` 後必須執行同步，客製化才會生效**：

```bash
python tools/sync_skills.py          # 同步
python tools/sync_skills.py --check  # 只檢查（回傳碼 1 表示未同步）
```

### 共用客製化規範

所有投研 skill 執行前，**必須先讀取並套用 `skills/customization.md`**。
該檔定義市場限定關鍵字、產出型態關鍵字、台股資料源與特有指標、明確結論格式。
各 skill 的 `.md` 若有與其衝突的舊規定，以 `skills/customization.md` 為準。

### 自然語言提問自動路由

使用者**不打任何斜線指令**、直接用自然語言提出投研問題時（例如「幫我看國巨最近怎麼樣，是不是可買」
「台股半導體有哪些值得研究」「我手上的騰訊還能抱嗎」），
一律**照 `skills/ask.md` 的流程處理**：解析意圖 → 路由 skill → 執行研究 → 回覆白話重點與明確結論。

判斷是否為投研提問的依據：問句涉及具體公司、行業、持股、財報、估值、買賣決策。
純技術問題、專案維護、日報等非投研提問，不套用此路由。

**路由要點**（完整規則見 `skills/ask.md`）：

| 問題型態 | 主 skill | 建議搭配 |
|---------|---------|---------|
| 個股「可不可買」 | `investment-checklist` | `news-pulse`、`quality-screen` |
| 個股「最近怎麼樣」 | `news-pulse` | 持有中加 `thesis-tracker` |
| 個股完整研究 | `investment-research` / `investment-team` | `management-deep-dive` |
| 個股財報解讀 | `earnings-review` | `earnings-team`（要發公眾號時） |
| 行業「有哪些值得買」 | `industry-funnel` | `industry-research` |
| 持股「該不該賣」 | `thesis-tracker` | `thesis-drift`、`news-pulse` |
| 組合整體檢視 | `portfolio-review` | — |

- 可路由到**不只一個 skill**，只要對回答問題有實質貢獻就納入
- 有依賴時照序執行（先 `news-pulse` 掌握近況，再 `investment-checklist` 下判斷）
- 動手前先用一兩句說明打算跑哪些 skill，**說完直接開始，不必等使用者同意**
- 能自行判斷的參數就自行判斷，只有判錯會導致整份研究白做時才發問

### 明確結論要求

問句涉及買賣決策時，**必須給出四檔明確結論**，不得模稜兩可：

- 買入決策：**強烈建議買入／可分批建倉／觀望等待／不建議買入**
- 持有決策：**加碼／持有／減碼／出清**

結論必附：**價位區間**（具體數字與幣別 + 估值方法）、**建議倉位**（百分比區間）、**反轉條件**（什麼情況下結論會改變）。

禁止「見仁見智」「依個人風險承受度決定」「建議諮詢專業人士」等把判斷推回給使用者的表述。
**沒有價位就沒有結論**——「好公司但太貴」要說清楚貴在哪、跌到多少才合理。

資料確實不足時（未上市、財報未出），應明說「資料不足以支撐買入判斷」並列出還缺哪些資料。
這是誠實，不是模稜兩可——**模稜兩可是資料夠卻不敢下結論**。

## 投研分析核心原则（最高优先级）

- **客观、客观、客观**——所有投研分析必须基于事实和数据，严禁主观臆断
- 严格区分"事实"与"观点"：事实用数据支撑，观点必须明确标注为"观点"或"推测"
- **不预设立场**：不预设看多或看空，先摆数据、再推逻辑、最后得结论。结论必须从数据中自然推出
- 禁止使用"我认为"、"我觉得"、"显然"等主观表述，改用"数据显示"、"证据表明"、"根据XX来源"
- **呈现正反两面**：每个核心判断都必须附带反面论据（"但另一方面..."），让读者自己权衡
- 对不确定的事情诚实说"不确定"或"数据不足"，不要用推测填充确定性
- 所有skill（investment-team、investment-research、earnings-review等）在执行时都必须遵守以上原则

**與「明確結論」要求的關係**：上述原則與客製化的明確結論要求**不衝突**。
「呈現正反兩面」「不預設立場」是**分析過程**的要求——證據要完整攤開，正反都要講；
「明確結論」是**決策輸出**的要求——權衡完正反兩面後敢選一邊站。
報告本文仍須完整呈現反面論據，結論段才收斂到明確判斷。
明確結論不是「只講對結論有利的證據」，而是「攤完所有證據後，敢說出自己傾向哪邊」。

## 語言規範（最高優先級，無例外）

**一律使用繁體中文輸出**，適用於所有情境：

- 投研報告（所有 skill 產出的內容）
- 一般對話回覆與解釋說明
- 執行指令前後的過程說明、工具輸出的轉述與摘要
- commit message 與 PR 描述

注意：本倉庫 fork 自簡體中文的上游專案，`skills/*.md`、工具的 print 輸出、既有 `reports/` 報告多為簡體。
引用或轉述這些內容時，**必須轉成繁體再呈現**，不可原封不動複製簡體原文，也不要被既有文件的語言帶走。

**「與既有風格保持一致」不構成破例理由。** 本倉庫既有的 commit 歷史全為簡體，
但新的 commit message 一律使用繁體，不得以 git log 一致性為由回退為簡體。

（既有的簡體報告與歷史 commit 保持原狀，不需回頭改寫；此規則適用於新產出的內容。）

## 報告風格

- 風格：直接、犀利、不說廢話
- 數據必須標註來源，關鍵數據至少 2 個來源交叉驗證
- 估計值必須註明「估計」
- 評分使用★符號（★1-5），不含半星
- 穿插巴菲特／蒙格／段永平／李錄的語錄點評

## GitHub 操作

- 本地克隆路徑：`d:\Claude\金融AI\AI Berkshire`
- 遠端倉庫：`https://github.com/t114368508-Andy/ai-berkshire.git`
- 上游倉庫（同步原作者更新用）：`https://github.com/xbtlin/ai-berkshire.git`
- 推送前先 `git pull --rebase origin main`（遠端經常有新提交）
- **commit message 一律使用繁體中文**，描述清楚改了什麼
- 不要推送中間過程檔案（如 data_collection.md），只推最終報告

## 常用命令

```bash
# 推送报告到GitHub
cd "d:/Claude/金融AI/AI Berkshire"
git add reports/xxx.md
git commit -m "添加xxx报告"
git pull --rebase origin main
git push origin main
```

## 注意事项

- 市值必须手算校验：股价 × 总股本，与报告市值对比
- 货币单位要明确（港币/人民币/美元/新台币），防止混淆
- PE/ROE等指标用 tools/financial_rigor.py 精确计算
- 台股数据用 tools/twstock_data.py（FinMind）获取，并按 skills/financial-data.md 台股章节交叉验证
- 报告写完后主动询问是否推送到GitHub

## 新電腦接手

- **新電腦接手**：Claude 的本機記憶不跨電腦（官方：auto memory 是 machine-local，https://code.claude.com/docs/en/memory）。2026-11-28 把這個專案的記憶匯出到 `docs/claude-memory.md`；新電腦上沒有對應記憶時，開工先讀它（內容與 CLAUDE.md 衝突時以 CLAUDE.md 為準）。
