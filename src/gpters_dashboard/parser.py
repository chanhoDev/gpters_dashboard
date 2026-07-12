from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any
from urllib.parse import parse_qs, urljoin, urlparse

from .html_tools import attr, find_all, first, node_text, normalize_whitespace, parse_html
from .models import CasePost, DiscoveredPost, ListPageResult

TARGET_COHORT_PATTERN = r"(\d{1,2}기)"


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat()


def _content_hash(*parts: str) -> str:
    hasher = sha256()
    for part in parts:
        hasher.update(part.encode("utf-8"))
        hasher.update(b"\0")
    return hasher.hexdigest()


def _extract_slug(url: str) -> str | None:
    parsed = urlparse(url)
    path = parsed.path.rstrip("/")
    if not path:
        return None
    return path.rsplit("/", 1)[-1] or None


def _find_cohort(text: str | None, fallback: str | None = None) -> str | None:
    if text:
        import re

        match = re.search(TARGET_COHORT_PATTERN, text)
        if match:
            return match.group(1)
    return fallback


@dataclass(slots=True)
class _Candidate:
    node: Any
    title: str
    detail_url: str | None
    cohort: str | None
    author_name: str | None
    published_at: str | None
    summary: str | None
    thumbnail_url: str | None
    tags: list[str]


def extract_posts_from_list_page(html: str, base_url: str) -> ListPageResult:
    root = parse_html(html)
    candidates = [node for node in find_all(root, "article") if any(
        cls in node.class_list() or node.get("data-cohort") is not None for cls in ("case-card", "post-card", "post", "entry", "card")
    )]
    if not candidates:
        candidates = [node for node in find_all(root, "article")]

    posts: list[DiscoveredPost] = []
    for node in candidates:
        link = first(node, "a[href]")
        href = attr(link, "href") if link else None
        title = normalize_whitespace(node_text(first(node, "h1")) or node_text(first(node, "h2")) or node_text(first(node, "h3")) or node_text(link))
        if not href or not title:
            continue
        meta_text = normalize_whitespace(node_text(node))
        cohort = attr(node, "data-cohort") or _find_cohort(meta_text)
        author = node_text(first(node, ".author")) or node_text(first(node, "[data-author]")) or None
        time_node = first(node, "time")
        published_at = attr(time_node, "datetime") or node_text(time_node) or None
        excerpt = node_text(first(node, ".case-card__excerpt")) or node_text(first(node, ".excerpt")) or None
        tags = [normalize_whitespace(node_text(tag)) for tag in find_all(node, ".tag") if normalize_whitespace(node_text(tag))]
        posts.append(
            DiscoveredPost(
                detail_url=urljoin(base_url, href),
                title=title,
                cohort=cohort,
                author_name=author,
                published_at=published_at,
                summary=excerpt,
                thumbnail_url=attr(first(node, "img"), "src") if first(node, "img") else None,
                tags=tags,
                raw_metadata={"source": "list-page"},
            )
        )

    next_link = first(root, 'a[rel="next"]') or first(root, "a.next")
    if not next_link:
        next_link = next((node for node in find_all(root, "a[href]") if normalize_whitespace(node_text(node)) in {"다음", "Next", ">", "›"}), None)
    next_page_url = urljoin(base_url, attr(next_link, "href")) if next_link and attr(next_link, "href") else None
    return ListPageResult(posts=posts, next_page_url=next_page_url)


def parse_detail_page(html: str, source_url: str, target_cohort: str) -> CasePost:
    root = parse_html(html)
    article = first(root, "article") or root
    title_node = first(article, "h1") or first(article, "h2") or first(article, "title")
    title = normalize_whitespace(node_text(title_node))
    author_name = node_text(first(article, ".author")) or None
    time_node = first(article, "time")
    published_at = attr(time_node, "datetime") or node_text(time_node) or None
    tags = [normalize_whitespace(node_text(tag)) for tag in find_all(article, ".tags li") if normalize_whitespace(node_text(tag))]
    if not tags:
        tags = [normalize_whitespace(node_text(tag)) for tag in find_all(article, ".tag") if normalize_whitespace(node_text(tag))]

    content_node = first(article, ".content") or first(article, "main") or article
    paragraphs = [normalize_whitespace(node_text(p)) for p in find_all(content_node, "p")]
    content = "\n".join(part for part in paragraphs if part)
    if not content:
        content = normalize_whitespace(node_text(content_node))
    summary = paragraphs[0] if paragraphs else None
    cohort = attr(article, "data-cohort") or _find_cohort(normalize_whitespace(node_text(article)), target_cohort) or target_cohort
    thumbnail_url = attr(first(article, "img"), "src") if first(article, "img") else None
    fetched_at = _now_iso()
    content_hash = _content_hash(title, author_name or "", published_at or "", content)

    return CasePost(
        source_url=source_url,
        source_id=_extract_slug(source_url),
        cohort=cohort,
        title=title,
        author_name=author_name,
        published_at=published_at,
        summary=summary,
        content=content,
        tags=tags,
        thumbnail_url=thumbnail_url,
        fetched_at=fetched_at,
        content_hash=content_hash,
        status="active",
        raw_metadata={"source": "detail-page"},
    )
