from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .models import CasePost, SyncResult, SyncRun
from .storage import CaseRepository

GRAPHQL_URL = "https://api.bettermode.com/graphql"
AI_STUDY_POST_TYPE_ID = "KLxSodedLeDUiTj"
AI_STUDY_22_TAG_IDS = [
    "U75xEqBZCVvo5hTI9VK0G",
    "yPqj5KsdkqRsyD6gxInTe",
    "nkznmf8ndoD4nxCfQOlRb",
    "roEiPEpBzcdS91TebInji",
    "7RRt19S3MOAtHezCQI7p2",
    "qMWMijElGeKED6QC3hNeV",
    "i4dqmLjM5MLlb0KQMPzHl",
    "RjUY8Zp8FqQe00SzPljZl",
    "BhY4KPnJbhhvwgassRJPB",
    "6eKIzI4GdZf7xSOMOHWJ8",
    "GTtwW6i3IUjtdfrzjPQeu",
    "8CUYbVC4YrB03SzKgVWd8",
    "ttCoSrWre7JKpCp8Bdm4y",
    "6AbHnAsV1FexkruGalsQh",
    "YXmFSJeAfLhyq82kY8Jtq",
    "td9Qa8LmzQDubtwNbIdqM",
    "SjlwyuhjvAgj7eAe64VtU",
    "C3HA8A4c35fIOTUTpaEpc",
    "eBJ40T3BdHDzRelJWF7Wm",
    "kE7O6NsAQ1VzSH2wP5bmu",
    "b2d1EOoIlIFpGOFX6mluP",
]
AI_STUDY_23_TAG_IDS = [
    "Lde0K2Gu0iWk8xHkhrGse",
    "7Rq7DIz99iPNsHRp0cDTl",
    "SsKEUobeAOIoLcGewUNC9",
    "1tnPZJPiyao7W52ilVkf6",
    "J7vMx6yFYvxVNfFSbGqA8",
    "NY8HixArNqOWUMU5Ya4xB",
    "1MvhgnJHJ4QUwphYrw6LJ",
    "NNmBLT3no86gzhZjhuiod",
    "4drbf0zwp89dc1UzeAv9f",
    "Hg8A6ZMiGpydPCejo5xhf",
    "ZPoV6UFloDUffQP6DbxII",
    "0ylOR62MyXr6igm7JDlWf",
    "B2zTxj6pUmPu3aX4zJ3qR",
    "BzMfJlnmQgnP2tC9pmDuO",
    "3Wm74NbGVeG9EaWtjoGmH",
    "zMjnBZpWNgCNPxjpVbB1x",
    "oOLIESKXI5CC5M5jx8STE",
    "7Hst1jhYbv5MIO2CrAYCM",
    "tJDGonXnIWvJltg8bUEfU",
    "R9z17JRokksvGljB2rvAC",
    "tdvrSH4Yd7boJLEX1RZiZ",
    "eA9dCdzTP1NKZH49QoFRH",
]
AI_STUDY_TAG_IDS_BY_COHORT = {
    "22기": AI_STUDY_22_TAG_IDS,
    "23기": AI_STUDY_23_TAG_IDS,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat()


def _content_hash(*parts: str) -> str:
    hasher = sha256()
    for part in parts:
        hasher.update(part.encode("utf-8"))
        hasher.update(b"\0")
    return hasher.hexdigest()


def extract_access_token(html: str) -> str:
    match = re.search(r'"accessToken":"([^"]+)"', html)
    if not match:
        raise ValueError("could not find access token in gpters page html")
    return match.group(1)


def extract_ai_study_tag_ids(html: str, cohort: str) -> list[str]:
    anchor = html.find(f"AI스터디 {cohort}")
    if anchor != -1:
        window = html[anchor: anchor + 8000]
        for pattern, id_pattern in (
            (r'tagIds\\":\\\[(.*?)\\\]', r'\\"([A-Za-z0-9_-]+)\\"'),
            (r'tagIds":\[(.*?)\]', r'"([A-Za-z0-9_-]+)"'),
        ):
            match = re.search(pattern, window)
            if match:
                ids = re.findall(id_pattern, match.group(1))
                if ids:
                    return ids
    fallback = AI_STUDY_TAG_IDS_BY_COHORT.get(cohort)
    if fallback is None:
        raise ValueError(f"unsupported AI study cohort: {cohort}")
    return list(fallback)


def extract_ai_study_22_tag_ids(html: str) -> list[str]:
    return extract_ai_study_tag_ids(html, "22기")


def _graphql_request(access_token: str, query: str, variables: dict[str, Any]) -> dict[str, Any]:
    request = Request(
        GRAPHQL_URL,
        data=json.dumps({"query": query, "variables": variables}).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0",
            "Authorization": f"Bearer {access_token}",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError) as exc:  # pragma: no cover - network specific
        raise RuntimeError(f"bettermode graphql request failed: {exc}") from exc
    if payload.get("errors"):
        message = payload["errors"][0].get("message", "unknown graphql error")
        raise RuntimeError(f"bettermode graphql error: {message}")
    return payload["data"]


GET_POSTS_QUERY = """
query GetPosts($after:String, $filterBy:[PostListFilterByInput!], $limit:Int!, $orderByString:String, $postTypeIds:[String!], $reverse:Boolean){
  posts(after:$after, filterBy:$filterBy, limit:$limit, orderByString:$orderByString, postTypeIds:$postTypeIds, reverse:$reverse){
    totalCount
    pageInfo{hasNextPage endCursor}
    nodes{
      id
      title
      slug
      url
      relativeUrl
      publishedAt
      updatedAt
      tagIds
      repliesCount
      textContent
      createdBy{member{name username relativeUrl}}
      tags{title slug id}
    }
  }
}
""".strip()


def crawl_ai_study_posts(
    source_url: str,
    html: str,
    repository: CaseRepository,
    target_cohort: str = "22기",
    *,
    incremental: bool = True,
    max_pages: int = 5,
) -> SyncResult:
    access_token = extract_access_token(html)
    tag_ids = extract_ai_study_tag_ids(html, target_cohort)
    discovered_count = 0
    saved_count = 0
    updated_count = 0
    skipped_count = 0
    failed_count = 0
    removed_count = 0
    details: list[dict[str, Any]] = []
    discovered_urls: set[str] = set()
    evaluated_urls: set[str] = set()
    changed_urls: set[str] = set()
    skipped_urls: set[str] = set()
    started_at = _now_iso()
    status = "success"
    message: str | None = None
    pages_checked = 0
    tags_checked = 0
    max_pages = max(1, max_pages)
    incremental_active = incremental and repository.count_cases(target_cohort) > 0
    full_scan_complete = True

    try:
        for tag_id in tag_ids:
            tags_checked += 1
            after: str | None = None
            tag_pages = 0
            tag_complete = False
            while tag_pages < max_pages:
                data = _graphql_request(
                    access_token,
                    GET_POSTS_QUERY,
                    {
                        "after": after,
                        "filterBy": [
                            {
                                "keyString": "tagIds",
                                "operator": "contains",
                                "value": json.dumps(tag_id),
                            }
                        ],
                        "limit": 50,
                        "orderByString": "publishedAt",
                        "postTypeIds": [AI_STUDY_POST_TYPE_ID],
                        "reverse": True,
                    },
                )
                pages_checked += 1
                tag_pages += 1
                result = data["posts"]
                nodes = result.get("nodes") or []
                page_changed = False
                page_urls = [node.get("url") or node.get("relativeUrl") for node in nodes]
                existing_by_url = repository.get_cases_by_source_urls([url for url in page_urls if url])

                for node in nodes:
                    url = node.get("url") or node.get("relativeUrl")
                    if not url:
                        continue
                    if url not in discovered_urls:
                        discovered_urls.add(url)
                        discovered_count += 1
                    if url in evaluated_urls:
                        if url in changed_urls:
                            page_changed = True
                        continue
                    evaluated_urls.add(url)

                    title = node.get("title") or ""
                    published_at = node.get("publishedAt")
                    text_content = node.get("textContent") or ""
                    created_by = node.get("createdBy") or {}
                    member = created_by.get("member") or {}
                    author = member.get("name") or member.get("username")
                    tags = [tag.get("title") for tag in (node.get("tags") or []) if tag.get("title")]
                    replies_count = int(node.get("repliesCount") or 0)
                    content_hash = _content_hash(url, title, published_at or "", text_content)
                    existing = existing_by_url.get(url)
                    unchanged = (
                        existing is not None
                        and existing.content_hash == content_hash
                        and int(existing.raw_metadata.get("repliesCount") or 0) == replies_count
                    )
                    if incremental_active and unchanged:
                        if url not in skipped_urls:
                            skipped_urls.add(url)
                            skipped_count += 1
                        continue

                    page_changed = True
                    changed_urls.add(url)
                    post = CasePost(
                        source_url=url,
                        source_id=node.get("id"),
                        cohort=target_cohort,
                        title=title,
                        author_name=author,
                        published_at=published_at,
                        summary=text_content[:240] if text_content else None,
                        content=text_content,
                        tags=tags or [target_cohort],
                        thumbnail_url=None,
                        fetched_at=_now_iso(),
                        content_hash=content_hash,
                        status="active",
                        raw_metadata={
                            "slug": node.get("slug"),
                            "relativeUrl": node.get("relativeUrl"),
                            "tagIds": node.get("tagIds") or [],
                            "repliesCount": replies_count,
                        },
                    )
                    created = repository.upsert(post)
                    if created:
                        saved_count += 1
                    else:
                        updated_count += 1
                    details.append({"url": url, "title": title, "saved": created})

                if incremental_active and not page_changed:
                    break
                page_info = result.get("pageInfo") or {}
                if not page_info.get("hasNextPage"):
                    tag_complete = True
                    break
                after = page_info.get("endCursor")
                if not after:
                    tag_complete = True
                    break

            if not incremental_active and not tag_complete:
                full_scan_complete = False

        if not incremental_active and full_scan_complete:
            removed_count = repository.delete_cases_not_in_urls(target_cohort, discovered_urls)
            if removed_count:
                details.append({"removedStalePosts": removed_count})

        mode = "incremental" if incremental_active else "full"
        message = (
            f"mode={mode}, tags_checked={tags_checked}, pages_checked={pages_checked}, "
            f"discovered={discovered_count}, saved={saved_count}, updated={updated_count}, "
            f"removed={removed_count}, skipped={skipped_count}, failed={failed_count}, "
            f"full_scan_complete={str(full_scan_complete).lower()}"
        )
    except Exception as exc:
        status = "failed"
        failed_count += 1
        message = str(exc)

    run = repository.record_sync_run(
        SyncRun(
            source_url=source_url,
            target_cohort=target_cohort,
            started_at=started_at,
            finished_at=_now_iso(),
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
        removed_count=removed_count,
    )


def crawl_ai_study_22_posts(
    source_url: str,
    html: str,
    repository: CaseRepository,
    target_cohort: str = "22기",
    *,
    incremental: bool = True,
    max_pages: int = 5,
) -> SyncResult:
    """Backward-compatible wrapper for callers using the original function name."""
    return crawl_ai_study_posts(
        source_url,
        html,
        repository,
        target_cohort=target_cohort,
        incremental=incremental,
        max_pages=max_pages,
    )
