# Pokemon Monitor

自動監控 Pokemon 相關網站和 Twitter 帳號，有新內容時透過 Telegram 發送通知。

## 監控目標

### 網站
- Pokemon GO Hub — https://pokemongohub.net/ (RSS)
- Serebii.net — https://www.serebii.net/ (爬蟲)
- Pokemon Information — https://pokemon-infomation.com/ (爬蟲)
- PokeBeach — https://www.pokebeach.com/ (爬蟲)
- 玩具人 寶可夢 / 寶可夢中心 — https://www.toy-people.com/ (爬蟲，兩個標籤共用去重群組)

### Twitter 帳號（透過 RSSHub）
- @PokemonGoApp
- @Zabi_pokeka
- @pokecamatomeru
- @UniteVids
- @pokerapidinfo
- @pokepoke_GW
- @pokemongoappko

## 設定步驟

### 1. 建立 Telegram Bot

1. 在 Telegram 中搜尋 @BotFather
2. 發送 `/newbot` 並依照指示建立機器人
3. 記下 Bot Token（格式：`123456789:ABC-DEF...`）
4. 與你的 Bot 開啟對話，發送任意訊息
5. 取得你的 Chat ID：
   - 訪問 `https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates`
   - 找到 `"chat":{"id":123456789}` 中的數字

### 2. 設定 GitHub Secrets

在你的 GitHub repository 中：

1. 前往 **Settings** → **Secrets and variables** → **Actions**
2. 點擊 **New repository secret**
3. 新增以下 secrets：
   - `TELEGRAM_BOT_TOKEN`: 你的 Bot Token
   - `TELEGRAM_CHAT_ID`: 你的 Chat ID

