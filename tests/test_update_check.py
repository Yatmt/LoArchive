"""/api/update/check 后端更新检查接口单元测试。"""

from unittest.mock import MagicMock, patch

import requests
from fastapi.testclient import TestClient

from loarchive import __version__


def _make_response(status_code: int, headers: dict | None = None, json_data: dict | None = None) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = headers or {}
    resp.json.return_value = json_data or {}
    return resp


def test_update_check_uses_github_redirect_primary(client: TestClient) -> None:
    redirect_resp = _make_response(
        302,
        headers={"Location": "https://github.com/Yatmt/LoArchive/releases/tag/v2.3.1"},
    )

    with patch("loarchive.routers.meta.requests.Session") as mock_session_cls:
        session = mock_session_cls.return_value.__enter__.return_value
        session.get.return_value = redirect_resp

        resp = client.get("/api/update/check")

    assert resp.status_code == 200
    body = resp.json()
    assert body == {
        "current": __version__,
        "latest": "2.3.1",
        "release_url": "https://github.com/Yatmt/LoArchive/releases/tag/v2.3.1",
        "source": "github-redirect",
    }
    assert session.get.call_count == 1


def test_update_check_falls_back_to_github_api(client: TestClient) -> None:
    api_resp = _make_response(
        200,
        json_data={
            "tag_name": "v2.4.0",
            "html_url": "https://github.com/Yatmt/LoArchive/releases/tag/v2.4.0",
        },
    )

    with patch("loarchive.routers.meta.requests.Session") as mock_session_cls:
        session = mock_session_cls.return_value.__enter__.return_value
        session.get.side_effect = [requests.Timeout("timed out"), api_resp]

        resp = client.get("/api/update/check")

    assert resp.status_code == 200
    body = resp.json()
    assert body["latest"] == "2.4.0"
    assert body["source"] == "github-api"


def test_update_check_reports_clear_reason_when_both_channels_fail(client: TestClient) -> None:
    rate_limited_resp = _make_response(403)

    with patch("loarchive.routers.meta.requests.Session") as mock_session_cls:
        session = mock_session_cls.return_value.__enter__.return_value
        session.get.side_effect = [requests.Timeout("timed out"), rate_limited_resp]

        resp = client.get("/api/update/check")

    assert resp.status_code == 502
    detail = resp.json()["detail"]
    assert "超时" in detail
    assert "限流" in detail
