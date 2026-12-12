"""爬虫公共逻辑：保存路径、文件名去重、防限流请求与退避重试、文件下载。"""

import os
import random
import re
import time

import requests

from ..errors import RateLimitError
from ..logsetup import get_logger
from ..utils import get_headers, guess_image_type  # noqa: F401  (re-export 供各爬虫统一 import)

logger = get_logger("spider")

# Lofter 图片 CDN 链接。注意：沿用原实现中的未转义点号（\. 会漏掉真实存在的
# imglf1.lf127.net 这类主机名，原模式靠通配点号偶然匹配正确），不要“修正”它。
LOFTER_IMG_PATTERN = re.compile(r'"(http[s]{0,1}://imglf\d{0,1}.lf\d*.[0-9]{0,3}.net.*?)"')

DOWNLOAD_TIMEOUT = 30

# Lofter 移动端 API 公共标识（用于合集接口、单篇回退与彩蛋接口）
LOFTER_API_UA = "LOFTER-Android 8.0.12 (V2272A; Android 13; null) WIFI"
LOFTER_API_PRODUCT = "lofter-android-8.0.12"
WEB_LOGIN_KEYS = {"LOFTER_SESS", "NTES_SESS"}

# 触发 Lofter 反爬限流时的 URL 与正文特征
_RATE_LIMIT_URL_MARKERS = (
    "post-redirect/rate-limiting",
    "/rate-limiting",
)
_RATE_LIMIT_BODY_MARKERS = (
    "post-redirect/rate-limiting",
    "访问过于频繁",
    "请求过于频繁",
)


def save_root(ctx) -> str:
    """用户配置的保存根目录。"""
    return ctx.config.get("save_path", "./dir")


def unique_file_path(directory: str, filename: str) -> str:
    """目标目录下的不重复文件路径：重名时追加 (1)、(2)……"""
    path = os.path.join(directory, filename)
    if not os.path.exists(path):
        return path
    stem, dot, ext = filename.rpartition(".")
    if not dot:
        stem, ext = filename, ""
    counter = 1
    while os.path.exists(path):
        suffix = f"({counter})" + (f".{ext}" if ext else "")
        path = os.path.join(directory, f"{stem}{suffix}")
        counter += 1
    return path


def polite_sleep(ctx, min_seconds: float, max_seconds: float | None = None) -> None:
    """带随机抖动与取消检查的礼貌休眠，避免固定周期请求触发反爬。"""
    target = (
        min_seconds if max_seconds is None or max_seconds <= min_seconds else random.uniform(min_seconds, max_seconds)
    )
    deadline = time.monotonic() + max(0.0, target)
    while True:
        if ctx is not None:
            ctx.check_cancel()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(0.25, remaining))


def is_rate_limited_response(response: requests.Response) -> bool:
    """判断响应是否命中 Lofter 频率限制（HTTP 429、重定向到 rate-limiting 或限流文案）。"""
    status = getattr(response, "status_code", 200)
    if status == 429:
        return True

    url = (getattr(response, "url", "") or "").lower()
    location = (getattr(response, "headers", {}) or {}).get("Location", "").lower()
    for marker in _RATE_LIMIT_URL_MARKERS:
        if marker in url or marker in location:
            return True

    # 仅在 HTML/文本响应且体积较小时扫描正文，避免对二进制图片做解码
    content_type = ((getattr(response, "headers", {}) or {}).get("Content-Type") or "").lower()
    if not content_type or "text" in content_type or "html" in content_type or "json" in content_type:
        try:
            body_preview = response.text[:4096]
        except Exception:
            body_preview = ""
        for marker in _RATE_LIMIT_BODY_MARKERS:
            if marker in body_preview:
                return True

    return False


def build_lofter_web_session(cookies: dict | None = None) -> requests.Session:
    """创建复用的 Lofter 网页请求会话（连接池 + Cookie 保持 + 常规浏览器头）。"""
    session = requests.Session()
    session.headers.update(get_headers())
    if cookies:
        for k, v in cookies.items():
            if k and v:
                session.cookies.set(k, v, domain=".lofter.com")
    return session


