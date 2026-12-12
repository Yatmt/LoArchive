"""Lofter 单篇保存：图片 / 文章（含防限流会话复用、作者名缓存与移动端 API 回退）。"""

import json
import logging
import os
import re
import time

import requests
from lxml.html import etree

from ..errors import RateLimitError
from ..utils import filter_lofter_image_urls, guess_image_type, sanitize_filename
from .common import (
    LOFTER_IMG_PATTERN,
    build_lofter_api_session,
    build_lofter_web_session,
    download_file,
    lofter_request,
    polite_sleep,
    save_root,
    unique_file_path,
)
from .lofter_egg import build_egg_session, download_eggs_for_post, parse_post_ids

logger = logging.getLogger("loarchive.spider.single")

POST_DETAIL_API_URL = "https://api.lofter.com/oldapi/post/detail.api"


def extract_public_time(html: str) -> str:
    """从博客页面 HTML 提取发表时间（纯函数）。"""
    re_date = re.search(r"\d{4}[.\\\/-]\d{2}[.\\\/-]\d{2}", html)
    if re_date:
        return re_date.group(0).replace("\\", "-").replace(".", "-").replace("/", "-")
    return time.strftime("%Y-%m-%d")


def find_lofter_images(html: str) -> list:
    """从博客页面 HTML 提取并过滤图片链接（纯函数）。"""
    imgs_url = re.findall(LOFTER_IMG_PATTERN, html)
    return filter_lofter_image_urls(imgs_url)


def extract_article_text(blog_parse, blog_html: str, allow_full_fallback: bool = True) -> str:
    """按三级回退策略提取正文文本（纯函数）。

    allow_full_fallback=False 时不做整页 html2text 转换
    （作者文章批量提取时使用，避免纯图片博客产生整页噪音文本）。
    """
    content_text = ""

    # 方法1: 尝试获取文章主体
    content_elements = blog_parse.xpath("//div[contains(@class,'content')]//text()")
    if content_elements:
        content_text = "\n".join([t.strip() for t in content_elements if t.strip()])

    # 方法2: 如果方法1失败，尝试获取所有p标签
    if not content_text:
        p_elements = blog_parse.xpath("//article//p//text() | //div[@class='text']//p//text()")
        if p_elements:
            content_text = "\n\n".join([t.strip() for t in p_elements if t.strip()])

    # 方法3: 使用html2text转换
    if not content_text and allow_full_fallback:
        import html2text

        try:
            h = html2text.HTML2Text()
            h.ignore_links = True
            h.ignore_images = True
            content_text = h.handle(blog_html)
            # 清理一些无用内容
            content_text = re.sub(r"\n{3,}", "\n\n", content_text)
        except Exception as e:
            logger.warning("html2text 整页转换失败: %s", e)
            content_text = "无法解析正文内容"

    return content_text


def extract_title(blog_parse) -> str:
    """提取文章标题（纯函数）。"""
    title_path = blog_parse.xpath("//h2//text()")
    if title_path:
        return title_path[0].strip()
    return ""


def extract_author_name_from_html(blog_html: str) -> str:
    """尽量直接从博客页面 HTML 中提取作者名，避免每次额外请求 /view 触发限流。"""
    if not blog_html:
        return ""
    try:
        tree = etree.HTML(blog_html)
    except Exception:
        return ""
    if tree is None:
        return ""

    for xpath in ("//h1//a/text()", "//meta[@name='author']/@content"):
        nodes = tree.xpath(xpath)
        if nodes:
            name = str(nodes[0]).strip()
            if name:
                return name

    title_nodes = tree.xpath("//title/text()")
    if title_nodes:
        page_title = str(title_nodes[0]).strip()
        # Lofter 帖子页标题常见格式为 "文章标题-作者名" 或 "作者名"
        if "-" in page_title:
            candidate = page_title.rsplit("-", 1)[-1].strip()
            if candidate and candidate.lower() != "lofter":
                return candidate
    return ""


def _extract_author_ip(blog_url: str) -> str:
    match = re.search(r"https?://([^/]+)\.lofter\.com/", blog_url)
    return match.group(1) if match else "unknown"


