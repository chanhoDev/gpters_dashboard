from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .models import CasePost, LocalComment, SyncRun

SCHEMA = """
CREATE TABLE IF NOT EXISTS case_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_url TEXT NOT NULL UNIQUE,
    source_id TEXT,
    cohort TEXT NOT NULL,
    title TEXT NOT NULL,
    author_name TEXT,
    published_at TEXT,
    summary TEXT,
    content TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    thumbnail_url TEXT,
    fetched_at TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    raw_metadata_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_case_posts_cohort ON case_posts(cohort);
CREATE INDEX IF NOT EXISTS idx_case_posts_published_at ON case_posts(published_at);
CREATE INDEX IF NOT EXISTS idx_case_posts_fetched_at ON case_posts(fetched_at);

CREATE TABLE IF NOT EXISTS local_comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_post_id INTEGER NOT NULL,
    author_name TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(case_post_id) REFERENCES case_posts(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_local_comments_case_post_id ON local_comments(case_post_id, id);

CREATE TABLE IF NOT EXISTS sync_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_url TEXT NOT NULL,
    target_cohort TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    discovered_count INTEGER NOT NULL,
    saved_count INTEGER NOT NULL,
    skipped_count INTEGER NOT NULL,
    failed_count INTEGER NOT NULL,
    status TEXT NOT NULL,
    message TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_sync_runs_started_at ON sync_runs(started_at);
"""


