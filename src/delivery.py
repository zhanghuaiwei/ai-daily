"""Deliver the daily Markdown articles to WeChat through ServerChan Turbo."""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .editions import EDITIONS, edition_filenames, edition_title_prefix
from .fetcher import SSL_CONTEXT
from .renderer import PREVIEW_MARKER, unescape_markdown_text
from .safety import clean_plain_text
from .settings import load_dotenv

log = logging.getLogger(__name__)
SERVERCHAN_ENDPOINT = "https://sctapi.ftqq.com/{sendkey}.send"
_SENDKEY_RE = re.compile(r"^[A-Za-z0-9._-]{12,200}$")
_TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def strip_internal_comments(markdown: str) -> str:
    """Remove hidden source metadata before the article leaves this repository."""
    return _HTML_COMMENT_RE.sub("", markdown).strip()


class DeliveryError(RuntimeError):
    """A redacted delivery failure safe to print in CI logs."""


def article_title(markdown: str) -> str:
    match = _TITLE_RE.search(markdown)
    title = unescape_markdown_text(match.group(1)) if match else ""
    return clean_plain_text(title, 80) or "AI 每日热门话题"


def article_preview(markdown: str) -> str:
    """Use the opening paragraph, skipping headings and legacy digest scaffolding."""
    for line in strip_internal_comments(markdown).splitlines():
        line = line.strip()
        if line and line != "---" and not line.startswith(("#", "> **导读**")):
            text = clean_plain_text(unescape_markdown_text(line), 121)
            return text[:119] + "…" if len(text) > 120 else text
    return article_title(markdown)


def _load_articles(
    day_dir: Path, only: list[str] | None, failures: list[str]
) -> list[tuple[Path, str]]:
    """Select before reading. A damaged or missing file cannot block the other slots."""
    if day_dir.is_symlink():
        raise DeliveryError("不允许通过符号链接读取当日目录")
    wanted = None if only is None else {name.strip() for name in only if name.strip()}
    if wanted == set():
        raise DeliveryError("指定推送的文件名为空")
    loaded = []
    for edition in EDITIONS:
        for filename in edition_filenames(edition):
            if wanted is not None and filename not in wanted:
                continue
            path = day_dir / filename
            if path.is_symlink():
                failures.append(f"{filename}: 不允许推送符号链接")
            elif not path.is_file():
                if wanted is not None:
                    failures.append(f"{filename}: 请求推送的文章不存在")
            else:
                try:
                    markdown = path.read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    failures.append(f"{filename}: 无法读取当日 Markdown 文章")
                    continue
                if PREVIEW_MARKER in markdown:
                    failures.append(f"{filename}: 预览稿不可推送")
                elif not _article_body(markdown):
                    failures.append(f"{filename}: 当日 Markdown 文章为空或缺少正文")
                else:
                    loaded.append((path, markdown))
    if wanted:
        known = {name for edition in EDITIONS for name in edition_filenames(edition)}
        if unknown := wanted - known:
            raise DeliveryError("无法识别的推送文件名: " + "、".join(sorted(unknown)))
    if not loaded:
        raise DeliveryError("；".join(failures) or "找不到当日 Markdown 文章")
    return loaded


def load_daily_markdowns(day_dir: Path, only: list[str] | None = None) -> list[tuple[Path, str]]:
    """Read and validate all requested files without starting delivery."""
    failures: list[str] = []
    loaded = _load_articles(day_dir, only, failures)
    if failures:
        raise DeliveryError("；".join(failures))
    return loaded


def _article_body(markdown: str) -> str:
    body = strip_internal_comments(markdown)
    if match := _TITLE_RE.match(body):
        body = body[match.end():].lstrip()
    return body


def send_to_wechat(
    title: str,
    markdown: str,
    sendkey: str | None = None,
    timeout: int = 20,
) -> dict:
    key = (sendkey or os.environ.get("WECHAT_SENDKEY", "")).strip()
    if not _SENDKEY_RE.fullmatch(key):
        raise DeliveryError("WECHAT_SENDKEY 未配置或格式无效")
    payload = urlencode({
        "title": clean_plain_text(title, 80),
        "desp": markdown,
        "short": article_preview(markdown),
    }).encode()
    request = Request(
        SERVERCHAN_ENDPOINT.format(sendkey=key),
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded; charset=utf-8"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout, context=SSL_CONTEXT) as response:  # noqa: S310
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as err:
        raise DeliveryError(f"微信推送返回 HTTP {err.code}") from None
    except (OSError, HTTPException, json.JSONDecodeError, UnicodeDecodeError) as err:
        raise DeliveryError(f"微信推送网络或响应异常: {type(err).__name__}") from None
    if not isinstance(result, dict) or result.get("code") != 0:
        # The remote service can echo the request URL, which contains the SendKey.
        code = result.get("code") if isinstance(result, dict) else None
        raise DeliveryError(f"微信推送失败，服务错误码 {code if isinstance(code, int) else '未知'}")
    return result


def deliver_daily_markdown(
    day_dir: Path, sendkey: str | None = None, only: list[str] | None = None,
    *, require_all: bool = False,
) -> dict:
    """Send every requested edition article present; no quality score can block delivery.

    每篇独立尝试、互不拖垮：部分成功时返回成功映射并记录失败日志，
    CLI 启用 require_all，等其他文章都尝试后再报告部分失败。
    """
    delivered: dict[str, dict] = {}
    failures: list[str] = []
    for path, markdown in _load_articles(day_dir, only, failures):
        title = f"{edition_title_prefix(path.name)}{article_title(markdown)}"
        try:
            delivered[path.name] = send_to_wechat(title, _article_body(markdown), sendkey=sendkey)
        except DeliveryError as err:
            failures.append(f"{path.name}: {err}")
    if failures:
        detail = "；".join(failures)
        if require_all or not delivered:
            raise DeliveryError(f"已成功 {len(delivered)} 篇。失败项为 {detail}")
        log.warning("微信投递失败 %s", detail)
    return delivered


def main() -> int:
    parser = argparse.ArgumentParser(description="把当日 Markdown 文章推送到个人微信")
    parser.add_argument("--day-dir", type=Path, required=True)
    parser.add_argument(
        "--only",
        default=None,
        help="只推送指定文件名（逗号分隔，如 application.md）；不传则推送目录下全部线路文章",
    )
    args = parser.parse_args()
    load_dotenv()
    only = args.only.split(",") if args.only is not None else None
    try:
        delivered = deliver_daily_markdown(args.day_dir, only=only, require_all=True)
        print(f"已推送 {len(delivered)} 篇 Markdown 文章到个人微信")
        return 0
    except DeliveryError as err:
        print(f"微信投递失败：{err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