def fetch_post_via_api(
    blog_url: str,
    api_session: requests.Session,
    ctx=None,
) -> dict | None:
    """通过 Lofter 移动端 detail.api 获取单篇内容（网页触发 rate-limiting 时的回退）。"""
    post_id, blog_id = parse_post_ids(blog_url)
    if post_id is None or blog_id is None:
        return None

    payload = (
        f"targetblogid={blog_id}&supportposttypes=1%2C2%2C3%2C4%2C5%2C6"
        f"&offset=0&requestType=1&postdigestnew=1&postid={post_id}"
        f"&blogId={blog_id}&checkpwd=1&needgetpoststat=1"
    )
    response = lofter_request(
        api_session,
        "POST",
        POST_DETAIL_API_URL,
        ctx=ctx,
        params={"product": "lofter-android-7.6.12"},
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        max_retries=2,
        backoff_base=3.0,
    )
    if response.status_code != 200:
        return None
    try:
        data = response.json().get("response") or {}
    except ValueError:
        return None
    posts = data.get("posts") or []
    if not posts:
        return None

    entry = posts[0]
    post = entry.get("post") or {}
    blog_info = post.get("blogInfo") or entry.get("blogInfo") or {}
    author_name = blog_info.get("blogNickName") or "未知作者"
    author_ip = blog_info.get("blogName") or _extract_author_ip(blog_url)

    publish_ts = post.get("publishTime")
    if publish_ts:
        public_time = time.strftime("%Y-%m-%d", time.localtime(int(publish_ts) / 1000))
    else:
        public_time = time.strftime("%Y-%m-%d")

    title = (post.get("title") or post.get("noticeLinkTitle") or "").strip()
    raw_content = post.get("content") or ""

    images: list[str] = []
    photo_links = post.get("photoLinks")
    if photo_links:
        try:
            parsed_photos = json.loads(photo_links) if isinstance(photo_links, str) else photo_links
            for item in parsed_photos or []:
                url = (item.get("raw") or item.get("orign") or "").split("?imageView")[0]
                if url and url not in images:
                    images.append(url)
        except Exception:
            logger.debug("解析移动端 API photoLinks 失败")
    for inline_url in find_lofter_images(raw_content):
        if inline_url not in images:
            images.append(inline_url)

    # 将 HTML 正文转换为纯文本
    content_text = ""
    if raw_content:
        import html2text

        try:
            h = html2text.HTML2Text()
            h.ignore_links = True
            h.ignore_images = True
            content_text = re.sub(r"\n{3,}", "\n\n", h.handle(raw_content)).strip()
        except Exception:
            content_text = raw_content

    return {
        "title": title,
        "content_text": content_text,
        "images": images,
        "author_name": author_name,
        "author_ip": author_ip,
        "public_time": public_time,
    }


def fetch_blog_context(
    blog_url: str,
    cookies: dict,
    session: requests.Session | None = None,
    author_cache: dict[str, str] | None = None,
    ctx=None,
):
    """获取博客页面与作者信息，返回 (blog_html, author_name, author_ip, public_time)。"""
    active_session = session if session is not None else build_lofter_web_session(cookies)
    referer = blog_url.split("/post")[0] + "/" if "/post" in blog_url else "https://www.lofter.com/"

    resp = lofter_request(active_session, "GET", blog_url, ctx=ctx, headers={"Referer": referer})
    blog_html = resp.content.decode("utf-8", errors="replace")

    author_ip = _extract_author_ip(blog_url)
    author_name = ""
    if author_cache is not None and author_ip in author_cache:
        author_name = author_cache[author_ip]

    if not author_name:
        author_name = extract_author_name_from_html(blog_html)

    if not author_name:
        # 仅在帖子页未能提取到作者名时才请求 /view，减少一半网页请求量
        polite_sleep(ctx, 0.6, 1.2)
        author_view_url = blog_url.split("/post")[0] + "/view"
        try:
            view_resp = lofter_request(active_session, "GET", author_view_url, ctx=ctx, headers={"Referer": referer})
            author_view_html = view_resp.content.decode("utf-8", errors="replace")
            author_view_parse = etree.HTML(author_view_html)
            author_name = author_view_parse.xpath("//h1/a/text()")[0].strip()
        except RateLimitError:
            # /view 触发限流时不必中断当前帖子，按未知作者继续
            logger.debug("请求作者 /view 触发限流 %s，退化为未知作者", author_view_url)
            author_name = "未知作者"
        except Exception:
            logger.debug("未从作者主页提取到作者名 %s，按未知作者处理", blog_url)
            author_name = "未知作者"

    if author_cache is not None and author_name and author_name != "未知作者":
        author_cache[author_ip] = author_name

    public_time = extract_public_time(blog_html)
    return blog_html, author_name, author_ip, public_time