def build_lofter_api_session(config: dict | None = None) -> requests.Session:
    """创建复用的 Lofter 移动端 API 会话（直连 + 鉴权头/Cookie）。"""
    cfg = config or {}
    session = requests.Session()
    session.trust_env = False
    headers = {
        "User-Agent": LOFTER_API_UA,
        "lofproduct": LOFTER_API_PRODUCT,
        "Accept-Encoding": "gzip, deflate",
    }
    login_key = cfg.get("login_key", "")
    login_auth = cfg.get("login_auth", "")
    if login_key == "LOFTER-PHONE-LOGIN-AUTH" and login_auth:
        headers["lofter-phone-login-auth"] = login_auth
    elif login_key == "Authorization" and login_auth:
        headers["Authorization"] = login_auth
    session.headers.update(headers)
    if login_key in WEB_LOGIN_KEYS and login_auth:
        session.cookies.set(login_key, login_auth, domain=".lofter.com")
    return session


def lofter_request(
    session: requests.Session,
    method: str,
    url: str,
    *,
    ctx=None,
    max_retries: int = 3,
    backoff_base: float = 5.0,
    timeout: int = DOWNLOAD_TIMEOUT,
    **kwargs,
) -> requests.Response:
    """发送 Lofter 请求并在命中限流（429 / rate-limiting）或临时 5xx 时指数退避重试。"""
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        if ctx is not None:
            ctx.check_cancel()
        try:
            response = session.request(method, url, timeout=timeout, **kwargs)
        except requests.RequestException as exc:
            last_exc = exc
            if attempt >= max_retries:
                raise
            wait_s = backoff_base * (2**attempt) + random.uniform(0.5, 1.5)
            logger.warning("请求异常 %s (%s)，%.1f 秒后重试 (%d/%d)", url, exc, wait_s, attempt + 1, max_retries)
            if ctx is not None:
                ctx.log(f"   ⚠️ 网络请求异常，{wait_s:.1f} 秒后重试 ({attempt + 1}/{max_retries})...")
            polite_sleep(ctx, wait_s)
            continue

        if is_rate_limited_response(response):
            if attempt >= max_retries:
                raise RateLimitError(
                    "触发 Lofter 反爬频率限制 (rate-limiting)，已停止请求。建议稍等几分钟后再试，避免短时间高频访问。"
                )
            wait_s = backoff_base * (2**attempt) + random.uniform(1.0, 3.0)
            logger.warning("触发 Lofter 限流 %s，冷却 %.1f 秒后重试 (%d/%d)", url, wait_s, attempt + 1, max_retries)
            if ctx is not None:
                ctx.log(f"   ⏳ 触发 Lofter 频率限制，冷却 {wait_s:.1f} 秒后自动重试 ({attempt + 1}/{max_retries})...")
            polite_sleep(ctx, wait_s)
            continue

        if response.status_code >= 500 and attempt < max_retries:
            wait_s = backoff_base * (2**attempt) + random.uniform(0.5, 1.5)
            logger.warning("服务器返回 HTTP %d (%s)，%.1f 秒后重试", response.status_code, url, wait_s)
            polite_sleep(ctx, wait_s)
            continue

        return response

    if last_exc is not None:
        raise last_exc
    raise RateLimitError("触发 Lofter 反爬频率限制")


def download_file(
    url: str,
    dest_path: str,
    referer: str = "",
    cookies: dict | None = None,
    session: requests.Session | None = None,
    ctx=None,
) -> None:
    """下载文件到 dest_path；失败抛异常，由调用方决定如何记录。"""
    headers = get_headers()
    if referer:
        headers["Referer"] = referer
    if session is not None:
        response = lofter_request(
            session, "GET", url, ctx=ctx, headers=headers, cookies=cookies, max_retries=2, backoff_base=2.0
        )
    else:
        response = requests.get(url, headers=headers, cookies=cookies, timeout=DOWNLOAD_TIMEOUT)
    response.raise_for_status()
    with open(dest_path, "wb") as f:
        f.write(response.content)
