#!/usr/bin/env bash
#
# launchd 專用的進入點，在本機常駐跑 RSSHub（Twitter/X 監控用）。
#
# 為什麼不在 GitHub Actions 裡跑：X 會擋 Actions 機器的 IP（一律 403），
# 從家裡網路連就正常。GitHub Actions 透過 Cloudflare Tunnel
# （com.pokemon-monitor.tunnel.plist）連到這台 RSSHub。
#
# 對外公開，所以一定要有 ACCESS_KEY：沒有就拒絕啟動。
# 憑證都放 Keychain，plist 裡不留秘密：
#   - pokemon-monitor-rsshub-access-key  必填，與 GitHub secret RSSHUB_ACCESS_KEY 相同
#   - pokemon-monitor-twitter-auth-token 選填，x.com 的 auth_token Cookie；
#                                         沒有時以未登入身分讀取
#
# 手動測試：
#   scripts/rsshub_launchd.sh   # 前景執行，Ctrl-C 結束
#
set -uo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

KEYCHAIN_ACCESS_KEY_SERVICE="${KEYCHAIN_ACCESS_KEY_SERVICE:-pokemon-monitor-rsshub-access-key}"
KEYCHAIN_TWITTER_SERVICE="${KEYCHAIN_TWITTER_SERVICE:-pokemon-monitor-twitter-auth-token}"

# RSSHub 原始碼與它要求的 Node 版本（package.json 的 engines）。升級時改這裡。
RSSHUB_DIR="${RSSHUB_DIR:-$HOME/rsshub}"
NODE_BIN="${NODE_BIN:-$HOME/.nvm/versions/node/v26.15.1/bin/node}"
RSSHUB_PORT="${RSSHUB_PORT:-1200}"

LOG_FILE="${LOG_FILE:-$PROJECT_DIR/drafts/rsshub.log}"
mkdir -p "$(dirname "$LOG_FILE")"

log() {
    printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" >>"$LOG_FILE"
}

keychain_read() {
    security find-generic-password -a "$USER" -s "$1" -w 2>/dev/null
}

check_install() {
    if [[ ! -x "$NODE_BIN" ]]; then
        log "ERROR: 找不到 Node（${NODE_BIN}），請用 nvm 安裝 RSSHub 要求的版本或改 NODE_BIN"
        return 1
    fi
    if [[ ! -f "$RSSHUB_DIR/dist/index.mjs" ]]; then
        log "ERROR: 找不到建置好的 RSSHub（$RSSHUB_DIR/dist/index.mjs），請先 pnpm install && pnpm build"
        return 1
    fi
}

main() {
    check_install || exit 1

    local access_key twitter_token
    access_key="$(keychain_read "$KEYCHAIN_ACCESS_KEY_SERVICE")"
    if [[ -z "$access_key" ]]; then
        log "ERROR: Keychain 讀不到 ${KEYCHAIN_ACCESS_KEY_SERVICE}，對外公開的 RSSHub 不能沒有存取金鑰"
        exit 1
    fi
    # LISTEN_INADDR_ANY=0：只綁 127.0.0.1，外部只能經由 Cloudflare Tunnel 進來
    local env_vars=(
        NODE_ENV=production
        PORT="$RSSHUB_PORT"
        LISTEN_INADDR_ANY=0
        CACHE_TYPE=memory
        ACCESS_KEY="$access_key"
        NODE_OPTIONS='--max-http-header-size=32768'
    )
    # 沒有 token 時連變數都不能設：空字串會被 RSSHub 當成一個（無效的）token，
    # 而不是改用未登入身分讀取。
    twitter_token="$(keychain_read "$KEYCHAIN_TWITTER_SERVICE")"
    if [[ -n "$twitter_token" ]]; then
        env_vars+=(TWITTER_AUTH_TOKEN="$twitter_token")
    else
        log "WARN: Keychain 讀不到 ${KEYCHAIN_TWITTER_SERVICE}，以未登入身分讀取 X"
    fi

    log "啟動 RSSHub（port ${RSSHUB_PORT}，只接受本機連線）"
    cd "$RSSHUB_DIR" || exit 1
    exec env "${env_vars[@]}" "$NODE_BIN" dist/index.mjs >>"$LOG_FILE" 2>&1
}

main "$@"
