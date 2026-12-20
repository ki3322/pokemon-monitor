"""設定檔的環境變數解析。

這些值在模組載入時就決定，因此測試必須 reload 才看得到不同的環境。
"""
import importlib

import config


def _reload(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("RSSHUB_INSTANCE", raising=False)
    else:
        monkeypatch.setenv("RSSHUB_INSTANCE", value)
    return importlib.reload(config)


class TestRsshubInstance:
    def test_empty_env_var_falls_back_to_default(self, monkeypatch):
        """回歸測試：GitHub Actions 在 vars.X 未定義時仍會把環境變數設成空字串。

        os.environ.get("X", 預設) 遇到空字串不會用預設值，網址會變成
        沒有 scheme 的 /twitter/user/xxx，所有 Twitter 來源整批失敗。
        """
        assert _reload(monkeypatch, "").RSSHUB_INSTANCE == config.DEFAULT_RSSHUB_INSTANCE

    def test_unset_env_var_uses_default(self, monkeypatch):
        assert _reload(monkeypatch, None).RSSHUB_INSTANCE == config.DEFAULT_RSSHUB_INSTANCE

    def test_explicit_value_wins(self, monkeypatch):
        assert _reload(monkeypatch, "https://rss.example").RSSHUB_INSTANCE == "https://rss.example"

    def test_trailing_slash_stripped(self, monkeypatch):
        """網址會直接串接 /twitter/user/xxx，尾端斜線會產生雙斜線。"""
        assert _reload(monkeypatch, "https://rss.example/").RSSHUB_INSTANCE == "https://rss.example"

    def test_whitespace_only_falls_back(self, monkeypatch):
        reloaded = _reload(monkeypatch, "   ")
        assert reloaded.RSSHUB_INSTANCE == config.DEFAULT_RSSHUB_INSTANCE

    def test_default_is_the_cloudflare_worker(self):
        """預設走 Cloudflare Workers 上的精簡版 RSSHub：X 不擋 Workers 的 IP，且不受 Mac 睡眠影響。"""
        assert config.DEFAULT_RSSHUB_INSTANCE == "https://rsshub-twitter.liukit2006.workers.dev"

    def teardown_method(self):
        # 還原成測試程序原本的環境，避免影響其他測試模組
        importlib.reload(config)


def _reload_fallback(monkeypatch, primary, fallback):
    for name, value in (("RSSHUB_INSTANCE", primary), ("RSSHUB_FALLBACK_INSTANCE", fallback)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    return importlib.reload(config)


class TestRsshubFallbackInstance:
    def test_default_fallback_is_the_tunnelled_mac_instance(self):
        """備援是本機 Mac 上、經 Cloudflare Tunnel 對外的 RSSHub。"""
        assert config.DEFAULT_RSSHUB_FALLBACK_INSTANCE == "https://rsshub.pokemonhubs.com"

    def test_instances_try_primary_then_fallback(self, monkeypatch):
        reloaded = _reload_fallback(monkeypatch, None, None)
        assert reloaded.RSSHUB_INSTANCES == (
            config.DEFAULT_RSSHUB_INSTANCE,
            config.DEFAULT_RSSHUB_FALLBACK_INSTANCE,
        )

    def test_empty_fallback_env_var_uses_default(self, monkeypatch):
        """同 RSSHUB_INSTANCE：未定義的 vars.X 在 Actions 裡是空字串。"""
        reloaded = _reload_fallback(monkeypatch, None, "  ")
        assert reloaded.RSSHUB_INSTANCES[1] == config.DEFAULT_RSSHUB_FALLBACK_INSTANCE

    def test_explicit_fallback_wins_and_trailing_slash_stripped(self, monkeypatch):
        reloaded = _reload_fallback(monkeypatch, "https://a.example", "https://b.example/")
        assert reloaded.RSSHUB_INSTANCES == ("https://a.example", "https://b.example")

    def test_same_primary_and_fallback_tried_once(self, monkeypatch):
        """兩者相同時不要對同一台重抓一次，失敗時白白多等一輪重試。"""
        reloaded = _reload_fallback(
            monkeypatch, "https://same.example", "https://same.example/"
        )
        assert reloaded.RSSHUB_INSTANCES == ("https://same.example",)

    def teardown_method(self):
        importlib.reload(config)
