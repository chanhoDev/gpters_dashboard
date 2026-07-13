from pathlib import Path
import unittest

from gpters_dashboard.rich_content import extract_rich_article


FIXTURES = Path(__file__).parent / 'fixtures'


class RichContentTest(unittest.TestCase):
    def test_extracts_semantic_article_with_images_and_strips_unsafe_markup(self):
        html = (FIXTURES / 'gpters_rich_detail.html').read_text(encoding='utf-8')

        article = extract_rich_article(
            html,
            source_url='https://www.gpters.org/ax-lab/post/example',
        )

        self.assertEqual(article.image_count, 1)
        self.assertIn('<blockquote>', article.html)
        self.assertIn('<h2>첫 번째 섹션</h2>', article.html)
        self.assertIn('<strong>첫 문장</strong>', article.html)
        self.assertIn('https://tribe-s3-production.imgix.net/example?auto=compress,format', article.html)
        self.assertIn('alt="예시 이미지"', article.html)
        self.assertIn('href="https://www.gpters.org/reference"', article.html)
        self.assertNotIn('onerror', article.html)
        self.assertNotIn('onclick', article.html)
        self.assertNotIn('<script', article.html)
        self.assertNotIn('javascript:', article.html)
        self.assertNotIn('unrelated.png', article.html)
        self.assertEqual(len(article.comments), 2)
        self.assertEqual(article.comments[0].author_name, '김테스터')
        self.assertEqual(article.comments[0].created_at, '2026.06.19. 오전 5:01')
        self.assertEqual(article.comments[0].avatar_url, 'https://tribe-s3-production.imgix.net/avatar-one')
        self.assertEqual(article.comments[0].content, '첫 번째 원본 댓글입니다.\n\n두 번째 문단입니다.')
        self.assertEqual(article.comments[1].author_name, 'Giacomo')
        self.assertEqual(article.comments[1].content, '두 번째 원본 댓글입니다.')

    def test_rejects_pages_without_gpters_prose_article(self):
        with self.assertRaises(ValueError):
            extract_rich_article('<main><p>본문 없음</p></main>', source_url='https://www.gpters.org/post/missing')


if __name__ == '__main__':
    unittest.main()
