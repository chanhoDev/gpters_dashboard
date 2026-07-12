import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from gpters_dashboard.parser import extract_posts_from_list_page, parse_detail_page


class ParserTest(unittest.TestCase):
    def test_extract_posts_from_list_page(self):
        html = (ROOT / 'tests' / 'fixtures' / 'gpters_list.html').read_text(encoding='utf-8')
        result = extract_posts_from_list_page(html, base_url='https://gpters.example')
        self.assertEqual(len(result.posts), 2)
        self.assertEqual(result.next_page_url, 'https://gpters.example/gpters?page=2')
        self.assertEqual(result.posts[0].title, '22기 사례글: 데이터 정리')
        self.assertEqual(result.posts[0].cohort, '22기')
        self.assertEqual(result.posts[0].detail_url, 'https://gpters.example/gpters/posts/data-cleanup')

    def test_parse_detail_page(self):
        html = (ROOT / 'tests' / 'fixtures' / 'gpters_detail.html').read_text(encoding='utf-8')
        post = parse_detail_page(html, source_url='https://gpters.example/gpters/posts/data-cleanup', target_cohort='22기')
        self.assertEqual(post.title, '22기 사례글: 데이터 정리')
        self.assertEqual(post.author_name, '홍길동')
        self.assertEqual(post.cohort, '22기')
        self.assertEqual(post.tags, ['기획', '정리'])
        self.assertIn('본문 첫 문단', post.content)
        self.assertTrue(post.content_hash)


if __name__ == '__main__':
    unittest.main()
