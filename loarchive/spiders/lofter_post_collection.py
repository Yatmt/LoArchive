"""Lofter 合集（Collection）下载：支持按合集 ID / 分享链接或按作者批量下载。

接口参考 SrakhiuMeow/lofter-getter：
- POST https://api.lofter.com/v1.1/postCollection.api?product=lofter-android-7.6.12
  method=getCollectionDetail&offset=<offset>&limit=<limit>&collectionid=<id>&order=<0|1>
- POST https://api.lofter.com/v1.1/postCollection.api?product=lofter-android-8.0.18
  method=getCollectionList&blogdomain=<author>.lofter.com&needViewCount=1
"""

import html as html_lib
import json
import logging
import os
import re
import time
from urllib.parse import quote

import html2text
import requests

from ..errors import FetchError, RateLimitError
from ..exporters.epub import generate_epub
from ..exporters.pdf import build_ao3_html, save_ao3_pdf
from ..utils import guess_image_type, sanitize_filename
from .common import (
    build_lofter_api_session,
    build_lofter_web_session,
    download_file,
    lofter_request,
    polite_sleep,
    save_root,
    unique_file_path,
)

logger = logging.getLogger("loarchive.spider.post_collection")

COLLECTION_API_URL = "https://api.lofter.com/v1.1/postCollection.api"
COLLECTION_PAGE_LIMIT = 50

