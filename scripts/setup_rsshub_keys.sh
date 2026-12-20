#!/usr/bin/env bash
#
# 一次性設定：本機 RSSHub 需要的兩個憑證。值不會顯示在畫面上。
#
#   1. RSSHub 存取金鑰：隨機產生，同時存進 Keychain 與 GitHub secret RSSHUB_ACCESS_KEY
#   2. X 的 auth_token Cookie：由你貼上，存進 Keychain（選填，可直接按 Enter 略過）
#
# 重跑會換一把新的存取金鑰（兩邊一起換），之後要重啟 RSSHub：
#   launchctl kickstart -k gui/$(id -u)/com.pokemon-monitor.rsshub
#
set -euo pipefail

ACCESS_KEY_SERVICE="pokemon-monitor-rsshub-access-key"
TWITTER_SERVICE="pokemon-monitor-twitter-auth-token"

for cmd in openssl security gh; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "找不到 ${cmd}，無法繼續" >&2
        exit 1
    fi
done

access_key="$(openssl rand -hex 32)"
security add-generic-password -U -a "$USER" -s "$ACCESS_KEY_SERVICE" -w "$access_key"
printf '%s' "$access_key" | gh secret set RSSHUB_ACCESS_KEY
unset access_key
echo "✓ 存取金鑰已存進 Keychain（${ACCESS_KEY_SERVICE}）與 GitHub secret RSSHUB_ACCESS_KEY"

echo
echo "貼上 x.com 的 auth_token Cookie 後按 Enter（不會顯示；直接按 Enter 則略過，以未登入身分讀取）："
read -r -s twitter_token
if [[ -n "$twitter_token" ]]; then
    security add-generic-password -U -a "$USER" -s "$TWITTER_SERVICE" -w "$twitter_token"
    echo "✓ X Cookie 已存進 Keychain（${TWITTER_SERVICE}）"
else
    echo "略過 X Cookie"
fi
unset twitter_token
