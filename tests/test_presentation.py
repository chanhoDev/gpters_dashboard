import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from gpters_dashboard.models import CasePost
from gpters_dashboard.presentation import derive_category, summarize_post


class PresentationTest(unittest.TestCase):
    def test_derive_category_from_tag_prefix(self):
        post = CasePost(
            source_url='https://example.com/post/1',
            source_id='1',
            cohort='22기',
            title='샘플',
            author_name='나',
            published_at='2026-06-01T09:00:00+09:00',
            summary='요약',
            content='본문',
            tags=['22기 투자자동화', '기획'],
            thumbnail_url=None,
            fetched_at='2026-06-01T10:00:00+09:00',
            content_hash='abc',
            status='active',
            raw_metadata={},
        )
        self.assertEqual(derive_category(post), '투자자동화')

    def test_summarize_post_returns_one_line(self):
        post = CasePost(
            source_url='https://example.com/post/2',
            source_id='2',
            cohort='22기',
            title='샘플',
            author_name='나',
            published_at='2026-06-01T09:00:00+09:00',
            summary=None,
            content='첫 문장입니다. 두 번째 문장입니다. 세 번째 문장입니다.',
            tags=['22기 강의자동화'],
            thumbnail_url=None,
            fetched_at='2026-06-01T10:00:00+09:00',
            content_hash='abc',
            status='active',
            raw_metadata={},
        )
        self.assertEqual(summarize_post(post), '첫 문장입니다.')


if __name__ == '__main__':
    unittest.main()