Twitter 監控用的 RSSHub 主要跑在 Cloudflare Workers、Mac 當備援（見 [Twitter 監控（Workers ＋ 本機備援）](#twitter-監控workers--本機備援)），
需要 secret `RSSHUB_ACCESS_KEY`，由該節的設定腳本自動寫入。

（選填）在同一頁的 **Variables** 分頁可設定 `RSSHUB_INSTANCE`（主要）與
`RSSHUB_FALLBACK_INSTANCE`（備援），改用其他 RSSHub 實例。

### Twitter 監控（Workers ＋ 本機備援）

X 會擋 GitHub Actions 機器的 IP（一律 403），所以 GitHub Actions 不能自己跑 RSSHub。
監控程式依序嘗試兩個 RSSHub 實例，第一個成功就不再問下一個：

1. **主要**：Cloudflare Workers 上只含 Twitter 路由的精簡版 RSSHub，
   `https://rsshub-twitter.liukit2006.workers.dev`。X 不擋 Workers 的 IP，也不受 Mac 睡眠影響。
2. **備援**：家裡 Mac 上的完整 RSSHub，經 Cloudflare Tunnel 以 `https://rsshub.pokemonhubs.com` 對外。

兩個都失敗時才算抓取失敗，達門檻會發 Telegram 警告。恢復後會補抓最近 48 小時內的推文
（每個帳號最多 20 則，見 `src/monitors/rss_monitor.py` 的 `TWITTER_MAX_AGE_HOURS`、
`TWITTER_MAX_ENTRIES`），所以中斷不超過 48 小時只是晚到、不會漏掉。

#### Workers（主要）

Workers 免費方案的程式上限是壓縮後 3 MB，完整 RSSHub 約 9.7 MB，所以用的是精簡分支：

| 項目 | 內容 |
| --- | --- |
| 原始碼 | `~/rsshub-worker`（`~/rsshub` 的 git worktree，分支 `twitter-only-worker`） |
| 精簡方式 | 只留 `lib/routes/twitter`；瀏覽器、全文擷取、JS 解析器、繁簡轉換改成空殼（`lib/utils/*.worker.ts`、`lib/shims/simplecc-wasm.ts`） |
| 部署設定 | `wrangler.twitter.toml`（Worker 名稱 `rsshub-twitter`，不綁 KV：免費方案每天只能寫 1,000 次） |
| 存取金鑰 | Worker secret `ACCESS_KEY`，與 Mac、GitHub 用同一把 |

設定或更換 Worker 的存取金鑰（從 Keychain 直接傳給 wrangler，不會顯示在畫面上）：

```bash
security find-generic-password -a "$USER" -s pokemon-monitor-rsshub-access-key -w | (cd ~/rsshub-worker && node_modules/.bin/wrangler secret put ACCESS_KEY -c wrangler.twitter.toml)
```

更新並重新部署（X 改版導致抓不到時）。官方新增的路由會在合併時一起進來，
要再刪掉，只留 `twitter`，否則程式會超過 3 MB：

```bash
cd ~/rsshub && git pull
```

```bash
cd ~/rsshub-worker && git merge master && find lib/routes -mindepth 1 -maxdepth 1 -type d ! -name twitter -exec git rm -rq {} + && git commit -m "chore: keep only the twitter route"
```

```bash
cd ~/rsshub-worker && pnpm install && pnpm worker-build && node_modules/.bin/wrangler deploy -c wrangler.twitter.toml
```

#### Mac（備援）

> **目前停用。** 兩個常駐服務已停止，plist 移到 `~/Library/LaunchAgents-disabled/`；
> GitHub repo 變數 `RSSHUB_FALLBACK_INSTANCE` 設成 Worker 的網址，所以監控只試 Worker 一次。
> 要恢復時：
>
> ```bash
> mv ~/Library/LaunchAgents-disabled/com.pokemon-monitor.{rsshub,tunnel}.plist ~/Library/LaunchAgents/
> launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.pokemon-monitor.rsshub.plist
> launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.pokemon-monitor.tunnel.plist
> gh variable delete RSSHUB_FALLBACK_INSTANCE
> ```

（選填）插電時不讓 Mac 自動睡眠，可讓備援更常在線（闔上蓋子仍會睡）：

```bash
sudo pmset -c sleep 0
```

組成：

| 元件 | 位置 |
| --- | --- |
| RSSHub 原始碼與建置 | `~/rsshub`（Node 版本見 `scripts/rsshub_launchd.sh` 的 `NODE_BIN`） |
| RSSHub 常駐服務 | `scripts/com.pokemon-monitor.rsshub.plist` → `scripts/rsshub_launchd.sh` |
| Tunnel 常駐服務 | `scripts/com.pokemon-monitor.tunnel.plist`，設定在 `~/.cloudflared/config.yml` |
| 存取金鑰 | Keychain `pokemon-monitor-rsshub-access-key` ＝ GitHub secret `RSSHUB_ACCESS_KEY` |
| X 的 auth_token Cookie（選填） | Keychain `pokemon-monitor-twitter-auth-token` |

RSSHub 只綁 127.0.0.1，且一定要帶存取金鑰：監控程式送的是 RSSHub 的 `code=md5(路徑+金鑰)`，
網址被記進日誌也不會洩漏金鑰本身。

重新設定憑證（會換一把新的存取金鑰，Mac 與 GitHub 一起換；之後記得用上面的指令同步到 Worker）：

```bash
scripts/setup_rsshub_keys.sh
launchctl kickstart -k gui/$(id -u)/com.pokemon-monitor.rsshub
```

更新 RSSHub（X 改版導致抓不到時）：

```bash
cd ~/rsshub && git pull && pnpm install && pnpm build
launchctl kickstart -k gui/$(id -u)/com.pokemon-monitor.rsshub
```

日誌在 `drafts/rsshub.log` 與 `drafts/tunnel-launchd.err.log`。

（選填）標題翻譯用 MyMemory（Google 會擋 GitHub Actions 的機器，只當備援）。匿名每日只有 5,000 字，新增 secret `MYMEMORY_EMAIL`（任一個你收得到信的 email）可提高到 50,000 字。

### 3. 啟用 GitHub Actions

1. 前往 repository 的 **Actions** 頁面
2. 啟用 workflows（如果需要的話）
3. 可以手動點擊 **Run workflow** 測試

## 本地執行

```bash
pip install -r requirements.txt

export TELEGRAM_BOT_TOKEN="your_token"
export TELEGRAM_CHAT_ID="your_chat_id"

python -m src.main
```

不設定 Telegram 環境變數時會以試跑模式執行：只印出結果，不發送通知也不寫入已讀記錄。

## 執行測試

```bash
pip install -r requirements-dev.txt
python -m pytest --cov
```

## Notion 撰稿流程（選填）

除了 Telegram 通知，新聞也可以同步進 Notion，讓你勾選要寫成文章的項目，寫完後一行指令回寫。

### 設定

1. 到 [My integrations](https://www.notion.so/my-integrations) 建立 integration，取得 token
2. 在 Notion 開一個頁面當容器，點右上 **...** → **Connections** → 加入該 integration
3. 建立資料庫：

```bash
export NOTION_TOKEN=secret_...
python scripts/setup_notion.py <該頁面的網址>
```

腳本會印出 `NOTION_DATABASE_ID`，把它連同 `NOTION_TOKEN` 加進 GitHub Secrets（監控用）與本機環境變數（撰稿用）。

未設定 Notion 時，監控會自動略過同步，不影響 Telegram 通知。

### 使用

1. 監控排程把新聞推進 Notion，狀態為「待處理」
2. 在 Notion 勾選 **寫成文章** 欄位
3. 在本機用 Claude Code 執行 `/write-articles`，它會：
   - `python -m src.cli pending` 抓出勾選項目與原文，產生 `drafts/*.brief.md`
   - 依 `pokemonhubscom-writer` 規範撰稿
   - `python -m src.cli publish <page_id> --file <稿件>` 回寫 Notion
4. 打開該 Notion 頁面，展開 **📋 WordPress HTML**，點複製鈕
5. 貼進 WordPress 的「程式碼編輯器」

也可以手動跑各步驟：

```bash
python -m src.cli list                                    # 列出勾選項目
python -m src.cli pending                                 # 抓原文、產生摘要檔
python -m src.cli publish <page_id> --file drafts/x.md    # 回寫 Notion
```

### 勾選後自動撰稿（選填）

不想每次手動觸發的話，用這支輪詢腳本。它用你現有的 Claude 訂閱（`claude -p`），
不需要 `ANTHROPIC_API_KEY`：

```bash
export NOTION_TOKEN=ntn_...
export NOTION_DATABASE_ID=...
scripts/watch_articles.sh
```

預設每 10 分鐘檢查一次，`INTERVAL=300` 可改。`--once` 只跑一輪，適合掛 cron：

```bash
*/15 * * * * cd /path/to/pokemon-monitor && INTERVAL=0 scripts/watch_articles.sh --once
```

#### 掛成 LaunchAgent（macOS 建議做法）

cron 在機器睡眠時錯過的排程不會補跑，LaunchAgent 的 `StartInterval` 會。
憑證放 Keychain，plist 裡不留任何秘密。

**1. 把憑證存進 Keychain**（`-w` 不帶值會提示輸入，不會回顯、也不會進 shell history）：

```bash
security add-generic-password -a "$USER" -s pokemon-monitor-notion-token -w
security add-generic-password -a "$USER" -s pokemon-monitor-notion-database -w
```

第一個貼 `NOTION_TOKEN`（`ntn_...`），第二個貼 `NOTION_DATABASE_ID`。

**2. 安裝並啟動**：

```bash
cp scripts/com.pokemon-monitor.watch-articles.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.pokemon-monitor.watch-articles.plist
```

載入時會立刻跑一輪，之後每 15 分鐘一次。改頻率就編輯 plist 的 `StartInterval`
（秒），然後 `launchctl unload` 再 `load` 一次。

**檢查是否正常**：

```bash
launchctl list | grep pokemon-monitor     # 有列出即已載入
tail -f drafts/watch.log                  # 撰稿日誌
cat drafts/launchd.err.log                # 腳本起不來時的錯誤
```

**停用**：

```bash
launchctl unload ~/Library/LaunchAgents/com.pokemon-monitor.watch-articles.plist
```

plist 裡的路徑是絕對路徑（launchd 的要求）。專案搬家後要同步修改 plist 的
`ProgramArguments`、`WorkingDirectory` 與兩個 log 路徑。`scripts/watch_once_launchd.sh`
裡的 `PYTHON_BIN` 也要指向裝有 `requirements.txt` 的直譯器。

**寫好的稿子狀態停在「撰寫中」**，不會自動標成已完成 —— 自動撰稿最大的風險是事實錯誤
（來源網站本身就可能寫錯），一定要有人看過。審完再手動改成「已完成」。

需要注意的三件事：

- **電腦要開著**，關機就不會寫。要完全不管機器，得改走 API 方案
- 腳本用檔案鎖擋住重複執行，撰稿途中不會被第二個實例插隊
- 日誌在 `drafts/watch.log`

#### 狀態怎麼流動

| 狀態 | 意義 | 會被自動撰稿撿走嗎 |
|---|---|---|
| 待處理 | 監控剛寫入，還沒動過 | **會**（且已勾選時） |
| 撰寫中 | 稿子寫好了，等你審 | 不會 |
| 已完成 | 審過，可以上稿 | 不會 |
| 略過 | 不會用，可用 `notion-cleanup` 清掉（見下） | 不會 |

`pending_filter` 的條件是「狀態**等於**待處理」而不是「不等於已完成」。這點很關鍵：
若寫成「不等於已完成」，自動撰稿標成「撰寫中」的稿子下一輪仍然符合，會被無限重寫。

要重寫某一篇，把狀態改回「待處理」即可。

這個設計有個代價：**狀態一旦離開「待處理」，再怎麼勾都不會被撿走**。
為了不讓它無聲卡住，`python -m src.cli list` 會把這類項目一併列出：

```
目前沒有勾選待寫的項目。

⚠️  有 2 筆已勾選但不會被撿走（撰稿只處理狀態為「待處理」的項目）：

  [撰寫中] 某篇稿子
  [已完成] 另一篇

  要讓它們重新排隊，把狀態改回「待處理」即可。
```

### 資料庫欄位

| 欄位 | 型別 | 說明 |
|---|---|---|
| 標題 | title | 新聞標題；發布後會換成定稿標題 |
| 原始標題 | rich_text | 監控抓到的原文標題，發布時不會被覆寫 |
| 連結 | url | 來源原文網址 |
| 來源 | rich_text | Serebii.net / PokeBeach / @PokemonGoApp… |
| 類型 | select | 文章 / 推文 |
| 發現時間 | date | 監控抓到的時間 |
| 新鮮度 | formula | 由發現時間換算：🔥 今天 / 🟡 3 天內 / ⚪ 一週內 / 🕓 較舊 |
| **寫成文章** | checkbox | **← 你勾這個** |
| 狀態 | select | 待處理 / 撰寫中 / 已完成 / 略過 |
| 上稿 | formula | WordPress 欄位有值就是 ✅ 已上稿，否則 ⬜ 未上稿 |
| 項目ID | rich_text | 對應監控的去重 ID |
| WordPress | url | 上稿後回填 |

「狀態＝已完成」只代表稿子寫完；有沒有真的貼上 WordPress 看「上稿」欄，它由 WordPress 網址自動推導，不必再手動維護第二個狀態。

### 升級既有資料庫

欄位定義變更後，用這個指令把既有資料庫補齊（**只補不改**，可重複執行）：

```bash
python -m src.cli notion-upgrade --backfill
```

`--backfill` 會把既有項目空白的「原始標題」用目前的標題補上。注意已經發布過的項目，
標題早就被換成定稿標題了，補進去的會是定稿標題而不是真正的原文標題——這是無法還原的。

> **為什麼不用 Notion 的「Export → HTML」？** Notion API 沒有匯出端點，那是純 UI 功能；而且它匯出的 HTML 夾帶大量 Notion 自己的 class 與 `<div>` 包裝，貼進 WordPress 還要再清一次。這裡改由程式直接產生乾淨的語意化 HTML（只有 `<h2>` / `<p>` / `<ul>` / `<a>`，沒有 class、沒有 inline style），樣式完全交給你的佈景主題。

## 狀態儀表板

把目前的監控狀態渲染成一頁自足的 HTML（無外部資源，直接用瀏覽器開）：

```bash
python -m src.cli dashboard
```

預設輸出到 `drafts/dashboard.html`，可用 `--output` 換路徑。內容包含：

- **流程漏斗**：監控來源 → Telegram → Notion → 撰寫中 → 已成稿
- **待撰稿佇列**：已勾選「寫成文章」**且狀態為「待處理」**的項目（與實際撿取規則一致，
  不受「最近 30 則」限制）。已勾選但狀態不是待處理的會另外以警告列出，不會無聲消失
- **最近新聞**：Notion 資料庫最近 30 則（新鮮度、來源、狀態、可點連結），附各狀態統計
- **各來源群組**：記錄筆數、是否已初始化、是否已達 100 筆上限
- **撰稿進度**：`drafts/` 目錄裡每份稿件的狀態

佇列與最近新聞需要 `NOTION_TOKEN` 與 `NOTION_DATABASE_ID`（產生時即時查詢 Notion）。
未設定時這兩區會顯示設定指引；查詢失敗則明確標示失敗（儀表板其餘部分照常產生），
兩種情況的訊息不同，看訊息就知道要修什麼。網頁版的新鮮度按日曆日計算，
所以「🔥 今天」不含昨天（Notion 的公式欄位是以 24 小時計）。

狀態檔還是舊格式時（`STATE_VERSION` 不符），儀表板會直接標示「下一輪重新初始化」，
而不是顯示一組其實不會被採用的數字。

### 寫進 Notion

```bash
python -m src.cli dashboard --notion <父頁面網址或 ID>
```

會在該頁底下建立（或更新）一個名為 **📊 監控儀表板** 的子頁。重複執行是更新同一頁，
不會一直長出新頁；清除舊內容失敗時會直接中止，避免疊出兩份。

需要 `NOTION_TOKEN`，而且那個父頁面要先分享給 integration
（該頁右上「⋯」→ Connections）。

Notion 沒有自訂 CSS，能遷移的只有色塊、標題階層與分欄：黃底標註為主、橘／粉作強調、
數字用 `heading_1` 撐大、進度用 `████░░░░░░` 字元量表。膠囊形狀、傾斜與浮動圖形無法遷移，
也刻意不用圖片假造。

視覺套用 [Antoniouve 設計系統](https://opendesign.cc/packs/antoniouve/)（OpenDesign design-pack/v1）。
所有 token 集中在 `src/dashboard/theme.py`，只搬設計語言，未使用該站的品牌資產或文案。

## 專案結構

```
pokemon-monitor/
├── .github/workflows/monitor.yml  # GitHub Actions 設定
├── src/
│   ├── main.py                    # 主程式與監控流程
│   ├── models.py                  # 共用資料模型與項目 ID
│   ├── state.py                   # 投遞記錄（多目的地、原子寫入）
│   ├── sinks.py                   # 投遞目的地（Telegram / Notion）
│   ├── notifier.py                # Telegram 通知
│   ├── translator.py              # 標題翻譯
│   ├── http_client.py             # 帶重試的 HTTP 取得
│   ├── cli.py                     # 撰稿流程指令列
│   ├── monitors/
│   │   ├── rss_monitor.py         # RSS 與 Twitter 監控
│   │   └── web_scraper.py         # 網頁爬蟲
│   ├── article/
│   │   ├── markdown.py            # Markdown → 中介結構
│   │   ├── html.py                # 中介結構 → WordPress HTML
│   │   ├── extractor.py           # 來源原文抽取
│   │   └── brief.py               # 撰稿摘要檔
│   ├── dashboard/
│   │   ├── theme.py               # Antoniouve 設計 token
│   │   ├── css.py                 # 由 token 產生的樣式表
│   │   ├── stats.py               # 統計計算（純函式）
│   │   ├── collect.py             # 讀狀態檔與草稿目錄
│   │   └── render.py              # 儀表板 HTML
│   └── notion/
│       ├── client.py              # Notion API 用戶端
│       ├── ids.py                 # 頁面 ID / 網址解析
│       ├── schema.py              # 資料庫欄位定義
│       ├── blocks.py              # 中介結構 → Notion 區塊
│       ├── sync.py                # 監控 → Notion
│       ├── reader.py              # 讀取勾選項目
│       ├── upgrade.py             # 既有資料庫的欄位升級
│       ├── cleanup.py             # 清掉不需要的項目
│       ├── dashboard.py           # 儀表板 → Notion 頁面
│       └── writer.py              # 文章 → Notion 頁面
├── scripts/
│   ├── setup_notion.py            # 一次性建立 Notion 資料庫
│   ├── watch_articles.sh          # 勾選後自動撰稿的輪詢腳本
│   ├── watch_once_launchd.sh      # 撰稿排程的 launchd 進入點
│   ├── cleanup_once_launchd.sh    # 清理排程的 launchd 進入點
│   ├── rsshub_launchd.sh          # 本機 RSSHub 的 launchd 進入點
│   ├── setup_rsshub_keys.sh       # 設定 RSSHub 存取金鑰與 X Cookie
│   └── *.plist                    # LaunchAgent 範本
├── .claude/skills/write-articles/ # Claude Code 撰稿流程
├── tests/                         # 測試與 HTML fixtures
├── config.py                      # 設定檔
├── state.json                     # 已讀記錄
└── requirements.txt               # Python 依賴
```

## 自訂監控目標

編輯 `config.py`：

- `RSS_SOURCES`: RSS feed 來源
- `SCRAPE_SOURCES`: 需要爬蟲的網站
- `TWITTER_ACCOUNTS`: Twitter 帳號列表

每個來源支援的欄位：

| 欄位 | 必填 | 說明 |
|---|---|---|
| `name` | 是 | 顯示在通知中的名稱 |
| `url` | 是 | 來源網址 |
| `group` | 否 | 共用已讀記錄的群組，用於避免同一篇文章在多個標籤頁重複通知（預設為 `name`） |
| `translate` | 否 | 是否翻譯標題（預設 `True`；已是繁體中文的來源請設為 `False`） |

### 讓某個來源不進 Notion

有些來源值得知道，但不會拿來寫成文章（例如以影片為主的帳號）。把它的群組 ID
加進 `config.py` 的 `NOTION_EXCLUDED_GROUPS`，它就只發 Telegram、不進
「Pokemon 新聞待撰稿」資料庫：

```python
NOTION_EXCLUDED_GROUPS = {
    "twitter_UniteVids",  # 以影片為主，不寫成文章
}
```

群組 ID 的寫法：網站來源用 `name`（有設 `group` 就用 `group`），Twitter 帳號用
`twitter_<帳號>`。拼錯會在啟動時直接報錯並列出所有可用的群組，不會靜默失效。

被排除的來源**不會在 Notion 留下投遞記錄**。之後若把它從清單移除，它會像新來源
一樣先初始化一輪（只記錄、不投遞），不會一次湧出整批舊內容。

排除設定只擋新的，設定之前已經同步進去的舊項目要用 `notion-cleanup` 清（見下）。

### 清掉不需要的項目

```bash
python -m src.cli notion-cleanup                          # 預覽：列出「略過」的項目
python -m src.cli notion-cleanup --excluded               # 預覽：只列排除來源的項目
python -m src.cli notion-cleanup --status 略過 --excluded  # 預覽：兩者都列
python -m src.cli notion-cleanup --excluded --yes         # 真的清掉
```

**預設只是預覽**，不加 `--yes` 不會變更任何東西。清理是把頁面移到 Notion 的垃圾桶
（左下角「更多」→ Trash），**30 天內都能還原**，不是真的抹掉。

| 參數 | 作用 |
|---|---|
| `--status` | 清掉這個狀態的項目（**只有在沒給 `--stale`／`--excluded` 時**預設「略過」；給空字串 `--status ""` 則不依狀態篩選） |
| `--stale N` | 清掉超過 N 天還沒勾選「寫成文章」的項目（**至少 1**；0 或負數會被拒絕，那種截止時間會匹配所有待處理項目） |
| `--excluded` | 清掉 `NOTION_EXCLUDED_GROUPS` 來源的項目（已勾選、撰寫中、已完成的不清，見下） |
| `--yes` | 真的執行 |

條件之間是**聯集**：任一符合就會被清掉。「略過」只在什麼都沒指定時才是預設，
所以 `--stale 2 --yes` 不會順手把略過的項目一起清掉；要一起清請明講 `--status 略過`。

#### `--excluded` 的護欄

排除設定的意思是「以後不要再送進來」，不是「把做過的也丟掉」。排除來源的項目
只有在**沒勾選**、而且狀態**不是撰寫中／已完成**時才會被清。

#### `--stale` 的三道護欄

「沒勾選」不等於「可以刪」，所以 `--stale` 同時要求三個條件，缺一不可：

1. **沒勾選**「寫成文章」—— 勾了就是要寫，再舊都不刪。
2. **狀態仍是「待處理」**—— 撰寫中／已完成代表已經投入過人力，
   就算事後被取消勾選，也不該把稿子連頁面一起刪掉。
3. **發現時間超過 N 天** —— 才有機會被你看到。

### 自動清理

每天固定清掉沒人要的新聞。憑證與 [自動撰稿的 LaunchAgent](#掛成-launchagent-macos-建議做法)
共用同兩個 Keychain 項目，所以那邊設定過就不必再設一次。

```bash
cp scripts/com.pokemon-monitor.cleanup.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.pokemon-monitor.cleanup.plist
```

每天 09:30 執行，清掉**超過 2 天未勾選**的、以及**排除來源**的項目（兩者都有
[護欄](#--stale-的三道護欄)，已勾選、撰寫中、已完成的不會被清）。天數改
`scripts/cleanup_once_launchd.sh` 的 `STALE_DAYS`，時間改 plist 的
`StartCalendarInterval`，改完 `launchctl unload` 再 `load` 一次。

開機或喚醒後網路常常還沒好，所以**連不上 Notion 時會自動重試**：預設最多試 3 次、
每次間隔 120 秒，可用環境變數 `CLEANUP_ATTEMPTS`、`RETRY_WAIT_SECONDS` 調整。
只有連線類失敗（`notion-cleanup` 結束碼 75）會重試，其他錯誤直接結束。

刻意不設 `RunAtLoad`：清理是破壞性的，不該因為登入或重載排程就立刻跑一次。
排程也不碰「略過」的項目 —— 那是人工判斷的結果，何時清由你決定。

**先確認會清到什麼**（不會變更任何東西）：

```bash
scripts/cleanup_once_launchd.sh --dry-run && cat drafts/cleanup.log
```

日誌在 `drafts/cleanup.log`。停用：

```bash
launchctl unload ~/Library/LaunchAgents/com.pokemon-monitor.cleanup.plist
```

新增爬蟲來源時，必須同時在 `src/monitors/web_scraper.py` 的 `SCRAPERS` 中註冊對應的網域與函式，否則程式會在啟動時直接報錯。

## 運作方式

- **去重**：每則內容的 ID 由「連結（或 RSS guid）」雜湊而成，**不包含標題**。因為 Serebii 的當日彙整標題會整天累加、Pokemon Information 的標題含最後更新日期，把標題納入雜湊會讓同一篇文章被反覆通知。
- **初次初始化**：新來源（或狀態檔重置後）的第一輪只記錄現況、不發送通知，避免一次湧出整頁內容。
- **失敗重試**：只有成功送出的通知才會標記為已讀，發送失敗的項目會在下一輪重試。
- **監控失效告警**：超過半數的 Twitter 帳號或網頁來源抓取失敗時會發出警告，並有 12 小時冷卻避免重複轟炸。
- **投遞全斷就變紅**：某個目的地（Telegram 或 Notion）在一輪裡有嘗試投遞卻一則都沒成功——通常是 token 失效或權限被撤——該次 GitHub Actions 會顯示失敗。狀態檔照常推送，已送到另一個目的地的項目不會重複送。
- **翻譯全斷也變紅**：一輪裡至少 2 則標題要翻譯、卻一則都沒翻成功（翻譯服務擋了 GitHub 的機器，或 MyMemory 當日額度用完），該次也會顯示失敗。貼文仍以原文照常送出，不會漏。
- **深夜靜音**：台北時間 00:00–08:00 的通知照常送出，只是不響鈴（`config.py` 的 `QUIET_HOURS_START`／`QUIET_HOURS_END`）。
- **排程時間**：每小時的 17 分與 47 分執行，刻意避開整點與半點。GitHub 的排程是盡力而為，尖峰時段的排程常被延後或丟掉。

## 注意事項

- Twitter 監控透過 RSSHub（Workers 為主、Mac 備援）；X 改版或開始擋 Cloudflare 的 IP 時需要更新或調整
- 網頁爬蟲可能因網站改版而需要調整；大量來源同時失敗時會收到 Telegram 警告
- 公開 repo 使用 GitHub 標準 runner 不計分鐘數；改成私人 repo 的話，免費帳號每月有 2000 分鐘限制，每 30 分鐘一次約會用掉 1500 分鐘
- `state.json` 的格式版本變更時（`src/state.py` 的 `STATE_VERSION`）會捨棄舊記錄並重新初始化一次
