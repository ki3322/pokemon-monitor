import os

# Telegram 設定
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

# 靜音時段（台北時間，[開始, 結束) 小時）：這段時間的通知照常送出，只是不響鈴。
# 用固定時差而不是機器時區：GitHub Actions 的機器跑在 UTC。
LOCAL_UTC_OFFSET_HOURS = 8
QUIET_HOURS_START = 0
QUIET_HOURS_END = 8

# RSSHub 實例 (用於 Twitter/X 監控)
# 必須用 or 而不是 os.environ.get 的預設值：GitHub Actions 在
# ${{ vars.RSSHUB_INSTANCE }} 未定義時仍會把環境變數設成「空字串」，
# 空字串不是 None，預設值永遠不會生效，網址就變成 /twitter/user/xxx 而無 scheme。
# 主要：Cloudflare Workers 上只含 Twitter 路由的精簡版 RSSHub（X 會擋 GitHub Actions
#       的 IP，但不擋 Workers；也不受 Mac 睡眠／關機影響）。
# 備援：本機 Mac 上的 RSSHub，經 Cloudflare Tunnel 對外。主要實例失敗時才會用到。
DEFAULT_RSSHUB_INSTANCE = "https://rsshub-twitter.liukit2006.workers.dev"
DEFAULT_RSSHUB_FALLBACK_INSTANCE = "https://rsshub.pokemonhubs.com"


def _instance_from_env(name: str, default: str) -> str:
    return (os.environ.get(name, "").strip() or default).rstrip("/")


RSSHUB_INSTANCE = _instance_from_env("RSSHUB_INSTANCE", DEFAULT_RSSHUB_INSTANCE)
RSSHUB_FALLBACK_INSTANCE = _instance_from_env(
    "RSSHUB_FALLBACK_INSTANCE", DEFAULT_RSSHUB_FALLBACK_INSTANCE
)
# 依序嘗試的實例；兩者相同時只留一個，失敗時才不會對同一台多等一輪重試。
RSSHUB_INSTANCES = tuple(dict.fromkeys((RSSHUB_INSTANCE, RSSHUB_FALLBACK_INSTANCE)))
# 自架 RSSHub 的 ACCESS_KEY（選填）。用來產生每個路由的 code 參數，金鑰本身不會出現在網址裡。
RSSHUB_ACCESS_KEY = os.environ.get("RSSHUB_ACCESS_KEY", "").strip()

# Notion 設定 (選填；未設定時自動略過 Notion 同步)
NOTION_TOKEN = os.environ.get("NOTION_TOKEN", "")
NOTION_DATABASE_ID = os.environ.get("NOTION_DATABASE_ID", "")

# 撰稿工作目錄 (存放來源摘要與草稿)
DRAFTS_DIR = os.path.join(os.path.dirname(__file__), "drafts")

# RSS 來源 (網站)
#   name      顯示名稱
#   url       feed 網址
#   group     選填，共用已讀記錄的群組（預設為 name）
#   translate 選填，是否翻譯標題（預設 True；已是繁中的來源請設 False）
RSS_SOURCES = [
    {
        "name": "Pokemon GO Hub",
        "url": "https://pokemongohub.net/feed/",
        "type": "website",
    },
]

# 網頁爬蟲來源 (無 RSS 的網站)
SCRAPE_SOURCES = [
    {
        "name": "Serebii.net",
        "url": "https://www.serebii.net/index2.shtml",
        "type": "website",
    },
    {
        "name": "Pokemon Information",
        "url": "https://pokemon-infomation.com/",
        "type": "website",
    },
    {
        "name": "PokeBeach",
        "url": "https://www.pokebeach.com/",
        "type": "website",
    },
    # 以下兩個標籤頁的文章大量重疊，共用 group 以免同一篇被通知兩次。
    # 內容本身已是繁體中文，不需要翻譯。
    {
        "name": "玩具人 寶可夢",
        "url": "https://www.toy-people.com/?tag=%E5%AF%B6%E5%8F%AF%E5%A4%A2",
        "type": "website",
        "group": "玩具人",
        "translate": False,
    },
    {
        "name": "玩具人 寶可夢中心",
        "url": "https://www.toy-people.com/?tag=%E5%AF%B6%E5%8F%AF%E5%A4%A2%E4%B8%AD%E5%BF%83",
        "type": "website",
        "group": "玩具人",
        "translate": False,
    },
]

# Twitter/X 帳號 (透過 RSSHub)
TWITTER_ACCOUNTS = [
    "PokemonGoApp",
    "Zabi_pokeka",
    "pokecamatomeru",
    "UniteVids",
    "pokerapidinfo",
    "pokepoke_GW",
    "pokemongoappko",
]

# 不同步到 Notion 的來源群組。
#
# 這裡列的來源「仍會發 Telegram 通知」，只是不進「Pokemon 新聞待撰稿」資料庫——
# 適合那些值得知道、但不會拿來寫成文章的來源。
#
# 群組 ID 的寫法：網站來源用 name（有設 group 就用 group），
# Twitter 帳號用 twitter_<帳號>。打錯字會在啟動時直接報錯，不會靜默失效。
NOTION_EXCLUDED_GROUPS = {
    "twitter_UniteVids",  # 以影片為主，不寫成文章
}

# 狀態檔案路徑
STATE_FILE = os.path.join(os.path.dirname(__file__), "state.json")

# 請求設定
REQUEST_TIMEOUT = 30
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
