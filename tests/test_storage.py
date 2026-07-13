import sys
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from gpters_dashboard.models import CasePost, SyncRun
from gpters_dashboard.storage import CaseRepository


class StorageTest(unittest.TestCase):
    def test_upsert_and_search_with_filters(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / 'cases.sqlite3'
            repo = CaseRepository(db_path)
            post = CasePost(
                source_url='https://gpters.example/gpters/posts/data-cleanup',
                source_id='data-cleanup',
                cohort='22기',
                title='22기 사례글: 데이터 정리',
                author_name='홍길동',
                published_at='2026-06-01T09:00:00+09:00',
                summary='정리 요약',
                content='본문',
                tags=['기획', '정리'],
                thumbnail_url=None,
                fetched_at='2026-06-01T10:00:00+09:00',
                content_hash='abc123',
                status='active',
                raw_metadata={'page': 1},
            )
            repo.upsert(post)
            self.assertEqual(len(repo.list_cases(query='정리', cohort='22기', tag='기획')), 1)
            self.assertEqual(len(repo.list_cases(query='데이터 정리', cohort='22기', tag='정리')), 1)
            self.assertEqual(len(repo.list_cases(query='홍길동', cohort='22기', from_date='2026-06-01', to_date='2026-06-30')), 1)
            self.assertEqual(len(repo.list_cases(query='없는단어', cohort='22기')), 0)
            self.assertEqual(repo.count_filtered_cases(query='정리', cohort='22기', tag='기획'), 1)
            self.assertEqual(repo.count_filtered_cases(query='없는단어', cohort='22기'), 0)

    def test_default_list_returns_ten_most_recent_posts(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = CaseRepository(Path(tmp) / 'cases.sqlite3')
            for day in range(1, 13):
                repo.upsert(CasePost(
                    source_url=f'https://gpters.example/gpters/posts/post-{day}',
                    source_id=f'post-{day}',
                    cohort='22기',
                    title=f'{day}번째 글',
                    author_name='작성자',
                    published_at=f'2026-06-{day:02d}T09:00:00+09:00',
                    summary='요약',
                    content='본문',
                    tags=['22기 테스트'],
                    thumbnail_url=None,
                    fetched_at=f'2026-06-{day:02d}T10:00:00+09:00',
                    content_hash=f'hash-{day}',
                ))

            items = repo.list_cases(cohort='22기')

            self.assertEqual(len(items), 10)
            self.assertEqual([item.source_id for item in items[:3]], ['post-12', 'post-11', 'post-10'])
            self.assertEqual(items[-1].source_id, 'post-3')

    def test_category_counts_cover_all_filtered_posts_not_only_the_ten_item_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = CaseRepository(Path(tmp) / 'cases.sqlite3')
            for day in range(1, 13):
                category = '자동화' if day <= 7 else '콘텐츠'
                repo.upsert(CasePost(
                    source_url=f'https://gpters.example/gpters/posts/facet-{day}',
                    source_id=f'facet-{day}',
                    cohort='22기',
                    title=f'{day}번째 {category} 글',
                    author_name='작성자',
                    published_at=f'2026-06-{day:02d}T09:00:00+09:00',
                    summary='요약',
                    content='본문',
                    tags=[f'22기 {category}'],
                    thumbnail_url=None,
                    fetched_at=f'2026-06-{day:02d}T10:00:00+09:00',
                    content_hash=f'facet-hash-{day}',
                ))

            page = repo.list_cases(cohort='22기')
            counts = repo.category_counts(cohort='22기')

            self.assertEqual(len(page), 10)
            self.assertEqual(counts, {'자동화': 7, '콘텐츠': 5})
            self.assertEqual(sum(counts.values()), 12)
            self.assertEqual(len(repo.list_cases(cohort='22기', category='자동화')), 7)

    def test_comment_roundtrip_and_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = CaseRepository(Path(tmp) / 'cases.sqlite3')
            repo.upsert(CasePost(
                source_url='https://gpters.example/gpters/posts/commented',
                source_id='commented',
                cohort='22기',
                title='댓글 테스트 글',
                author_name='작성자',
                published_at='2026-06-01T09:00:00+09:00',
                summary='요약',
                content='본문',
                tags=['22기 테스트'],
                thumbnail_url=None,
                fetched_at='2026-06-01T10:00:00+09:00',
                content_hash='comment-hash',
                raw_metadata={'repliesCount': 2},
            ))
            case = repo.list_cases()[0]

            first = repo.add_local_comment(case.id, author_name='리남', content='첫 댓글입니다.')
            second = repo.add_local_comment(case.id, author_name='리남', content='두 번째 댓글입니다.')

            self.assertIsNotNone(first.id)
            self.assertEqual(second.content, '두 번째 댓글입니다.')
            self.assertEqual([comment.content for comment in repo.list_local_comments(case.id)], ['첫 댓글입니다.', '두 번째 댓글입니다.'])
            self.assertEqual(repo.local_comment_counts([case.id]), {case.id: 2})

    def test_sync_run_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / 'cases.sqlite3'
            repo = CaseRepository(db_path)
            run = SyncRun(
                source_url='https://gpters.example/gpters/22',
                target_cohort='22기',
                started_at='2026-06-01T10:00:00+09:00',
                finished_at='2026-06-01T10:05:00+09:00',
                discovered_count=2,
                saved_count=1,
                skipped_count=1,
                failed_count=0,
                status='success',
                message='ok',
            )
            repo.record_sync_run(run)
            latest = repo.latest_sync_run()
            self.assertIsNotNone(latest)
            self.assertEqual(latest.saved_count, 1)


if __name__ == '__main__':
    unittest.main()