def run_single_img(ctx, params: dict) -> None:
    """运行单篇图片爬取任务。"""
    urls = params.get("urls", [])
    if not urls:
        ctx.log("❌ 没有提供链接")
        return

    ctx.log(f"🚀 开始单篇图片爬取，共 {len(urls)} 个链接")

    login_key = ctx.config["login_key"]
    login_auth = ctx.config["login_auth"]
    cookies = {login_key: login_auth}
    web_session = build_lofter_web_session(cookies)
    api_session = build_lofter_api_session(ctx.config)
    egg_session = build_egg_session(ctx.config)
    author_cache: dict[str, str] = {}

    # 确保目录存在
    dir_path = os.path.join(save_root(ctx), "img/this")
    if not os.path.exists(dir_path):
        os.makedirs(dir_path)

    all_imgs_info = []

    # 解析每个博客
    for idx, blog_url in enumerate(urls):
        ctx.check_cancel()
        blog_url = blog_url.strip()
        if not blog_url:
            continue

        if idx > 0:
            polite_sleep(ctx, 1.2, 2.4)

        ctx.set_progress(int((idx / len(urls)) * 50))
        ctx.log(f"📖 [{idx + 1}/{len(urls)}] 解析博客: {blog_url}")

        try:
            try:
                blog_html, author_name, author_ip, public_time = fetch_blog_context(
                    blog_url, cookies, session=web_session, author_cache=author_cache, ctx=ctx
                )
                filtered_imgs = find_lofter_images(blog_html)
            except RateLimitError:
                ctx.log("   ⚠️ 网页端触发限流，尝试切换移动端 API 回退获取...")
                api_post = fetch_post_via_api(blog_url, api_session, ctx=ctx)
                if api_post is None:
                    raise
                author_name = api_post["author_name"]
                author_ip = api_post["author_ip"]
                public_time = api_post["public_time"]
                filtered_imgs = api_post["images"]

            ctx.log(f"   找到 {len(filtered_imgs)} 张图片")

            # 整理图片信息
            for img_idx, img_url in enumerate(filtered_imgs):
                img_type = guess_image_type(img_url)
                author_name_safe = sanitize_filename(author_name)

                pic_name = f"{author_name_safe}[{author_ip}] {public_time}({img_idx + 1}).{img_type}"
                all_imgs_info.append(
                    {
                        "img_url": img_url,
                        "pic_name": pic_name,
                        "referer": blog_url.split("post")[0],
                    }
                )

            # 顺带下载该帖已解锁的彩蛋（正文入 article/this，图片入 img/this）
            download_eggs_for_post(
                ctx,
                blog_url,
                text_dir=os.path.join(save_root(ctx), "article/this"),
                image_dir=dir_path,
                session=egg_session,
            )

        except RateLimitError as e:
            ctx.log(f"❌ {e}")
            break
        except Exception as e:
            logger.warning("解析博客失败 %s: %s", blog_url, e)
            ctx.log(f"   ⚠️ 解析失败: {str(e)}")
            continue

    ctx.log(f"📷 共获取到 {len(all_imgs_info)} 张图片，开始下载...")

    # 下载图片
    saved_count = 0
    for idx, img_info in enumerate(all_imgs_info):
        ctx.check_cancel()
        ctx.set_progress(50 + int((idx / len(all_imgs_info)) * 50))

        pic_url = img_info["img_url"]
        pic_name = img_info["pic_name"]
        img_path = unique_file_path(dir_path, pic_name)

        try:
            download_file(pic_url, img_path, referer=img_info.get("referer", ""), session=web_session, ctx=ctx)
            saved_count += 1
            ctx.log(f"   💾 [{idx + 1}/{len(all_imgs_info)}] 已保存: {os.path.basename(img_path)}")

        except Exception as e:
            logger.warning("下载图片失败 %s: %s", pic_url, e)
            ctx.log(f"   ⚠️ 下载失败: {pic_name} - {str(e)}")

        if idx % 3 == 2:
            polite_sleep(ctx, 0.4, 0.9)

    # 记录到下载历史（按博客URL去重）
    if saved_count > 0:
        ctx.add_history("image", urls[0], f"{saved_count}张图片", "批量下载", dir_path, "lofter")

    ctx.log(f"✅ 图片保存完成！共保存 {saved_count} 张图片到 {dir_path}")