class CaseRepository:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _init_schema(self) -> None:
        with self._connection() as connection:
            connection.executescript(SCHEMA)

    @staticmethod
    def _json(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, sort_keys=True)

    @staticmethod
    def _row_to_case(row: sqlite3.Row) -> CasePost:
        return CasePost(
            id=row["id"],
            source_url=row["source_url"],
            source_id=row["source_id"],
            cohort=row["cohort"],
            title=row["title"],
            author_name=row["author_name"],
            published_at=row["published_at"],
            summary=row["summary"],
            content=row["content"],
            tags=json.loads(row["tags_json"]),
            thumbnail_url=row["thumbnail_url"],
            fetched_at=row["fetched_at"],
            content_hash=row["content_hash"],
            status=row["status"],
            raw_metadata=json.loads(row["raw_metadata_json"]),
        )

    @staticmethod
    def _row_to_local_comment(row: sqlite3.Row) -> LocalComment:
        return LocalComment(
            id=row["id"],
            case_post_id=row["case_post_id"],
            author_name=row["author_name"],
            content=row["content"],
            created_at=row["created_at"],
        )

    @staticmethod
    def _row_to_sync_run(row: sqlite3.Row) -> SyncRun:
        return SyncRun(
            id=row["id"],
            source_url=row["source_url"],
            target_cohort=row["target_cohort"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            discovered_count=row["discovered_count"],
            saved_count=row["saved_count"],
            skipped_count=row["skipped_count"],
            failed_count=row["failed_count"],
            status=row["status"],
            message=row["message"],
        )

    def upsert(self, post: CasePost) -> bool:
        created = False
        with self._connection() as connection:
            row = connection.execute("SELECT id FROM case_posts WHERE source_url = ?", (post.source_url,)).fetchone()
            created = row is None
            connection.execute(
                """
                INSERT INTO case_posts (
                    source_url, source_id, cohort, title, author_name, published_at, summary,
                    content, tags_json, thumbnail_url, fetched_at, content_hash, status,
                    raw_metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, COALESCE((SELECT created_at FROM case_posts WHERE source_url = ?), CURRENT_TIMESTAMP), CURRENT_TIMESTAMP)
                ON CONFLICT(source_url) DO UPDATE SET
                    source_id=excluded.source_id,
                    cohort=excluded.cohort,
                    title=excluded.title,
                    author_name=excluded.author_name,
                    published_at=excluded.published_at,
                    summary=excluded.summary,
                    content=excluded.content,
                    tags_json=excluded.tags_json,
                    thumbnail_url=excluded.thumbnail_url,
                    fetched_at=excluded.fetched_at,
                    content_hash=excluded.content_hash,
                    status=excluded.status,
                    raw_metadata_json=excluded.raw_metadata_json,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (
                    post.source_url,
                    post.source_id,
                    post.cohort,
                    post.title,
                    post.author_name,
                    post.published_at,
                    post.summary,
                    post.content,
                    self._json(post.tags),
                    post.thumbnail_url,
                    post.fetched_at,
                    post.content_hash,
                    post.status,
                    self._json(post.raw_metadata),
                    post.source_url,
                ),
            )
        return created

    @staticmethod
    def _normalize_terms(query: str) -> list[str]:
        import shlex
        import re

        pieces: list[str] = []
        try:
            pieces = shlex.split(query)
        except ValueError:
            pieces = query.split()
        terms: list[str] = []
        for piece in pieces:
            cleaned = re.sub(r"\s+", " ", piece.strip()).strip('"\'')
            if cleaned:
                terms.append(cleaned.lower())
        return terms

    @staticmethod
    def _matches_filters(
        row: sqlite3.Row,
        *,
        tag: str | None,
        from_date: str | None,
        to_date: str | None,
        category: str | None = None,
        cohort: str = '22기',
    ) -> bool:
        tag_values = json.loads(row["tags_json"])
        tags = set(tag_values)
        if tag and tag not in tags:
            return False
        if category and CaseRepository._derive_category_label(tag_values, cohort) != category:
            return False
        published_at = row["published_at"] or row["fetched_at"]
        if from_date and published_at and published_at[:10] < from_date:
            return False
        if to_date and published_at and published_at[:10] > to_date:
            return False
        return True

    @staticmethod
    def _relevance_score(row: sqlite3.Row, terms: list[str]) -> int:
        haystacks = [
            row["title"] or "",
            row["author_name"] or "",
            row["summary"] or "",
            row["content"] or "",
            row["tags_json"] or "",
            row["source_url"] or "",
        ]
        score = 0
        for term in terms:
            term_score = 0
            for text in haystacks:
                term_score += text.lower().count(term)
            if term_score == 0:
                return -1
            score += term_score
        return score

    def list_cases(
        self,
        *,
        query: str = "",
        cohort: str | None = None,
        category: str | None = None,
        tag: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
        limit: int = 10,
        offset: int = 0,
        sort: str = "recent",
    ) -> list[CasePost]:
        with self._connection() as connection:
            rows = connection.execute("SELECT * FROM case_posts WHERE 1 = 1" + (" AND cohort = ?" if cohort else "") + " ORDER BY COALESCE(published_at, fetched_at) DESC, id DESC", ([cohort] if cohort else [])).fetchall()

        terms = self._normalize_terms(query) if query else []
        filtered: list[tuple[int, CasePost]] = []
        for row in rows:
            if not self._matches_filters(
                row,
                tag=tag,
                from_date=from_date,
                to_date=to_date,
                category=category,
                cohort=cohort or '22기',
            ):
                continue
            score = self._relevance_score(row, terms) if terms else 0
            if terms and score < 0:
                continue
            filtered.append((score, self._row_to_case(row)))

        filtered.sort(
            key=lambda item: (
                item[1].published_at or item[1].fetched_at,
                item[1].id or -1,
            ),
            reverse=True,
        )
        items = [item for _, item in filtered]

        return items[offset:offset + limit]

    def get_case(self, case_id: int) -> CasePost | None:
        with self._connection() as connection:
            row = connection.execute("SELECT * FROM case_posts WHERE id = ?", (case_id,)).fetchone()
        return self._row_to_case(row) if row else None

    def get_case_by_source_url(self, source_url: str) -> CasePost | None:
        with self._connection() as connection:
            row = connection.execute("SELECT * FROM case_posts WHERE source_url = ?", (source_url,)).fetchone()
        return self._row_to_case(row) if row else None

    def get_cases_by_source_urls(self, source_urls: list[str]) -> dict[str, CasePost]:
        urls = list(dict.fromkeys(url for url in source_urls if url))
        if not urls:
            return {}
        placeholders = ",".join("?" for _ in urls)
        connection = self._connect()
        try:
            rows = connection.execute(
                f"SELECT * FROM case_posts WHERE source_url IN ({placeholders})",
                urls,
            ).fetchall()
        finally:
            connection.close()
        return {row["source_url"]: self._row_to_case(row) for row in rows}

    def delete_cases_not_in_urls(self, cohort: str, keep_urls: set[str]) -> int:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT id, source_url FROM case_posts WHERE cohort = ?",
                (cohort,),
            ).fetchall()
            stale_ids = [int(row["id"]) for row in rows if row["source_url"] not in keep_urls]
            for offset in range(0, len(stale_ids), 500):
                chunk = stale_ids[offset:offset + 500]
                placeholders = ",".join("?" for _ in chunk)
                connection.execute(f"DELETE FROM local_comments WHERE case_post_id IN ({placeholders})", chunk)
                connection.execute(f"DELETE FROM case_posts WHERE id IN ({placeholders})", chunk)
        return len(stale_ids)

    def count_cases(self, cohort: str | None = None) -> int:
        sql = "SELECT COUNT(*) AS count FROM case_posts"
        params: list[Any] = []
        if cohort:
            sql += " WHERE cohort = ?"
            params.append(cohort)
        with self._connection() as connection:
            row = connection.execute(sql, params).fetchone()
        return int(row["count"] if row else 0)

    def count_filtered_cases(
        self,
        *,
        query: str = "",
        cohort: str | None = None,
        category: str | None = None,
        tag: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
    ) -> int:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM case_posts WHERE 1 = 1" + (" AND cohort = ?" if cohort else ""),
                ([cohort] if cohort else []),
            ).fetchall()
        terms = self._normalize_terms(query) if query else []
        count = 0
        for row in rows:
            if not self._matches_filters(
                row,
                tag=tag,
                from_date=from_date,
                to_date=to_date,
                category=category,
                cohort=cohort or '22기',
            ):
                continue
            if terms and self._relevance_score(row, terms) < 0:
                continue
            count += 1
        return count

    @staticmethod
    def _derive_category_label(tags: list[str], cohort: str) -> str:
        for raw_tag in tags:
            tag = str(raw_tag).strip()
            if tag.startswith(cohort):
                label = tag[len(cohort):].strip(' -_:/·')
                if label:
                    return label
        return '기타'

    def category_counts(
        self,
        *,
        cohort: str = '22기',
        query: str = '',
        tag: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
    ) -> dict[str, int]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM case_posts WHERE cohort = ?",
                (cohort,),
            ).fetchall()
        terms = self._normalize_terms(query) if query else []
        counts: dict[str, int] = {}
        for row in rows:
            if not self._matches_filters(row, tag=tag, from_date=from_date, to_date=to_date):
                continue
            if terms and self._relevance_score(row, terms) < 0:
                continue
            category = self._derive_category_label(json.loads(row['tags_json']), cohort)
            counts[category] = counts.get(category, 0) + 1
        return counts

    def add_local_comment(self, case_post_id: int, *, author_name: str, content: str) -> LocalComment:
        created_at = datetime.now(timezone.utc).astimezone().isoformat()
        with self._connection() as connection:
            exists = connection.execute("SELECT 1 FROM case_posts WHERE id = ?", (case_post_id,)).fetchone()
            if not exists:
                raise ValueError("case post not found")
            cursor = connection.execute(
                "INSERT INTO local_comments (case_post_id, author_name, content, created_at) VALUES (?, ?, ?, ?)",
                (case_post_id, author_name, content, created_at),
            )
            row = connection.execute("SELECT * FROM local_comments WHERE id = ?", (cursor.lastrowid,)).fetchone()
        if row is None:  # pragma: no cover - SQLite insert invariant
            raise RuntimeError("could not read inserted local comment")
        return self._row_to_local_comment(row)

    def list_local_comments(self, case_post_id: int) -> list[LocalComment]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM local_comments WHERE case_post_id = ? ORDER BY id ASC",
                (case_post_id,),
            ).fetchall()
        return [self._row_to_local_comment(row) for row in rows]

    def local_comment_counts(self, case_post_ids: list[int]) -> dict[int, int]:
        ids = [case_id for case_id in case_post_ids if case_id is not None]
        if not ids:
            return {}
        placeholders = ",".join("?" for _ in ids)
        with self._connection() as connection:
            rows = connection.execute(
                f"SELECT case_post_id, COUNT(*) AS count FROM local_comments WHERE case_post_id IN ({placeholders}) GROUP BY case_post_id",
                ids,
            ).fetchall()
        return {int(row["case_post_id"]): int(row["count"]) for row in rows}

    def record_sync_run(self, run: SyncRun) -> SyncRun:
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO sync_runs (
                    source_url, target_cohort, started_at, finished_at,
                    discovered_count, saved_count, skipped_count, failed_count,
                    status, message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.source_url,
                    run.target_cohort,
                    run.started_at,
                    run.finished_at,
                    run.discovered_count,
                    run.saved_count,
                    run.skipped_count,
                    run.failed_count,
                    run.status,
                    run.message,
                ),
            )
            run.id = cursor.lastrowid
        return run

    def latest_sync_run(self) -> SyncRun | None:
        with self._connection() as connection:
            row = connection.execute("SELECT * FROM sync_runs ORDER BY id DESC LIMIT 1").fetchone()
        return self._row_to_sync_run(row) if row else None

    def list_sync_runs(self, limit: int = 20) -> list[SyncRun]:
        with self._connection() as connection:
            rows = connection.execute("SELECT * FROM sync_runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [self._row_to_sync_run(row) for row in rows]
