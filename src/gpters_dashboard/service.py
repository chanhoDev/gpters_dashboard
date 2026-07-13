from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

from .bettermode import crawl_ai_study_22_posts
from .fetcher import Fetcher, HttpFetcher
from .models import CasePost, SyncResult, SyncRun
from .parser import extract_posts_from_list_page, parse_detail_page
from .storage import CaseRepository


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat()


@dataclass(slots=True)
class CrawlService:
    repository: CaseRepository
    fetcher: Fetcher
    source_url: str
    target_cohort: str = "22기"
    max_pages: int = 5

    def sync(self) -> SyncResult:
        started_at = _now_iso()
        discovered_count = 0
        saved_count = 0
        updated_count = 0
        skipped_count = 0
        failed_count = 0
        details: list[dict[str, Any]] = []
        status = "success"
        message: str | None = None

        try:
            to_visit = [self.source_url]
            seen_pages: set[str] = set()
            page_count = 0
            seen_posts: set[str] = set()
            while to_visit and page_count < self.max_pages:
                page_url = to_visit.pop(0)
                if page_url in seen_pages:
                    continue
                seen_pages.add(page_url)
                page_count += 1
                list_html = self.fetcher.fetch(page_url)
                list_result = extract_posts_from_list_page(list_html, base_url=page_url)
                discovered_count += len(list_result.posts)
                if list_result.next_page_url and list_result.next_page_url not in seen_pages:
                    to_visit.append(list_result.next_page_url)

                for discovered in list_result.posts:
                    if discovered.detail_url in seen_posts:
                        continue
                    seen_posts.add(discovered.detail_url)
                    if discovered.cohort and discovered.cohort != self.target_cohort:
                        skipped_count += 1
                        continue
                    try:
                        detail_html = self.fetcher.fetch(discovered.detail_url)
                        post = parse_detail_page(detail_html, source_url=discovered.detail_url, target_cohort=self.target_cohort)
                        if post.cohort != self.target_cohort:
                            skipped_count += 1
                            continue
                        created = self.repository.upsert(post)
                        if created:
                            saved_count += 1
                        else:
                            updated_count += 1
                        details.append({"url": post.source_url, "title": post.title, "saved": created})
                    except Exception as exc:  # pragma: no cover - feeds from external pages
                        failed_count += 1
                        details.append({"url": discovered.detail_url, "error": str(exc)})
            message = f"discovered={discovered_count}, saved={saved_count}, updated={updated_count}, skipped={skipped_count}, failed={failed_count}"
        except Exception as exc:
            status = "failed"
            failed_count += 1
            message = str(exc)

        finished_at = _now_iso()
        run = self.repository.record_sync_run(
            SyncRun(
                source_url=self.source_url,
                target_cohort=self.target_cohort,
                started_at=started_at,
                finished_at=finished_at,
                discovered_count=discovered_count,
                saved_count=saved_count,
                skipped_count=skipped_count,
                failed_count=failed_count,
                status=status,
                message=message,
            )
        )
        return SyncResult(
            discovered_count=discovered_count,
            saved_count=saved_count,
            skipped_count=skipped_count,
            failed_count=failed_count,
            updated_count=updated_count,
            run=run,
            details=details,
        )


def discover_source_url(
    base_url: str,
    *,
    fetcher: Fetcher,
    target_cohort: str = "22기",
    candidates: list[str] | None = None,
) -> str:
    """Probe likely gpters list URLs and return the first matching list page.

    This is a convenience helper for site tuning: users can point the project at
    a site root, then let the crawler try the most likely collection routes.
    """

    normalized_base = base_url.rstrip('/')
    base = normalized_base if '://' in normalized_base else f'https://{normalized_base}'
    parsed = urlparse(base)
    origin = f'{parsed.scheme}://{parsed.netloc}'
    path = parsed.path.rstrip('/')
    if path and path not in {'', '/'}:
        base = origin + path
    candidate_paths = candidates or [
        base,
        urljoin(origin, '/gpters/22'),
        urljoin(origin, '/gpters?page=1'),
        urljoin(origin, '/22'),
        urljoin(origin, '/cases/22'),
        urljoin(origin, '/case-studies/22'),
    ]
    seen: set[str] = set()
    for candidate in candidate_paths:
        if candidate in seen:
            continue
        seen.add(candidate)
        try:
            html = fetcher.fetch(candidate)
        except Exception:
            continue
        try:
            result = extract_posts_from_list_page(html, base_url=candidate)
        except Exception:
            continue
        if any((post.cohort == target_cohort) or (post.title and target_cohort in post.title) for post in result.posts):
            return candidate
    return base


@dataclass(slots=True)
class SyncManager:
    repository: CaseRepository
    user_agent: str = "gpters-case-dashboard/0.1"
    timeout: int = 20

    def run(
        self,
        source_url: str,
        target_cohort: str = "22기",
        max_pages: int = 5,
        *,
        incremental: bool = True,
    ) -> SyncResult:
        if "gpters.org/ai-study-post" in source_url:
            html = HttpFetcher(user_agent=self.user_agent, timeout=self.timeout).fetch(source_url)
            return crawl_ai_study_22_posts(
                source_url,
                html,
                self.repository,
                target_cohort=target_cohort,
                incremental=incremental,
                max_pages=max_pages,
            )
        service = CrawlService(
            repository=self.repository,
            fetcher=HttpFetcher(user_agent=self.user_agent, timeout=self.timeout),
            source_url=source_url,
            target_cohort=target_cohort,
            max_pages=max_pages,
        )
        return service.sync()
