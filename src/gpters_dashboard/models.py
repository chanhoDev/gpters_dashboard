from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class DiscoveredPost:
    detail_url: str
    title: str
    cohort: str | None = None
    author_name: str | None = None
    published_at: str | None = None
    summary: str | None = None
    thumbnail_url: str | None = None
    tags: list[str] = field(default_factory=list)
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ListPageResult:
    posts: list[DiscoveredPost]
    next_page_url: str | None = None


@dataclass(slots=True)
class CasePost:
    source_url: str
    source_id: str | None
    cohort: str
    title: str
    author_name: str | None
    published_at: str | None
    summary: str | None
    content: str
    tags: list[str]
    thumbnail_url: str | None
    fetched_at: str
    content_hash: str
    status: str = "active"
    raw_metadata: dict[str, Any] = field(default_factory=dict)
    id: int | None = None


@dataclass(slots=True)
class LocalComment:
    case_post_id: int
    author_name: str
    content: str
    created_at: str
    id: int | None = None


@dataclass(slots=True)
class SyncRun:
    source_url: str
    target_cohort: str
    started_at: str
    finished_at: str
    discovered_count: int
    saved_count: int
    skipped_count: int
    failed_count: int
    status: str
    message: str | None = None
    id: int | None = None


@dataclass(slots=True)
class SyncResult:
    discovered_count: int
    saved_count: int
    skipped_count: int
    failed_count: int
    updated_count: int
    run: SyncRun
    details: list[dict[str, Any]] = field(default_factory=list)
    removed_count: int = 0
