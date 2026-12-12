"""Lofter 合集下载爬虫单元测试（纯函数解析 + 端到端 Mock 落盘）。"""

import json
import os
from unittest.mock import MagicMock

import pytest

from loarchive.errors import RateLimitError
from loarchive.spiders.lofter_post_collection import (
    extract_collection_post,
    parse_author_domain,
    parse_collection_ids,
    run_post_collection,
)


class _DummyCtx:
    def __init__(self, save_path: str):
        self.config = {
            "login_key": "LOFTER-PHONE-LOGIN-AUTH",
            "login_auth": "dummy-token",
            "save_path": save_path,
        }
        self.logs: list[str] = []
        self.progress: list[int] = []
        self.history: list[tuple] = []

    def log(self, message: str) -> None:
        self.logs.append(message)

    def set_progress(self, value: int) -> None:
        self.progress.append(value)

    def check_cancel(self) -> None:
        pass

    def add_history(self, *args) -> None:
        self.history.append(args)


def _mock_json_response(payload: dict, status_code: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.url = "https://api.lofter.com/v1.1/postCollection.api"
    resp.headers = {"Content-Type": "application/json"}
    resp.text = json.dumps(payload, ensure_ascii=False)
    resp.json.return_value = payload
    return resp


# ---------- 纯函数测试 ----------


def test_parse_collection_ids_supports_ids_urls_and_dedup():
    raw = [
        "20763900",
        "https://www.lofter.com/collection/20763900",
        "https://www.lofter.com/front/blog/collection/share?collectionId=123456&foo=1",
        "987654， 555555",
        "not-a-valid-id",
    ]
    assert parse_collection_ids(raw) == [20763900, 123456, 987654, 555555]


def test_parse_author_domain_handles_urls_and_ids():
    assert parse_author_domain("https://alice.lofter.com/") == "alice.lofter.com"
    assert parse_author_domain("http://bob-123.lofter.com/post/abc_def") == "bob-123.lofter.com"
    assert parse_author_domain("charlie_ok") == "charlie_ok.lofter.com"
    assert parse_author_domain("") == ""


def test_extract_collection_post_handles_photo_and_fallback_title():
    item = {
        "post": {
            "title": "",
            "noticeLinkTitle": "番外插图",
            "type": 2,
            "photoLinks": json.dumps([{"orign": "https://imglf0.lf127.net/pic1.jpg?imageView&thumbnail=100"}]),
            "content": '<p>配文内容</p><img src="https://imglf1.lf127.net/inline.png?imageView" />',
            "blogPageUrl": "https://alice.lofter.com/post/1_2",
            "publishTime": 1704067200000,
            "tagList": ["同人", "插画"],
        }
    }
    parsed = extract_collection_post(item, 1)
    assert parsed["title"] == "番外插图"
    assert parsed["image_urls"] == [
        "https://imglf0.lf127.net/pic1.jpg",
        "https://imglf1.lf127.net/inline.png",
    ]
    assert "配文内容" in parsed["content_md"]
    assert parsed["tags"] == ["同人", "插画"]
    assert parsed["public_time"] != ""


# ---------- 端到端 Mock 落盘测试 ----------


def test_run_post_collection_saves_markdown_toc_images_epub_and_pdf(tmp_path, monkeypatch):
    ctx = _DummyCtx(str(tmp_path))

    api_payload = {
        "response": {
            "collection": {
                "name": "星海物语",
                "description": "测试合集简介",
                "postCount": 2,
                "tags": "科幻,连载",
            },
            "blogInfo": {"blogNickName": "测试作者"},
            "items": [
                {
                    "post": {
                        "title": "第一章：启程",
                        "type": 1,
                        "content": '<p>第一段正文。</p><img src="https://imglf0.lf127.net/a.jpg" />',
                        "blogPageUrl": "https://alice.lofter.com/post/1_1",
                        "publishTime": 1704067200000,
                        "tagList": ["科幻"],
                    }
                },
                {
                    "post": {
                        "title": "第二章：抵达",
                        "type": 1,
                        "content": "<p>第二段正文。</p>",
                        "blogPageUrl": "https://alice.lofter.com/post/1_2",
                        "publishTime": 1704153600000,
                        "tagList": ["连载"],
                    }
                },
            ],
        }
    }

    fake_session = MagicMock()
    fake_session.request.return_value = _mock_json_response(api_payload)

    monkeypatch.setattr("loarchive.spiders.lofter_post_collection.build_lofter_api_session", lambda cfg: fake_session)
    monkeypatch.setattr("loarchive.spiders.lofter_post_collection.build_lofter_web_session", lambda c: MagicMock())
    monkeypatch.setattr("loarchive.spiders.lofter_post_collection.polite_sleep", lambda *a, **k: None)

    def fake_download(url, dest_path, **kwargs):
        with open(dest_path, "wb") as f:
            f.write(b"fake-image-bytes")

    monkeypatch.setattr("loarchive.spiders.lofter_post_collection.download_file", fake_download)

    run_post_collection(
        ctx,
        {
            "mode": "collection",
            "targets": ["https://www.lofter.com/collection/20763900"],
            "order": "asc",
            "save_img": True,
            "rewrite": False,
            "export_epub": True,
            "export_pdf": True,
        },
    )

    col_dir = tmp_path / "collection" / "星海物语"
    assert (col_dir / "星海物语-目录.md").exists()
    ch1 = col_dir / "01-第一章：启程.md"
    ch2 = col_dir / "02-第二章：抵达.md"
    assert ch1.exists() and ch2.exists()

    ch1_text = ch1.read_text(encoding="utf-8")
    assert "./images/" in ch1_text
    assert "下一篇" in ch1_text
    assert os.listdir(col_dir / "images")

    assert (col_dir / "星海物语.epub").exists()
    assert (col_dir / "星海物语.pdf").exists()
    assert len(ctx.history) == 1

    # 再次运行且 rewrite=False 应跳过已存在文件
    ctx2 = _DummyCtx(str(tmp_path))
    run_post_collection(
        ctx2,
        {
            "mode": "collection",
            "targets": ["20763900"],
            "order": "asc",
            "save_img": False,
            "rewrite": False,
            "export_epub": False,
            "export_pdf": False,
        },
    )
    assert any("跳过已存在 2 篇" in line for line in ctx2.logs)


def test_run_post_collection_author_mode_fetches_all_collections(tmp_path, monkeypatch):
    ctx = _DummyCtx(str(tmp_path))

    list_resp = _mock_json_response({"response": {"collections": [{"id": 1001, "name": "合集甲"}]}})
    detail_resp = _mock_json_response(
        {
            "response": {
                "collection": {"name": "合集甲", "description": "", "postCount": 1, "tags": ""},
                "blogInfo": {"blogNickName": "作者A"},
                "items": [
                    {
                        "post": {
                            "title": "篇一",
                            "type": 1,
                            "content": "<p>正文</p>",
                            "blogPageUrl": "https://a.lofter.com/post/1_1",
                            "publishTime": 1704067200000,
                            "tagList": [],
                        }
                    }
                ],
            }
        }
    )

    fake_session = MagicMock()
    fake_session.request.side_effect = [list_resp, detail_resp]

    monkeypatch.setattr("loarchive.spiders.lofter_post_collection.build_lofter_api_session", lambda cfg: fake_session)
    monkeypatch.setattr("loarchive.spiders.lofter_post_collection.build_lofter_web_session", lambda c: MagicMock())
    monkeypatch.setattr("loarchive.spiders.lofter_post_collection.polite_sleep", lambda *a, **k: None)

    run_post_collection(
        ctx,
        {
            "mode": "author",
            "author_url": "https://a.lofter.com/",
            "save_img": False,
        },
    )

    assert (tmp_path / "collection" / "合集甲" / "01-篇一.md").exists()


def test_run_post_collection_stops_cleanly_on_rate_limit(tmp_path, monkeypatch):
    ctx = _DummyCtx(str(tmp_path))
    monkeypatch.setattr(
        "loarchive.spiders.lofter_post_collection.fetch_collection_detail",
        lambda *a, **k: (_ for _ in ()).throw(RateLimitError("触发 Lofter 限流")),
    )
    run_post_collection(ctx, {"mode": "collection", "targets": ["111", "222"]})
    assert any("触发 Lofter 限流" in line for line in ctx.logs)


@pytest.mark.parametrize("bad_targets", [[], ["not-an-id"]])
def test_run_post_collection_reports_invalid_targets(tmp_path, bad_targets):
    ctx = _DummyCtx(str(tmp_path))
    run_post_collection(ctx, {"mode": "collection", "targets": bad_targets})
    assert any("未能识别到有效的合集" in line for line in ctx.logs)
