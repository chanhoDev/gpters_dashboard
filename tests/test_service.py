import sys
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from gpters_dashboard.fetcher import StaticFetcher
from gpters_dashboard.service import CrawlService, discover_source_url
from gpters_dashboard.storage import CaseRepository


class ServiceTest(unittest.TestCase):
    def test_sync_filters_only_target_cohort(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / 'cases.sqlite3'
            repo = CaseRepository(db_path)
            fixtures = {
                'https://gpters.example/gpters/22': (ROOT / 'tests' / 'fixtures' / 'gpters_list.html').read_text(encoding='utf-8'),
                'https://gpters.example/gpters/posts/data-cleanup': (ROOT / 'tests' / 'fixtures' / 'gpters_detail.html').read_text(encoding='utf-8'),
                'https://gpters.example/gpters/posts/old-case': (ROOT / 'tests' / 'fixtures' / 'gpters_old_detail.html').read_text(encoding='utf-8'),
                'https://gpters.example/gpters?page=2': '<html><body></body></html>',
            }
            service = CrawlService(
                repository=repo,
                fetcher=StaticFetcher(fixtures),
                source_url='https://gpters.example/gpters/22',
                target_cohort='22기',
            )
            result = service.sync()
            self.assertEqual(result.discovered_count, 2)
            self.assertEqual(result.saved_count, 1)
            self.assertEqual(repo.count_cases('22기'), 1)
            self.assertEqual(repo.count_cases('21기'), 0)
            self.assertEqual(repo.latest_sync_run().status, 'success')

    def test_discover_source_url_prefers_matching_candidate(self):
        fixtures = {
            'https://gpters.example/': '<html><body>home</body></html>',
            'https://gpters.example/gpters/22': (ROOT / 'tests' / 'fixtures' / 'gpters_list.html').read_text(encoding='utf-8'),
            'https://gpters.example/22': '<html><body>wrong</body></html>',
            'https://gpters.example/cases/22': '<html><body>wrong2</body></html>',
        }
        discovered = discover_source_url('https://gpters.example', fetcher=StaticFetcher(fixtures), target_cohort='22기')
        self.assertEqual(discovered, 'https://gpters.example/gpters/22')


if __name__ == '__main__':
    unittest.main()
