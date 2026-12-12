"""元信息与更新检查 API（/api/version, /api/update/check）。"""

from urllib.parse import unquote

import requests
from fastapi import APIRouter, HTTPException

from .. import __version__
from ..schemas import UpdateCheckResponse, VersionResponse

router = APIRouter()

RELEASES_LATEST_URL = "https://github.com/Yatmt/LoArchive/releases/latest"
RELEASES_API_URL = "https://api.github.com/repos/Yatmt/LoArchive/releases/latest"
UPDATE_CHECK_TIMEOUT = 8


def _extract_tag_from_redirect(location: str) -> str:
    """从 GitHub releases/latest 的 302 Location 中提取版本号。"""
    marker = "/releases/tag/"
    if marker not in location:
        return ""
    tag = location.split(marker, 1)[1].split("?", 1)[0].split("#", 1)[0].strip("/")
    return unquote(tag).lstrip("vV")


def _fetch_latest_release() -> tuple[str, str, str]:
    """依次尝试 GitHub 页面 302 重定向（免 API 限流）与 Releases API。"""
    headers = {
        "User-Agent": f"LoArchive/{__version__}",
        "Accept": "application/vnd.github+json",
    }
    errors: list[str] = []

    with requests.Session() as session:
        # 通道 1：github.com/releases/latest 302 跳转（无 60 次/小时匿名 API 限流）
        try:
            resp = session.get(
                RELEASES_LATEST_URL,
                headers={"User-Agent": headers["User-Agent"]},
                allow_redirects=False,
                timeout=UPDATE_CHECK_TIMEOUT,
            )
            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("Location", "")
                latest = _extract_tag_from_redirect(location)
                if latest:
                    return latest, location, "github-redirect"
            errors.append(f"重定向检查返回 HTTP {resp.status_code}")
        except requests.Timeout:
            errors.append("连接 GitHub 超时")
        except requests.RequestException as exc:
            errors.append(f"网络错误: {exc.__class__.__name__}")

        # 通道 2：GitHub Releases REST API 回退
        try:
            resp = session.get(RELEASES_API_URL, headers=headers, timeout=UPDATE_CHECK_TIMEOUT)
            if resp.status_code == 200:
                data = resp.json()
                tag = str(data.get("tag_name") or "").lstrip("vV")
                html_url = str(data.get("html_url") or RELEASES_LATEST_URL)
                if tag:
                    return tag, html_url, "github-api"
                errors.append("GitHub API 未返回版本号")
            elif resp.status_code in (403, 429):
                errors.append(f"GitHub API 触发限流 (HTTP {resp.status_code})")
            else:
                errors.append(f"GitHub API 返回 HTTP {resp.status_code}")
        except requests.Timeout:
            errors.append("GitHub API 超时")
        except requests.RequestException as exc:
            errors.append(f"GitHub API 网络错误: {exc.__class__.__name__}")

    detail = "；".join(dict.fromkeys(errors)) or "无法访问 GitHub"
    raise HTTPException(status_code=502, detail=f"无法获取最新版本（{detail}）")


@router.get("/api/version", response_model=VersionResponse)
def get_version() -> dict:
    """返回应用版本（前端展示与更新检查的单一来源）。"""
    return {"version": __version__}


@router.get("/api/update/check", response_model=UpdateCheckResponse)
def check_update() -> dict:
    """通过后端检查 GitHub 最新版本（自动继承系统代理，规避 CORS 与 API 限流）。"""
    latest, release_url, source = _fetch_latest_release()
    return {
        "current": __version__,
        "latest": latest,
        "release_url": release_url,
        "source": source,
    }
