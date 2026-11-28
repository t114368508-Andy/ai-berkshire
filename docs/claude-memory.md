# Claude 記憶匯出（ai-berkshire）

這份是 Claude Code 在原開發電腦上記下的「本機記憶」（`~/.claude/projects/<專案路徑>/memory/`）的匯出。官方文件寫明 auto memory 只存在那台電腦、不會同步到其他電腦（https://code.claude.com/docs/en/memory），所以換電腦時靠這份接續。

- 匯出時間：2026-11-28（之後新增的記憶不會自動寫進來；要更新就請 Claude「重新匯出記憶到 docs/claude-memory.md」）。
- 讀法：每一條是一個使用者偏好、回饋或專案事實；`[[名稱]]` 指同一份裡的另一條。與 `CLAUDE.md` 衝突時以 `CLAUDE.md` 為準。
- 共 3 條。
- 另有 2 條含個人姓名的記憶（給指導教授的工作日報格式、教授對產出的要求）沒有匯出：這個 repo 是公開 fork，不放個資；需要時從原電腦 `~/.claude/projects/d--Claude---AI-AI-Berkshire/memory/` 複製。

## vscode-extension-file-links-broken

> Claude Code 的 VS Code extension 聊天面板中，markdown 檔案連結是已知的失效 bug，不要嘗試用改連結語法（URL 編碼、補 workspace 前綴等）來修

在 Claude Code 的 VS Code native extension 聊天面板中，回覆裡用 markdown 語法產生的檔案連結
（例如 `[report.md](reports/xxx/report.md)`）會顯示成藍色、看起來可點擊的樣式，但點擊後經常完全沒有
任何反應——不會開檔、不會跳轉、也不會在檔案總管中定位。這是 Anthropic 已在 GitHub 上被多次回報、
仍未修復的已知限制，不是連結路徑寫錯、編碼問題、或 workspace root 判斷錯誤導致的。

實測發現：即使把路徑改成 URL 編碼（處理非 ASCII 字元）、或補上正確的 workspace 根目錄前綴，
連結依然沒有反應，因為根本問題出在 extension 的連結處理機制本身，而不是連結內容。
GitHub 上對應的 issue 包括：非 ASCII（中日韓）路徑不可點擊的 #51489、#25426、#51048，
以及更廣泛的「連結有樣式但點擊無效」問題 #51015、#57100、#72889、#10846。其中 #57100
明確標記為「regression」（回歸性 bug，先前版本能正常運作，後續更新才壞掉），使用者也
反映他印象中之前是可以點的、是最近才失效，與此吻合——因此這不是使用者環境設定的問題，
也不是一直以來就沒有的功能，而是曾經正常、被後續更新破壞的既有功能。

因此，之後在這個 VS Code extension 環境中提供檔案位置時，不要浪費來回猜測連結語法
（例如反覆嘗試不同的 URL 編碼、補路徑前綴），應該直接：
1. 附上檔案的完整絕對路徑純文字，讓使用者可以複製貼到檔案總管或 VS Code 開啟對話框；
2. 提示使用者可用 `Ctrl+P` 快速開啟並貼檔名關鍵字。
若使用者想讓 Anthropic 知道，可引導至 https://github.com/anthropics/claude-code/issues
回報或在既有 issue 下留言。

## report-output-location

> AI Berkshire 專案中，使用者自己產出的報告一律存入 reports/andy1/，與上游原作者的報告區隔

# 本人產出的報告存放於 reports/andy1/

AI Berkshire 專案 fork 自上游的 `xbtlin/ai-berkshire`，因此 `reports/` 根目錄下
混雜著上游原作者累積的大量既有報告（騰訊、拼多多、泡泡瑪特、茅台等數十份）。

使用者要求把**自己用 skill 產出的報告**與**上游原作者的報告**分開，
因此所有由使用者產出的投研報告一律存入 `reports/andy1/`，
資料夾名稱取自使用者的 git 帳號名 `andy1`，與 commit 作者一致。

## 重要原則

**上游原作者的報告維持原樣，不動、不改寫、不搬移。** 使用者明確交代過這點。
只搬移自己產出的報告，判斷依據是 git log 的作者為 andy1，或檔案為近期新產出且未提交。

## 適用範圍是「所有 skill 的所有產出」，沒有例外

使用者重申過：**只要是他用任何 skill 產出的報告，現在與之後一律放 `reports/andy1/` 底下。**

這條規則涵蓋 skill 文件中指定放在 `reports/` 根目錄的產出型態，
例如 `portfolio-review` 的 `portfolio-latest.md`、`industry-funnel` 的行業漏斗報告、
`industry-research` 的行業報告。**skill 文件寫「放根目錄」時，實際位置仍是 `reports/andy1/` 之下**
（行業報告即 `reports/andy1/{行業名}-funnel-{YYYYMMDD}.md`，組合報告即
`reports/andy1/portfolio-latest.md`），因為區隔上游報告的需求優先於 skill 原本的路徑規定。

曾經因為 `portfolio-review` 的 skill 文件寫明「`reports/portfolio-latest.md`（根目錄，持續更新）」
而把組合報告寫到根目錄，被使用者糾正。**skill 文件的路徑規定不構成放在根目錄的理由。**

## 例外

`reports/日報/` 為給指導教授的工作日報存放區，性質屬工作記錄而非投研報告，
維持在 `reports/` 下不搬入 `andy1/`。這是使用者在被詢問時選擇的做法。

## 已落地的做法

這條規則已寫入專案 `CLAUDE.md` 的報告目錄結構章節開頭，
標註為最高優先級，並說明既有命名規範表格中的 `reports/` 路徑
實際應理解為 `reports/andy1/`。

## traditional-chinese-output

> 使用者要求所有輸出一律使用繁體中文，包含報告、一般回覆、執行過程說明與 commit message

# 一律使用繁體中文輸出

使用者（台灣，Windows 主控台為 cp950 繁中編碼）明確要求：**無論是研究報告、一般對話回覆，甚至跑程式時的過程說明，通通使用繁體中文。**

這條規則適用於所有情境，沒有例外：

- 投研報告（investment-team、earnings-review 等 skill 產出的內容）
- 日常對話回覆與解釋
- 執行指令前後的進度說明、工具輸出的轉述與摘要
- **commit message 與 PR 描述**

## commit message 也要繁體

這一點使用者特別交代過一次。起初我在 AI Berkshire 專案提交時，理由是「該倉庫既有的 88 個 commit 全為簡體，突然改繁體會讓 git log 不一致」而沿用簡體，使用者隨即回覆「commit message 之後也繁體」。

**教訓：與既有倉庫風格保持一致，不足以構成違反使用者語言偏好的理由。** 使用者的偏好優先於倉庫慣例。日後即使面對整個 git 歷史都是簡體或英文的專案，新的 commit message 仍一律使用繁體中文，不要再自行以「一致性」為由回退。

## 為什麼重要

AI Berkshire 這個專案 fork 自簡體中文的上游倉庫（xbtlin/ai-berkshire），倉庫內的 `CLAUDE.md`、`skills/*.md` 與工具的 print 輸出全是簡體中文，因此預設行為很容易順著原文寫成簡體。必須主動轉為繁體，不能被既有文件或既有歷史的語言帶走。

同理，引用或轉述工具輸出、原始報告內容時，也要轉成繁體再呈現，而不是原封不動複製簡體原文。

## 已落地的做法

這條偏好已寫入專案的 `CLAUDE.md`（語言規範章節）。但專案文件只涵蓋這個倉庫，記憶檔才是跨 session、跨專案都生效的保障，兩者都要維持。
