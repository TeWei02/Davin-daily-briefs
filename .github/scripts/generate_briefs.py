#!/usr/bin/env python3
"""Davin Daily Briefs — 每日技術與商業摘要產生器（只用 Python 標準庫）。

用法：
    python3 .github/scripts/generate_briefs.py              # 抓取來源 → 產生今日摘要 → 重建索引
    python3 .github/scripts/generate_briefs.py --index-only # 只重建 archive.json（不動內容）
    python3 .github/scripts/generate_briefs.py --date 2026-12-01

設計原則：
    1. 單一來源失敗不影響整體，任何網路錯誤都只印警告。
    2. 內容無變化時不寫檔，避免 GitHub Actions 產生空提交。
    3. 抓不到任何內容時不建立空檔案，直接跳過。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from xml.etree import ElementTree as ET

TZ = timezone(timedelta(hours=8))
ROOT = Path(__file__).resolve().parents[2]

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) DavinDailyBriefs/2.0 "
    "(+https://github.com/TeWei02/Davin-daily-briefs)"
)

# 來源清單：section 決定歸入「技術」或「商業」段落
FEEDS = [
    {"name": "Hacker News", "url": "https://hnrss.org/frontpage?points=100", "section": "tech"},
    {"name": "Ars Technica", "url": "https://feeds.arstechnica.com/arstechnica/index", "section": "tech"},
    {"name": "The Verge", "url": "https://www.theverge.com/rss/index.xml", "section": "tech"},
    {"name": "TechCrunch", "url": "https://techcrunch.com/feed/", "section": "business"},
    {"name": "INSIDE", "url": "https://www.inside.com.tw/feed/rss", "section": "business"},
]

SECTION_TITLES = {"tech": "技術", "business": "商業"}
SECTION_ORDER = ("tech", "business")
MAX_PER_SECTION = 8
MAX_PER_SOURCE = 3
TIMEOUT = 25
SUMMARY_LIMIT = 140

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"[\s\u3000]+")


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def strip_feed_noise(text: str) -> str:
    """移除 Hacker News RSS 塞在 description 裡的樣板文字。"""
    text = re.sub(r"(Article|Comments) URL:\s*\S+", "", text)
    text = re.sub(r"Points:\s*\d+", "", text)
    text = re.sub(r"#?\s*Comments:\s*\d+", "", text)
    return WS_RE.sub(" ", text).strip()


def clean_text(value: str | None, drop_noise: bool = False) -> str:
    if not value:
        return ""
    text = TAG_RE.sub(" ", value)
    text = (
        text.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
        .replace("&apos;", "'")
        .replace("&hellip;", "…")
        .replace("&mdash;", "—")
        .replace("&ndash;", "–")
    )
    text = WS_RE.sub(" ", text).strip()
    if drop_noise:
        text = strip_feed_noise(text)
        # 清乾淨後若只剩標點或空白，視為沒有摘要
        if not re.search(r"[0-9A-Za-z\u4e00-\u9fff]", text):
            return ""
    if len(text) > SUMMARY_LIMIT:
        text = text[:SUMMARY_LIMIT].rstrip() + "…"
    return text


def first_item_title(text: str, fallback: str = "摘要") -> str:
    """從摘要檔中取出第一則條目的標題，作為歸檔清單的顯示標題。"""
    for line in text.splitlines():
        match = re.match(r"^-\s+\[(.+?)\]\((.+?)\)", line)
        if match:
            return match.group(1).strip()
    return fallback


def fetch(url: str) -> bytes | None:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            if resp.status != 200:
                log(f"  ! {url} 回傳 HTTP {resp.status}")
                return None
            return resp.read()
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
        log(f"  ! {url} 抓取失敗：{exc}")
        return None


def child_text(node: ET.Element, *names: str) -> str:
    for child in node:
        if local_name(child.tag) in names:
            return (child.text or "").strip()
    return ""


def child_link(node: ET.Element) -> str:
    fallback = ""
    for child in node:
        if local_name(child.tag) != "link":
            continue
        href = child.attrib.get("href")
        rel = child.attrib.get("rel", "alternate")
        if href:
            if rel == "alternate" and not fallback:
                fallback = href
            elif not fallback:
                fallback = href
        elif (child.text or "").strip():
            return (child.text or "").strip()
    return fallback


def parse_datetime(value: str) -> datetime | None:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TZ)


def parse_feed(raw: bytes, feed: dict) -> list[dict]:
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        log(f"  ! {feed['name']} XML 解析失敗：{exc}")
        return []

    items = []
    for node in root.iter():
        name = local_name(node.tag)
        if name not in ("item", "entry"):
            continue
        title = clean_text(child_text(node, "title"))
        link = child_link(node)
        if not title or not link:
            continue
        published = parse_datetime(child_text(node, "pubdate", "published", "updated", "date"))
        summary = clean_text(
            child_text(node, "description", "summary", "content"), drop_noise=True
        )
        items.append(
            {
                "title": title,
                "link": link,
                "source": feed["name"],
                "section": feed["section"],
                "published": published,
                "time": published.strftime("%H:%M") if published else "",
                "summary": summary,
            }
        )
    return items


def dedupe_key(item: dict) -> str:
    link = item["link"].split("?", 1)[0].rstrip("/").lower()
    return link or item["title"].lower()


def collect(target_date) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {key: [] for key in SECTION_ORDER}
    seen: set[str] = set()

    for feed in FEEDS:
        log(f"→ 抓取 {feed['name']}")
        raw = fetch(feed["url"])
        if not raw:
            continue
        parsed = parse_feed(raw, feed)
        kept = 0
        for item in parsed:
            key = dedupe_key(item)
            if key in seen:
                continue
            seen.add(key)
            grouped[item["section"]].append(item)
            kept += 1
        log(f"  ✓ {feed['name']} 取得 {len(parsed)} 則（新增 {kept}）")

    for key, items in grouped.items():
        items.sort(key=lambda it: it["published"] or datetime.now(TZ), reverse=True)
        per_source: dict[str, int] = {}
        trimmed: list[dict] = []
        for item in items:
            used = per_source.get(item["source"], 0)
            if used >= MAX_PER_SOURCE:
                continue
            per_source[item["source"]] = used + 1
            trimmed.append(item)
        grouped[key] = trimmed[:MAX_PER_SECTION]
    return grouped


def render_markdown(date_str: str, grouped: dict[str, list[dict]]) -> str:
    total = sum(len(v) for v in grouped.values())
    sources = sorted({it["source"] for v in grouped.values() for it in v})

    lines = [f"# {date_str} 技術與商業摘要", ""]
    lines.append(f"> 自動彙整 · {len(sources)} 個來源 · 共 {total} 則")
    lines.append("")

    for key in SECTION_ORDER:
        items = grouped.get(key) or []
        if not items:
            continue
        lines.append(f"## {SECTION_TITLES[key]}")
        lines.append("")
        for it in items:
            stamp = f" · {it['time']}" if it["time"] else ""
            lines.append(f"- [{it['title']}]({it['link']}) — *{it['source']}*{stamp}")
            if it["summary"]:
                lines.append(f"  > {it['summary']}")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append(
        f"<sub>由 GitHub Actions 於 {datetime.now(TZ).strftime('%Y-%m-%d %H:%M')}（UTC+8）自動產生</sub>"
    )
    lines.append("")
    return "\n".join(lines)


def write_if_changed(path: Path, text: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def rebuild_index() -> bool:
    entries = []
    for md in sorted(ROOT.glob("[0-9][0-9][0-9][0-9]/*/*.md")):
        stem = md.stem
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", stem):
            continue
        text = md.read_text(encoding="utf-8", errors="replace")
        count = sum(1 for line in text.splitlines() if line.startswith("- ["))
        entries.append(
            {
                "date": stem,
                "path": md.relative_to(ROOT).as_posix(),
                "title": first_item_title(text),
                "items": count,
            }
        )

    entries.sort(key=lambda e: e["date"], reverse=True)
    payload = {
        "updated": datetime.now(TZ).isoformat(timespec="seconds"),
        "count": len(entries),
        "entries": entries,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    changed = write_if_changed(ROOT / "archive.json", text)
    log(f"索引：{len(entries)} 篇（{'已更新' if changed else '無變化'}）")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description="產生每日技術與商業摘要")
    parser.add_argument("--index-only", action="store_true", help="只重建 archive.json")
    parser.add_argument("--date", default=None, help="指定日期 YYYY-MM-DD，預設今天（UTC+8）")
    args = parser.parse_args()

    if args.index_only:
        rebuild_index()
        return 0

    if args.date:
        target = datetime.strptime(args.date, "%Y-%m-%d").date()
    else:
        target = datetime.now(TZ).date()

    date_str = target.isoformat()
    log(f"=== 開始產生 {date_str} 摘要 ===")

    grouped = collect(target)
    total = sum(len(v) for v in grouped.values())

    if total == 0:
        log("⚠ 所有來源均未取得內容，不建立空摘要。")
        rebuild_index()
        return 0

    md_path = ROOT / f"{target.year}" / f"{target.month:02d}" / f"{date_str}.md"
    wrote = write_if_changed(md_path, render_markdown(date_str, grouped))
    log(f"{'已寫入' if wrote else '內容未變更'}: {md_path.relative_to(ROOT)}（{total} 則）")

    rebuild_index()
    log("=== 完成 ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
