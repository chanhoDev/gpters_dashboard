from __future__ import annotations

import re
from dataclasses import asdict

from .models import CasePost

_COHORT_PREFIX = re.compile(r'^(\d{1,2}기)\s*')
_SENTENCE_SPLIT = re.compile(r'(?<=[.!?。])\s+|\n+')


def derive_category(post: CasePost, cohort: str = '22기') -> str:
    """Derive a human category label from tags or title.

    The gpters 22기 posts often carry tags like `22기 투자자동화`.
    We use the suffix after the cohort prefix as the category label.
    """

    for tag in post.tags:
        tag = tag.strip()
        if tag.startswith(cohort):
            label = _COHORT_PREFIX.sub('', tag).strip(' -_:/·')
            if label:
                return label
        if tag.startswith(f'{cohort}-') or tag.startswith(f'{cohort}_'):
            label = tag[len(cohort):].strip(' -_:/·')
            if label:
                return label
    return '기타'


def summarize_post(post: CasePost, max_length: int = 96) -> str:
    """Return a one-line summary suitable for a list row."""

    text = (post.summary or post.content or '').strip()
    if not text:
        return ''
    normalized = re.sub(r'\s+', ' ', text).strip()
    parts = [part.strip() for part in _SENTENCE_SPLIT.split(normalized) if part.strip()]
    candidate = parts[0] if parts else normalized
    if len(candidate) <= max_length:
        return candidate
    return candidate[: max_length - 1].rstrip() + '…'


def serialize_case_post(post: CasePost, cohort: str = '22기') -> dict:
    payload = asdict(post)
    payload['category'] = derive_category(post, cohort=cohort)
    payload['one_line_summary'] = summarize_post(post)
    payload['source_comment_count'] = int(post.raw_metadata.get('repliesCount') or 0)
    return payload


def group_posts(posts: list[CasePost], cohort: str = '22기') -> dict[str, list[CasePost]]:
    grouped: dict[str, list[CasePost]] = {}
    for post in posts:
        grouped.setdefault(derive_category(post, cohort=cohort), []).append(post)
    return grouped