_COLLECTION_ID_PATTERNS = (
    re.compile(r"[?&]collectionId=(\d+)", re.IGNORECASE),
    re.compile(r"/collection/(\d+)", re.IGNORECASE),
    re.compile(r"^\s*(\d+)\s*$"),
)
_MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\((https?://[^)\s]+)\)")
_HTML_IMG_RE = re.compile(r'<img[^>]+src=["\'](https?://[^"\']+)["\']', re.IGNORECASE)


def parse_collection_ids(raw_inputs: list[str]) -> list[int]:
    """从合集 ID 或分享链接列表中提取去重后的数字合集 ID（纯函数）。"""
    ids: list[int] = []
    seen: set[int] = set()
    for raw in raw_inputs:
        for token in re.split(r"[\s,，;；]+", str(raw or "").strip()):
            if not token:
                continue
            matched_id: int | None = None
            for pattern in _COLLECTION_ID_PATTERNS:
                m = pattern.search(token)
                if m:
                    matched_id = int(m.group(1))
                    break
            if matched_id is not None and matched_id not in seen:
                seen.add(matched_id)
                ids.append(matched_id)
    return ids


def parse_author_domain(raw: str) -> str:
    """将作者主页链接或作者 ID 规范化为 `<author>.lofter.com`（纯函数）。"""
    text = (raw or "").strip()
    if not text:
        return ""
    match = re.search(r"(?:https?://)?([a-zA-Z0-9_-]+)\.lofter\.com", text, re.IGNORECASE)
    if match:
        return f"{match.group(1)}.lofter.com"
    cleaned = text.strip("/").split("/")[0].strip()
    if cleaned and re.fullmatch(r"[a-zA-Z0-9_-]+", cleaned):
        return f"{cleaned}.lofter.com"
    return ""


def html_to_markdown(raw_html: str) -> str:
    """将 Lofter 帖子 HTML 转为可读 Markdown（纯函数）。"""
    if not raw_html:
        return ""
    try:
        converter = html2text.HTML2Text()
        converter.ignore_links = False
        converter.ignore_images = False
        converter.body_width = 0
        md = converter.handle(raw_html)
        return re.sub(r"\n{3,}", "\n\n", md).strip()
    except Exception as e:
        logger.debug("html2text 转换失败，保留原文: %s", e)
        return raw_html.strip()


def extract_collection_post(item: dict, index: int) -> dict:
    """将 postCollection.api 返回的单条 item 规范化为结构化帖子数据（纯函数）。"""
    post = item.get("post") if isinstance(item, dict) else {}
    if not isinstance(post, dict):
        post = {}

    raw_title = (post.get("title") or post.get("noticeLinkTitle") or "").strip()
    title = raw_title or f"无标题_{index}"
    blog_url = post.get("blogPageUrl") or ""
    publish_ts = post.get("publishTime")
    if publish_ts:
        try:
            public_time = time.strftime("%Y-%m-%d", time.localtime(int(publish_ts) / 1000))
        except Exception:
            public_time = ""
    else:
        public_time = ""

    raw_content = post.get("content") or ""
    image_urls: list[str] = []

    # 图片帖（type == 2）的 photoLinks 独立存放在 JSON 字段中
    if post.get("type") == 2 and post.get("photoLinks"):
        try:
            photos = json.loads(post["photoLinks"]) if isinstance(post["photoLinks"], str) else post["photoLinks"]
            img_tags = []
            for img in photos or []:
                link = (img.get("raw") or img.get("orign") or "").split("?imageView")[0]
                if link:
                    if link not in image_urls:
                        image_urls.append(link)
                    img_tags.append(f'<img src="{link}" />')
            if img_tags:
                raw_content = "\n".join(img_tags) + "\n" + raw_content
        except Exception as e:
            logger.debug("解析合集帖子 photoLinks 失败: %s", e)

    for inline_url in _HTML_IMG_RE.findall(raw_content):
        clean_url = inline_url.split("?imageView")[0]
        if clean_url and clean_url not in image_urls:
            image_urls.append(clean_url)

    content_md = html_to_markdown(raw_content)

    # 供 EPUB / PDF 导出的纯文本段落（去除 Markdown 图片语法）
    plain_text = _MD_IMAGE_RE.sub("", content_md)
    paragraphs = [line.strip() for line in plain_text.splitlines() if line.strip()]

    tags = post.get("tagList") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]

    return {
        "title": title,
        "safe_title": sanitize_filename(title) or f"无标题_{index}",
        "blog_url": blog_url,
        "public_time": public_time,
        "content_md": content_md,
        "paragraphs": paragraphs,
        "image_urls": image_urls,
        "tags": list(tags),
    }


def fetch_collection_detail(
    session: requests.Session,
    collection_id: int,
    offset: int = 0,
    limit: int = COLLECTION_PAGE_LIMIT,
    order: int = 1,
    ctx=None,
) -> dict:
    """调用 postCollection.api 的 getCollectionDetail 获取合集元数据与分页文章。"""
    payload = {
        "method": "getCollectionDetail",
        "offset": str(offset),
        "limit": str(limit),
        "collectionid": str(collection_id),
        "order": str(order),
    }
    response = lofter_request(
        session,
        "POST",
        COLLECTION_API_URL,
        ctx=ctx,
        params={"product": "lofter-android-7.6.12"},
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded; charset=utf-8"},
    )
    if response.status_code != 200:
        raise FetchError(f"合集接口返回 HTTP {response.status_code}")
    try:
        data = response.json()
    except ValueError as e:
        raise FetchError("合集接口返回的不是有效 JSON") from e
    resp_body = data.get("response")
    if not isinstance(resp_body, dict):
        msg = data.get("meta", {}).get("msg") or f"接口异常: {data}"
        raise FetchError(str(msg))
    return resp_body


def fetch_author_collections(
    session: requests.Session,
    blog_domain: str,
    ctx=None,
) -> list[dict]:
    """调用 postCollection.api 的 getCollectionList 获取指定作者的全部合集列表。"""
    payload = {
        "blogdomain": blog_domain,
        "method": "getCollectionList",
        "needViewCount": "1",
    }
    response = lofter_request(
        session,
        "POST",
        COLLECTION_API_URL,
        ctx=ctx,
        params={"product": "lofter-android-8.0.18"},
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded; charset=utf-8"},
    )
    if response.status_code != 200:
        raise FetchError(f"作者合集列表接口返回 HTTP {response.status_code}")
    try:
        data = response.json()
    except ValueError as e:
        raise FetchError("作者合集列表接口返回的不是有效 JSON") from e
    resp_body = data.get("response") or {}
    collections = resp_body.get("collections") or []
    return list(collections)


def _download_collection_images(
    ctx,
    content_md: str,
    image_urls: list[str],
    img_dir: str,
    prefix: str,
    referer: str,
    web_session: requests.Session,
) -> tuple[str, int]:
    """下载单篇合集帖子中的图片并把 Markdown 链接改写为本地相对路径。"""
    if not image_urls:
        return content_md, 0

    os.makedirs(img_dir, exist_ok=True)
    updated_md = content_md
    saved = 0
    for idx, url in enumerate(image_urls, start=1):
        ctx.check_cancel()
        ext = guess_image_type(url)
        filename = f"{prefix}_{idx}.{ext}"
        dest_path = unique_file_path(img_dir, filename)
        actual_name = os.path.basename(dest_path)
        try:
            download_file(url, dest_path, referer=referer, session=web_session, ctx=ctx)
            saved += 1
            # 替换原链接（兼容带 ?imageView 参数或裸链接）
            updated_md = re.sub(
                re.escape(url) + r"(?:\?[^)\s]*)?",
                f"./images/{quote(actual_name)}",
                updated_md,
            )
        except Exception as e:
            logger.warning("下载合集图片失败 %s: %s", url, e)
            ctx.log(f"   ⚠️ 图片下载失败: {actual_name} - {e}")
    return updated_md, saved


def download_single_collection(
    ctx,
    collection_id: int,
    api_session: requests.Session,
    web_session: requests.Session,
    *,
    order: int = 1,
    save_img: bool = True,
    rewrite: bool = False,
    export_epub: bool = False,
    export_pdf: bool = False,
    progress_range: tuple[int, int] = (0, 100),
) -> dict:
    """下载单个合集并落盘 Markdown、目录及可选图片/EPUB/PDF。"""
    p_start, p_end = progress_range
    ctx.set_progress(p_start)
    ctx.log(f"📚 获取合集信息 (ID: {collection_id})...")

    first_page = fetch_collection_detail(
        api_session, collection_id, offset=0, limit=COLLECTION_PAGE_LIMIT, order=order, ctx=ctx
    )
    col_meta = first_page.get("collection") or {}
    blog_info = first_page.get("blogInfo") or {}

    raw_name = (col_meta.get("name") or f"合集_{collection_id}").strip()
    collection_name = sanitize_filename(raw_name) or f"合集_{collection_id}"
    description = (col_meta.get("description") or "").strip()
    post_count = int(col_meta.get("postCount") or 0)
    raw_tags = col_meta.get("tags") or ""
    collection_tags = [t.strip() for t in raw_tags.split(",") if t.strip()] if isinstance(raw_tags, str) else []
    author_name = (blog_info.get("blogNickName") or "未知作者").strip()

    ctx.log(f"📖 合集：{collection_name}（作者：{author_name}，共 {post_count} 篇）")

    # 收集全部分页（复用首页 items，避免重复请求 offset=0）
    all_items = list(first_page.get("items") or [])
    offset = len(all_items)
    while post_count == 0 or offset < post_count:
        if len(all_items) == 0 or (post_count > 0 and offset >= post_count):
            break
        if len(first_page.get("items") or []) < COLLECTION_PAGE_LIMIT and post_count == 0:
            break
        ctx.check_cancel()
        polite_sleep(ctx, 0.6, 1.2)
        ctx.log(f"   获取合集目录 ({offset}/{post_count or '?'})...")
        page = fetch_collection_detail(
            api_session, collection_id, offset=offset, limit=COLLECTION_PAGE_LIMIT, order=order, ctx=ctx
        )
        batch = list(page.get("items") or [])
        if not batch:
            break
        all_items.extend(batch)
        offset += len(batch)
        if len(batch) < COLLECTION_PAGE_LIMIT:
            break

    if not all_items:
        ctx.log(f"⚠️ 合集 {collection_name} 中没有可下载的文章")
        return {"collection_name": collection_name, "saved_posts": 0, "saved_images": 0, "dir_path": ""}

    # 创建保存目录
    collection_dir = os.path.join(save_root(ctx), "collection", collection_name)
    img_dir = os.path.join(collection_dir, "images")
    os.makedirs(collection_dir, exist_ok=True)

    posts = [extract_collection_post(item, i + 1) for i, item in enumerate(all_items)]
    pad_width = max(2, len(str(len(posts))))
    filenames = [f"{str(i + 1).zfill(pad_width)}-{p['safe_title']}.md" for i, p in enumerate(posts)]

    # 写入合集目录文件
    toc_path = os.path.join(collection_dir, f"{collection_name}-目录.md")
    with open(toc_path, "w", encoding="utf-8") as toc_f:
        toc_f.write(f"# {raw_name}\n\n")
        toc_f.write(f"- 作者：{author_name}\n")
        toc_f.write(f"- 合集 ID：{collection_id}\n")
        toc_f.write(f"- 文章数：{len(posts)}\n\n")
        if description:
            toc_f.write(f"{description}\n\n")
        toc_f.write("## 目录\n\n")
        for post, fname in zip(posts, filenames, strict=False):
            toc_f.write(f"- [{post['title']}](./{quote(fname)})\n")
        if collection_tags:
            toc_f.write("\n## 标签\n\n")
            toc_f.write(" ".join(f"[{tag}](https://www.lofter.com/tag/{quote(tag)})" for tag in collection_tags))
            toc_f.write("\n")

    saved_posts = 0
    skipped_posts = 0
    saved_images = 0
    chapters_info: list[tuple[str, list[str]]] = []

    for i, (post, fname) in enumerate(zip(posts, filenames, strict=False)):
        ctx.check_cancel()
        if p_end > p_start:
            ratio = (i + 1) / len(posts)
            ctx.set_progress(p_start + int(ratio * (p_end - p_start) * 0.85))

        chapters_info.append((post["title"], post["paragraphs"]))
        md_path = os.path.join(collection_dir, fname)

        if not rewrite and os.path.exists(md_path):
            skipped_posts += 1
            continue

        content_md = post["content_md"]
        if save_img and post["image_urls"]:
            prefix = f"{str(i + 1).zfill(pad_width)}_{post['safe_title'][:30]}"
            content_md, img_cnt = _download_collection_images(
                ctx, content_md, post["image_urls"], img_dir, prefix, post["blog_url"], web_session
            )
            saved_images += img_cnt

        with open(md_path, "w", encoding="utf-8") as f:
            if post["blog_url"]:
                f.write(f"## [{post['title']}]({post['blog_url']})\n\n")
            else:
                f.write(f"## {post['title']}\n\n")
            if post["public_time"]:
                f.write(f"> 作者：{author_name} | 发表时间：{post['public_time']}\n\n")
            f.write(content_md + "\n")

            if post["tags"]:
                f.write("\n---\n\n#### 标签\n\n")
                f.write(" ".join(f"[{tag}](https://www.lofter.com/tag/{quote(tag)})" for tag in post["tags"]))
                f.write("\n")

            nav_links = []
            if i > 0:
                nav_links.append(f"上一篇：[{posts[i - 1]['title']}](./{quote(filenames[i - 1])})")
            if i < len(posts) - 1:
                nav_links.append(f"下一篇：[{posts[i + 1]['title']}](./{quote(filenames[i + 1])})")
            if nav_links:
                f.write("\n---\n\n" + " | ".join(nav_links) + "\n")

        saved_posts += 1
        ctx.log(f"   💾 [{i + 1}/{len(posts)}] 已保存: {fname}")

    # 可选导出 EPUB
    metadata_list = [
        f"合集 ID: {collection_id}",
        f"作者: {author_name}",
        f"章节数: {len(posts)}",
    ]
    if collection_tags:
        metadata_list.append(f"标签: {', '.join(collection_tags)}")
    if description:
        metadata_list.append(f"简介: {description}")

    if export_epub:
        epub_path = os.path.join(collection_dir, f"{collection_name}.epub")
        safe_chapters = [(html_lib.escape(t), [html_lib.escape(p) for p in ps]) for t, ps in chapters_info]
        if generate_epub(
            html_lib.escape(raw_name),
            html_lib.escape(author_name),
            [],
            safe_chapters,
            [html_lib.escape(m) for m in metadata_list],
            epub_path,
            log=ctx.log,
        ):
            ctx.log(f"   📘 已导出 EPUB: {os.path.basename(epub_path)}")

    # 可选导出 PDF
    if export_pdf:
        pdf_path = os.path.join(collection_dir, f"{collection_name}.pdf")
        safe_chapters = [(html_lib.escape(t), [html_lib.escape(p) for p in ps]) for t, ps in chapters_info]
        html_doc = build_ao3_html(
            title=html_lib.escape(raw_name),
            author=html_lib.escape(author_name),
            work_url=f"https://www.lofter.com/collection/{collection_id}",
            metadata_list=[html_lib.escape(m) for m in metadata_list],
            content_parts=[],
            chapters_info=safe_chapters,
        )
        if save_ao3_pdf(html_doc, pdf_path, log=ctx.log):
            ctx.log(f"   📄 已导出 PDF: {os.path.basename(pdf_path)}")

    ctx.set_progress(p_end)

    collection_url = f"https://www.lofter.com/collection/{collection_id}"
    ctx.add_history(
        "article", collection_url, f"合集：{raw_name} ({len(posts)}篇)", author_name, collection_dir, "lofter"
    )

    summary = f"✅ 合集「{collection_name}」完成：新增 {saved_posts} 篇"
    if skipped_posts:
        summary += f"，跳过已存在 {skipped_posts} 篇"
    if saved_images:
        summary += f"，图片 {saved_images} 张"
    ctx.log(f"{summary} → {collection_dir}")

    return {
        "collection_name": collection_name,
        "saved_posts": saved_posts,
        "skipped_posts": skipped_posts,
        "saved_images": saved_images,
        "dir_path": collection_dir,
    }


def run_post_collection(ctx, params: dict) -> None:
    """运行 Lofter 合集下载任务（支持按合集 ID/链接批量下载或按作者全部合集下载）。"""
    mode = params.get("mode", "collection")
    order_str = params.get("order", "asc")
    order = 1 if order_str == "asc" else 0
    save_img = bool(params.get("save_img", True))
    rewrite = bool(params.get("rewrite", False))
    export_epub = bool(params.get("export_epub", False))
    export_pdf = bool(params.get("export_pdf", False))

    api_session = build_lofter_api_session(ctx.config)
    cookies = {ctx.config.get("login_key", ""): ctx.config.get("login_auth", "")}
    web_session = build_lofter_web_session(cookies)

    collection_ids: list[int] = []

    try:
        if mode == "author":
            author_input = (params.get("author_url") or "").strip()
            if not author_input and params.get("targets"):
                author_input = str(params["targets"][0]).strip()
            blog_domain = parse_author_domain(author_input)
            if not blog_domain:
                ctx.log("❌ 请提供有效的作者主页链接（如 https://用户名.lofter.com/）或作者 ID")
                return

            ctx.log(f"🔍 正在获取作者 {blog_domain} 的合集列表...")
            collections = fetch_author_collections(api_session, blog_domain, ctx=ctx)
            if not collections:
                ctx.log("⚠️ 未获取到该作者的合集（可能没有公开合集，或需要先在设置中配置登录 Cookie）")
                return

            for col in collections:
                cid = col.get("id") or col.get("collectionId")
                if cid:
                    collection_ids.append(int(cid))
            ctx.log(f"📚 共发现 {len(collection_ids)} 个合集，开始依次下载...")
        else:
            raw_targets = params.get("targets") or []
            collection_ids = parse_collection_ids(raw_targets)
            if not collection_ids:
                ctx.log(
                    "❌ 未能识别到有效的合集 ID 或合集链接（示例：20763900 或 https://www.lofter.com/collection/20763900）"
                )
                return
            ctx.log(f"🚀 开始合集下载任务，共 {len(collection_ids)} 个合集")

        total = len(collection_ids)
        for idx, cid in enumerate(collection_ids):
            ctx.check_cancel()
            if idx > 0:
                polite_sleep(ctx, 1.0, 2.0)
            p_start = int((idx / total) * 100)
            p_end = int(((idx + 1) / total) * 100)
            try:
                download_single_collection(
                    ctx,
                    cid,
                    api_session,
                    web_session,
                    order=order,
                    save_img=save_img,
                    rewrite=rewrite,
                    export_epub=export_epub,
                    export_pdf=export_pdf,
                    progress_range=(p_start, p_end),
                )
            except RateLimitError as e:
                ctx.log(f"❌ {e}")
                break
            except Exception as e:
                logger.warning("下载合集 %s 失败: %s", cid, e)
                ctx.log(f"   ⚠️ 合集 {cid} 下载失败: {e}")
                continue

        ctx.set_progress(100)
        ctx.log("🎉 合集下载任务全部结束")

    except RateLimitError as e:
        ctx.log(f"❌ {e}")
    except Exception as e:
        logger.exception("合集下载任务执行失败")
        ctx.log(f"❌ 合集下载失败: {e}")
