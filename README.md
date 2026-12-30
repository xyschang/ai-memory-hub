# AI Memory Hub Studio 2.9｜任務接續版（完整版）

多 AI 共用同一套本機記憶與任務狀態的桌面工作室：六位預設角色在場景中顯示任務狀態，
任務交辦會檢索專案、撰寫草稿、核對引文並送人工審核；桌面、手機即時頁與瀏覽器
擴充功能共用同一份任務清單與記憶資料庫（SQLite）。

> 另有**示範版**（`ai-memory-hub-demo`）：精簡網頁展示，只有記憶新增/搜尋/刪除、
> 任務進度、審核核准/駁回。**本完整版才是正版 2.9 全部功能**，兩版分開打包、
> 不要混用資料。

## 📸 畫面截圖

![工作室主畫面](screenshots/studio-main.svg)

工作室主畫面：六位角色在場景中顯示任務狀態，右欄是 AI 任務監控與對話輸入。

![瀏覽器擴充連接 Codex](screenshots/connect-codex.svg)

瀏覽器擴充連接 Codex：在本機顯示 Codex 已開啟的聊天室標題與生成狀態，點「連接 Codex」開始監控。

![任務頁 Codex 分頁](screenshots/tasks-codex.svg)

任務頁監控 Codex 分頁狀態：列出已連接分頁與其狀態（截圖當下顯示「狀態未確認」，以實際連線結果為準）。

## 啟動

Windows PowerShell（已在資料夾內可跳過 cd）：

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

也可以直接雙擊 `啟動_app.bat`。建議 Python 3.10 以上；
Pillow 為必備（照片縮放/透明 PNG/WEBP/GIF），opencv-python 為選裝（影片播放，
沒裝會顯示提示不會崩潰）。

macOS / Linux（桌面 Tkinter，手機/擴充功能流程以 Windows 為主）：

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python app.py
```

## 📖 如何使用

1. **問 AI**：首頁右欄輸入一般問題，點「問 AI」或 Ctrl+Enter，模型直接回答；
   點回覆泡泡看全文。桌面保留最近 10 則問答（記憶體，重啟清除）。
2. **專案交辦**：需要擷取專案資料、儲存紀錄或交付審核時選「專案交辦」；
   工作台檢索專案 → 撰寫草稿 → 核對引文 → 儲存 Markdown → 人工審核。
   首頁場景上方顯示目前專案的下一步，點開看全部待辦；任務缺來源可
   「加入參考檔」「改選資料夾」或「重新搜尋」，沿用同一任務編號接續。
3. **人工審核**：右欄「審核 → 開啟人工審核」看草稿與引文，批准/拒絕/退回；
   退回後可「依退回理由修訂」再送審。批准文件在「任務紀錄」取件
   （`客戶說明-已批准-vN.md`）。
4. **模型與成員**：「工作室選單 → 模型與專案設定」設定經理與每位成員的
   供應者/模型（Ollama 本機、OpenAI、Claude、Gemini、Grok、ChatGPT Agent）；
   點成員 → 配置成員可改名、換 AI、指派撰寫/核對職責、切換外觀。
5. **手機即時頁**：「小工具 → 手機即時畫面」同 Wi-Fi 用 TLS 憑證 + 配對碼，
   或 Tailscale 私人 HTTPS；配對預設唯讀摘要+交辦，人工審核需桌面另外勾選授權。
6. **瀏覽器連線**：「小工具 → 瀏覽器連線 → 安裝」註冊連接器，Chrome/Edge
   從 `browser_extension/` 載入擴充功能，重新整理聊天室後點「重新連接」。
7. 雙擊 `軟體介紹.html` 看圖示、實際介面與連線步驟；詳細說明見
   `Agent操作說明.txt`、`監看與手機說明.txt` 與原版 `README.txt`。

## 🔑 金鑰（BYOK，自備金鑰）

**本程式沒有內建任何 API Key。** 要用雲端模型，請自備金鑰，二選一：

- 環境變數：`OPENAI_API_KEY`、`ANTHROPIC_API_KEY`、`GEMINI_API_KEY`、`XAI_API_KEY`
- 或在桌面「模型與專案設定」貼上（**僅本次啟動使用，不寫入設定檔**）

金鑰只在本機用來呼叫對應供應者；雲端派工會把該階段需要的對話/檢索片段/草稿
送到該供應者並依其帳戶計費。共用電腦請勿把金鑰存進環境變數，用完關閉程式。
本機 Ollama（127.0.0.1:11434）不需要金鑰。

## 主要功能（2.9 正版）

- 六位預設角色（阿澪、小紫、小凜、零、小奈、兔兒）場景工作室：客廳/辦公室切換、
  六種任務狀態（待機/執行中/已完成/待審核/錯誤/排隊中）、步態與交流預覽、
  人物圖鑑、狀態浮動訊息自訂
- 任務接續：下一步提示、全部待辦、缺來源補檔/改資料夾/重搜、退回修訂流程
- 多模型派工：經理 + 撰寫/核對分工，Ollama/OpenAI/Claude/Gemini/Grok/ChatGPT Agent，
  AI 測試按鈕看指定模型實際短答
- 共享記憶 SQLite：任務/審核結果寫入共用記憶，資料庫受限提示與重試，
  `memory_backup.py` 備份/還原（完整性檢查、拒絕覆蓋）
- 人工審核：草稿+引文檢視、批准/拒絕/退回、修訂版次與裁定紀錄、批准文件取件
- 任務監看：Studio Agent 與瀏覽器服務共用近 24 小時最多 50 筆清單
- 手機即時頁（2.9）：配對碼、讀取/交辦/審核分級授權、問 AI、版本提示退回/批准、
  下載已批准文件；另附 2.5 手機獨立安裝版（`mobile_install/`）
- 瀏覽器擴充功能 2.1（`browser_extension/`）：聊天室唯讀監看、Codex 工作聊天室追蹤
- 小工具：天氣、素材圖庫、專案記憶、手機連線；待機 AI 角色自主對話（可開關）

## 資料與安全邊界

- 個人設定、記憶、任務在執行後產生的 `work/` 與 `hub_memory.sqlite3`，
  **不進 git**（見 `.gitignore`）；本 repo 只含程式、內建素材與範例專案
- 手機 TLS 憑證與 PEM 私鑰由使用者自備，**不要放入 repo 或候選包**
- 同一資料夾只允許開一個桌面程式（workspace lock）

## 測試

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```
