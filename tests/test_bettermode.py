from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from gpters_dashboard.bettermode import (
    crawl_ai_study_22_posts,
    crawl_ai_study_posts,
    extract_ai_study_tag_ids,
)
from gpters_dashboard.storage import CaseRepository


SOURCE_URL = 'https://www.gpters.org/ai-study-post'
SOURCE_HTML = '<script>window["data"]={"accessToken":"test-token"}</script>'
TAG_IDS = ['tag-a', 'tag-b']


def node(index: int, *, text: str | None = None, replies: int = 0, tag_ids: list[str] | None = None) -> dict:
    return {
        'id': f'post-{index}',
        'title': f'22기 사례글 {index}',
        'slug': f'case-{index}',
        'url': f'https://www.gpters.org/ax-lab/post/case-{index}',
        'relativeUrl': f'/ax-lab/post/case-{index}',
        'publishedAt': f'2026-06-{index:02d}T00:00:00.000Z',
        'updatedAt': f'2026-06-{index:02d}T01:00:00.000Z',
        'tagIds': tag_ids or ['tag-a'],
        'repliesCount': replies,
        'textContent': text or f'본문 {index}',
        'createdBy': {'member': {'name': f'작성자 {index}'}},
        'tags': [{'title': '22기 테스트', 'slug': 'test', 'id': 'tag-a'}],
    }


def page(nodes: list[dict], *, has_next: bool, cursor: str | None = None) -> dict:
    return {
        'posts': {
            'totalCount': len(nodes),
            'nodes': nodes,
            'pageInfo': {'hasNextPage': has_next, 'endCursor': cursor},
        }
    }


class BetterModeIncrementalTest(unittest.TestCase):
    def test_extracts_tag_ids_for_each_requested_cohort(self):
        html = (
            r'"title":"AI스터디 22기","tagIds":["tag-22-a","tag-22-b"]}'
            r'...'
            r'"title":"AI스터디 23기","tagIds":["tag-23-a","tag-23-b"]}'
        )

        self.assertEqual(extract_ai_study_tag_ids(html, '22기'), ['tag-22-a', 'tag-22-b'])
        self.assertEqual(extract_ai_study_tag_ids(html, '23기'), ['tag-23-a', 'tag-23-b'])

    def test_generic_crawler_stores_posts_under_requested_cohort(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = CaseRepository(Path(tmp) / 'cases.sqlite3')
            post = node(1)
            post['title'] = '23기 사례글 1'
            post['tags'] = [{'title': '23기 테스트', 'slug': 'test', 'id': 'tag-23'}]
            with (
                patch('gpters_dashboard.bettermode.extract_ai_study_tag_ids', return_value=['tag-23']),
                patch('gpters_dashboard.bettermode._graphql_request', return_value=page([post], has_next=False)),
            ):
                result = crawl_ai_study_posts(
                    SOURCE_URL,
                    SOURCE_HTML,
                    repo,
                    target_cohort='23기',
                    incremental=False,
                )

            self.assertEqual(result.saved_count, 1)
            self.assertEqual(repo.count_cases('22기'), 0)
            self.assertEqual(repo.count_cases('23기'), 1)
            self.assertEqual(repo.list_cases(cohort='23기')[0].title, '23기 사례글 1')

    def test_unchanged_incremental_sync_checks_each_tag_head_without_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = CaseRepository(Path(tmp) / 'cases.sqlite3')
            initial_pages = [
                page([node(3), node(2)], has_next=True, cursor='next'),
                page([node(1)], has_next=False),
                page([], has_next=False),
            ]
            with (
                patch('gpters_dashboard.bettermode.extract_ai_study_tag_ids', return_value=TAG_IDS),
                patch('gpters_dashboard.bettermode._graphql_request', side_effect=initial_pages),
            ):
                initial = crawl_ai_study_22_posts(
                    SOURCE_URL,
                    SOURCE_HTML,
                    repo,
                    incremental=False,
                    max_pages=5,
                )
            self.assertEqual(initial.saved_count, 3)

            incremental_pages = [
                page([node(3), node(2)], has_next=True, cursor='next'),
                page([], has_next=False),
            ]
            with (
                patch('gpters_dashboard.bettermode.extract_ai_study_tag_ids', return_value=TAG_IDS),
                patch('gpters_dashboard.bettermode._graphql_request', side_effect=incremental_pages) as request,
            ):
                result = crawl_ai_study_22_posts(
                    SOURCE_URL,
                    SOURCE_HTML,
                    repo,
                    incremental=True,
                    max_pages=5,
                )

            self.assertEqual(request.call_count, 2)
            self.assertEqual(result.saved_count, 0)
            self.assertEqual(result.updated_count, 0)
            self.assertEqual(result.skipped_count, 2)
            self.assertIn('tags_checked=2', result.run.message)
            self.assertIn('pages_checked=2', result.run.message)

    def test_new_post_fetches_changed_tag_until_first_unchanged_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = CaseRepository(Path(tmp) / 'cases.sqlite3')
            initial_pages = [
                page([node(2)], has_next=True, cursor='next'),
                page([node(1)], has_next=False),
                page([], has_next=False),
            ]
            with (
                patch('gpters_dashboard.bettermode.extract_ai_study_tag_ids', return_value=TAG_IDS),
                patch('gpters_dashboard.bettermode._graphql_request', side_effect=initial_pages),
            ):
                crawl_ai_study_22_posts(SOURCE_URL, SOURCE_HTML, repo, incremental=False, max_pages=5)

            incremental_pages = [
                page([node(3), node(2)], has_next=True, cursor='next'),
                page([node(1)], has_next=False),
                page([], has_next=False),
            ]
            with (
                patch('gpters_dashboard.bettermode.extract_ai_study_tag_ids', return_value=TAG_IDS),
                patch('gpters_dashboard.bettermode._graphql_request', side_effect=incremental_pages) as request,
            ):
                result = crawl_ai_study_22_posts(
                    SOURCE_URL,
                    SOURCE_HTML,
                    repo,
                    incremental=True,
                    max_pages=5,
                )

            self.assertEqual(request.call_count, 3)
            self.assertEqual(result.saved_count, 1)
            self.assertEqual(result.updated_count, 0)
            self.assertEqual(result.skipped_count, 2)
            self.assertEqual(repo.count_cases('22기'), 3)

    def test_full_sync_prunes_stale_posts_after_all_tags_finish(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = CaseRepository(Path(tmp) / 'cases.sqlite3')
            with (
                patch('gpters_dashboard.bettermode.extract_ai_study_tag_ids', return_value=TAG_IDS),
                patch('gpters_dashboard.bettermode._graphql_request', side_effect=[page([node(99)], has_next=False), page([], has_next=False)]),
            ):
                crawl_ai_study_22_posts(SOURCE_URL, SOURCE_HTML, repo, incremental=False, max_pages=5)
            self.assertEqual(repo.count_cases('22기'), 1)

            with (
                patch('gpters_dashboard.bettermode.extract_ai_study_tag_ids', return_value=TAG_IDS),
                patch('gpters_dashboard.bettermode._graphql_request', side_effect=[page([node(1)], has_next=False), page([], has_next=False)]),
            ):
                result = crawl_ai_study_22_posts(SOURCE_URL, SOURCE_HTML, repo, incremental=False, max_pages=5)

            self.assertEqual(result.removed_count, 1)
            self.assertEqual(repo.count_cases('22기'), 1)
            self.assertIsNotNone(repo.get_case_by_source_url(node(1)['url']))
            self.assertIsNone(repo.get_case_by_source_url(node(99)['url']))


if __name__ == '__main__':
    unittest.main()
