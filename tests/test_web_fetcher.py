from mybot.tools.web import WebPageTextFetcher


class _FakeResponse:
    def __init__(self, body: str, content_type: str = "text/html; charset=utf-8") -> None:
        self._body = body.encode("utf-8")
        self.headers = {"Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def read(self) -> bytes:
        return self._body


class _RecordingOpener:
    def __init__(self) -> None:
        self.last_url = ""

    def open(self, req, timeout):
        self.last_url = req.full_url
        return _FakeResponse("<html><body><p>网页正文</p></body></html>")


class _UnicodeErrorOpener:
    def open(self, req, timeout):
        raise UnicodeEncodeError("ascii", "中文", 0, 1, "ordinal not in range(128)")


class _NoisyPageOpener:
    def open(self, req, timeout):
        return _FakeResponse(
            """
            <html><body>
            <div>百度首页</div>
            <div>登录</div>
            <div>搜索</div>
            <div>复制</div>
            <article>
              <h1>伊朗局势骤变 美以遇强硬反击摘要</h1>
              <p>美以对伊朗发动持续超两周的联合军事行动，已进入高强度消耗阶段。</p>
              <p>伊朗发起第56波反击，目标涵盖以色列南部司令部与卡塔尔美军基地。</p>
            </article>
            <div>举报/反馈</div>
            <div>0</div>
            <div>收藏</div>
            <div>分享</div>
            <div>微信好友</div>
            <div>新浪微博</div>
            <div>复制链接</div>
            <div>扫码分享至微信</div>
            <div>设为首页</div>
            <div>© Baidu 使用百度前必读 京ICP证030173号</div>
            <div>京公网安备11000002000001号</div>
            </body></html>
            """
        )


def test_fetch_text_normalizes_non_ascii_url_before_open() -> None:
    fetcher = WebPageTextFetcher(timeout_seconds=1)
    opener = _RecordingOpener()
    fetcher.opener = opener

    text = fetcher.fetch_text("https://example.com/中文 路径?q=伊朗局势", max_chars=100)

    assert "网页正文" in text
    assert "%E4%B8%AD%E6%96%87" in opener.last_url
    assert "q=%E4%BC%8A%E6%9C%97%E5%B1%80%E5%8A%BF" in opener.last_url


def test_fetch_text_returns_empty_on_unicode_encode_error() -> None:
    fetcher = WebPageTextFetcher(timeout_seconds=1)
    fetcher.opener = _UnicodeErrorOpener()

    text = fetcher.fetch_text("https://example.com/中文路径", max_chars=100)

    assert text == ""


def test_fetch_text_strips_common_ui_noise_lines() -> None:
    fetcher = WebPageTextFetcher(timeout_seconds=1)
    fetcher.opener = _NoisyPageOpener()

    text = fetcher.fetch_text("https://example.com/news", max_chars=1000)

    assert "伊朗局势骤变" in text
    assert "美以对伊朗发动持续超两周的联合军事行动" in text
    assert "百度首页" not in text
    assert "登录" not in text
    assert "举报/反馈" not in text
    assert "京公网安备" not in text
