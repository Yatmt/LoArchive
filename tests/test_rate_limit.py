"""防反爬限流检测、退避重试、作者缓存与移动端 API 回退测试。"""

import json
from unittest.mock import MagicMock

import pytest

from loarchive.errors import RateLimitError
from loarchive.spiders.common import is_rate_limited_response, lofter_request
from loarchive.spiders.lofter_author import filter_records_by_date
from loarchive.spiders.lofter_single import (
    extract_author_name_from_html,
    fetch_blog_context,
    run_single_txt,
)


def _resp(status_code=200, url="https://a.lofter.com/post/1_1", text="<html>ok</html>", headers=None):
    r = MagicMock()
    r.status_code = status_code
    r.url = url
    r.text = text
    r.content = text.encode("utf-8")
    r.headers = headers if headers is not None else {"Content-Type": "text/html; charset=utf-8"}
    return r


def test_is_rate_limited_response_detects_lofter_redirect_and_429():
    assert is_rate_limited_response(_resp(status_code=429)) is True
    assert is_rate_limited_response(_resp(url="https://www.lofter.com/front/blog/post-redirect/rate-limiting")) is True
    assert (
        is_rate_limited_response(
            _resp(headers={"Location": "https://www.lofter.com/front/blog/post-redirect/rate-limiting"})
        )
        is True
    )
    assert is_rate_limited_response(_resp(text="<html>访问过于频繁，请稍后再试</html>")) is True
    assert is_rate_limited_response(_resp(text="<html><div class='content'>正常正文</div></html>")) is False


def test_lofter_request_retries_on_rate_limit_and_recovers(monkeypatch):
    monkeypatch.setattr("loarchive.spiders.common.polite_sleep", lambda *a, **k: None)
    session = MagicMock()
    session.request.side_effect = [
        _resp(url="https://www.lofter.com/front/blog/post-redirect/rate-limiting"),
        _resp(text="<html>recovered</html>"),
    ]
    res = lofter_request(session, "GET", "https://a.lofter.com/post/1_1", max_retries=2, backoff_base=0.1)
    assert res.text == "<html>recovered</html>"
    assert session.request.call_count == 2


def test_lofter_request_raises_rate_limit_error_after_retries_exhausted(monkeypatch):
    monkeypatch.setattr("loarchive.spiders.common.polite_sleep", lambda *a, **k: None)
    session = MagicMock()
    session.request.return_value = _resp(url="https://www.lofter.com/front/blog/post-redirect/rate-limiting")
    with pytest.raises(RateLimitError):
        lofter_request(session, "GET", "https://a.lofter.com/post/1_1", max_retries=2, backoff_base=0.1)
    assert session.request.call_count == 3


def test_fetch_blog_context_skips_view_request_when_author_in_html():
    html = "<html><head><title>文章标题-明月</title></head><body><h1><a href='/'>明月</a></h1><span>2026-12-01</span></body></html>"
    session = MagicMock()
    session.request.return_value = _resp(text=html)
    cache: dict[str, str] = {}

    _, author_name, author_ip, pub_time = fetch_blog_context(
        "https://moon.lofter.com/post/1a_2b", {}, session=session, author_cache=cache
    )
    assert author_name == "明月"
    assert author_ip == "moon"
    assert pub_time == "2026-12-01"
    assert cache["moon"] == "明月"
    # 只请求了帖子页本身，没有多余的 /view 请求
    assert session.request.call_count == 1


def test_extract_author_name_from_html_reads_title_suffix():
    html = "<html><head><title>某篇文章-小蓝</title></head><body><p>内容</p></body></html>"
    assert extract_author_name_from_html(html) == "小蓝"


def test_run_single_txt_falls_back_to_mobile_api_on_rate_limit(tmp_path, monkeypatch):
    class _Ctx:
        def __init__(self):
            self.config = {"login_key": "LOFTER-PHONE-LOGIN-AUTH", "login_auth": "tok", "save_path": str(tmp_path)}
            self.logs = []
            self.history = []

        def log(self, m):
            self.logs.append(m)

        def set_progress(self, p):
            pass

        def check_cancel(self):
            pass

        def add_history(self, *a):
            self.history.append(a)

    ctx = _Ctx()
    web_session = MagicMock()
    web_session.request.return_value = _resp(url="https://www.lofter.com/front/blog/post-redirect/rate-limiting")

    api_payload = {
        "response": {
            "posts": [
                {
                    "post": {
                        "title": "回退测试文章",
                        "content": "<p>通过移动端 API 获取的正文</p>",
                        "publishTime": 1704067200000,
                        "blogInfo": {"blogNickName": "作者甲", "blogName": "authora"},
                    }
                }
            ]
        }
    }
    api_resp = MagicMock()
    api_resp.status_code = 200
    api_resp.url = "https://api.lofter.com/oldapi/post/detail.api"
    api_resp.headers = {"Content-Type": "application/json"}
    api_resp.text = json.dumps(api_payload, ensure_ascii=False)
    api_resp.json.return_value = api_payload

    api_session = MagicMock()
    api_session.request.return_value = api_resp

    monkeypatch.setattr("loarchive.spiders.lofter_single.build_lofter_web_session", lambda c: web_session)
    monkeypatch.setattr("loarchive.spiders.lofter_single.build_lofter_api_session", lambda c: api_session)
    monkeypatch.setattr("loarchive.spiders.lofter_single.build_egg_session", lambda c: MagicMock())
    monkeypatch.setattr("loarchive.spiders.lofter_single.download_eggs_for_post", lambda *a, **k: None)
    monkeypatch.setattr("loarchive.spiders.common.polite_sleep", lambda *a, **k: None)
    monkeypatch.setattr("loarchive.spiders.lofter_single.polite_sleep", lambda *a, **k: None)

    run_single_txt(ctx, {"urls": ["https://authora.lofter.com/post/10_20"]})

    saved = tmp_path / "article" / "this" / "回退测试文章 by 作者甲.txt"
    assert saved.exists()
    assert "通过移动端 API 获取的正文" in saved.read_text(encoding="utf-8")


def test_filter_records_by_date_filters_inclusive_range():
    records = [
        {"permalink": "a", "time": "2024-01-01", "has_img": True},
        {"permalink": "b", "time": "2024-06-15", "has_img": True},
        {"permalink": "c", "time": "2024-12-31", "has_img": True},
    ]
    res = filter_records_by_date(records, "2024-02-01", "2024-10-01")
    assert [r["permalink"] for r in res] == ["b"]