def run_single_txt(ctx, params: dict) -> None:
    """运行单篇文章爬取任务。"""
    urls = params.get("urls", [])
    if not urls:
        ctx.log("❌ 没有提供链接")
        return

    ctx.log(f"🚀 开始单篇文章爬取，共 {len(urls)} 个链接")

    login_key = ctx.config["login_key"]
    login_auth = ctx.config["login_auth"]
    cookies = {login_key: login_auth}
    web_session = build_lofter_web_session(cookies)
    api_session = build_lofter_api_session(ctx.config)
    egg_session = build_egg_session(ctx.config)
    author_cache: dict[str, str] = {}

    # 确保目录存在
    dir_path = os.path.join(save_root(ctx), "article/this")
    if not os.path.exists(dir_path):
        os.makedirs(dir_path)

    saved_count = 0

    for idx, blog_url in enumerate(urls):
        ctx.check_cancel()
        blog_url = blog_url.strip()
        if not blog_url:
            continue

        if idx > 0:
            polite_sleep(ctx, 1.2, 2.4)

        ctx.set_progress(int((idx / len(urls)) * 100))
        ctx.log(f"📖 [{idx + 1}/{len(urls)}] 解析博客: {blog_url}")

        try:
            try:
                blog_html, author_name, author_ip, public_time = fetch_blog_context(
                    blog_url, cookies, session=web_session, author_cache=author_cache, ctx=ctx
                )
                blog_parse = etree.HTML(blog_html)
                title = extract_title(blog_parse)
                content_text = extract_article_text(blog_parse, blog_html)
            except RateLimitError:
                ctx.log("   ⚠️ 网页端触发限流，尝试切换移动端 API 回退获取...")
                api_post = fetch_post_via_api(blog_url, api_session, ctx=ctx)
                if api_post is None:
                    raise
                author_name = api_post["author_name"]
                author_ip = api_post["author_ip"]
                public_time = api_post["public_time"]
                title = api_post["title"]
                content_text = api_post["content_text"]

            # 构建文章
            article_head = (
                f"{title if title else '无标题'} by {author_name}[{author_ip}]\n"
                f"发表时间：{public_time}\n原文链接：{blog_url}"
            )
            article = article_head + "\n\n" + "=" * 50 + "\n\n" + content_text

            # 生成文件名
            if title:
                file_name = f"{title} by {author_name}.txt"
            else:
                file_name = f"{author_name} {public_time}.txt"

            # 清理文件名中的非法字符
            file_name = sanitize_filename(file_name)

            # 保存文件
            file_path = unique_file_path(dir_path, file_name)
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(article)

            saved_count += 1
            ctx.log(f"   💾 已保存: {os.path.basename(file_path)}")
            ctx.add_history(
                "article", blog_url, title or f"{author_name} {public_time}", author_name, file_path, "lofter"
            )

            # 顺带下载该帖已解锁的彩蛋（正文与图片分别入 article/this 与 img/this）
            download_eggs_for_post(
                ctx,
                blog_url,
                text_dir=dir_path,
                image_dir=os.path.join(save_root(ctx), "img/this"),
                session=egg_session,
            )

        except RateLimitError as e:
            ctx.log(f"❌ {e}")
            break
        except Exception as e:
            logger.warning("保存文章失败 %s: %s", blog_url, e)
            ctx.log(f"   ⚠️ 保存失败: {str(e)}")
            continue

    ctx.log(f"✅ 文章保存完成！共保存 {saved_count} 篇文章到 {dir_path}")
