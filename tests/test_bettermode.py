from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from gpters_dashboard.bettermode import crawl_ai_study_22_posts
from gpters_dashboard.storage import CaseRepository


SOURCE_URL = 'https://www.gpters.org/ai-study-post'
SOURCE_HTML = '<script>window["data"]={"accessToken":"test-token"}</script>'


def node(index: int, *, text: str | None = None, replies: int = 0) -> dict:
    return {
        'id': f'post-{index}',
        'title': f'22기 사례글 {index}',
        'slug': f'case-{index}',
        'url': f'https://www.gpters.org/ax-lab/post/case-{index}',
        'relativeUrl': f'/ax-lab/post/case-{index}',
        'publishedAt': f'2026-06-{index:02d}T00:00:00.000Z',
        'updatedAt': f'2026-06-{index:02d}T01:00:00.000Z',
        'tagIds': ['tag-22'],
        'repliesCount': replies,
        'textContent': text or f'본문 {index}',
        'createdBy': {'member': {'name': f'작성자 {index}'}},
        'tags': [{'title': '22기 테스트', 'slug': 'test', 'id': 'tag-22'}],
    }


def page(nodes: list[dict], *, has_next: bool, cursor: str | None = None) -> dict:
    return {
        'searchPosts': {
            'nodes': nodes,
            'pageInfo': {'hasNextPage': has_next, 'endCursor': cursor},
        }
    }


class BetterModeIncrementalTest(unittest.TestCase):
    def test_unchanged_incremental_sync_stops_after_first_page_without_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = CaseRepository(Path(tmp) / 'cases.sqlite3')
            first = page([node(3), node(2)], has_next=True, cursor='next')
            second = page([node(1)], has_next=False)
            with patch('gpters_dashboard.bettermode._graphql_request', side_effect=[first, second]):
                initial = crawl_ai_study_22_posts(
                    SOURCE_URL,
                    SOURCE_HTML,
                    repo,
                    incremental=False,
                    max_pages=5,
                )
            self.assertEqual(initial.saved_count, 3)

            with patch('gpters_dashboard.bettermode._graphql_request', side_effect=[first, second]) as request:
                result = crawl_ai_study_22_posts(
                    SOURCE_URL,
                    SOURCE_HTML,
                    repo,
                    incremental=True,
                    max_pages=5,
                )

            self.assertEqual(request.call_count, 1)
            self.assertEqual(result.saved_count, 0)
            self.assertEqual(result.updated_count, 0)
            self.assertEqual(result.skipped_count, 2)
            self.assertIn('pages_checked=1', result.run.message)

    def test_new_post_fetches_until_first_fully_unchanged_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = CaseRepository(Path(tmp) / 'cases.sqlite3')
            first = page([node(2)], has_next=True, cursor='next')
            second = page([node(1)], has_next=False)
            with patch('gpters_dashboard.bettermode._graphql_request', side_effect=[first, second]):
                crawl_ai_study_22_posts(SOURCE_URL, SOURCE_HTML, repo, incremental=False, max_pages=5)

            changed_first = page([node(3), node(2)], has_next=True, cursor='next')
            unchanged_second = page([node(1)], has_next=False)
            with patch('gpters_dashboard.bettermode._graphql_request', side_effect=[changed_first, unchanged_second]) as request:
                result = crawl_ai_study_22_posts(
                    SOURCE_URL,
                    SOURCE_HTML,
                    repo,
                    incremental=True,
                    max_pages=5,
                )

            self.assertEqual(request.call_count, 2)
            self.assertEqual(result.saved_count, 1)
            self.assertEqual(result.updated_count, 0)
            self.assertEqual(result.skipped_count, 2)
            self.assertEqual(repo.count_cases('22기'), 3)


if __name__ == '__main__':
    unittest.main()
