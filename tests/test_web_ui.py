from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class MobileSidebarTest(unittest.TestCase):
    def test_mobile_sidebar_has_explicit_close_control_and_handler(self):
        html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        javascript = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')

        self.assertIn('id="close-mobile-menu"', html)
        self.assertIn('aria-label="사이드바 메뉴 닫기"', html)
        self.assertIn("closeMobileMenuButton: document.getElementById('close-mobile-menu')", javascript)
        self.assertIn("els.closeMobileMenuButton?.addEventListener('click', closeMobileMenu)", javascript)

    def test_dashboard_offers_explicit_22_and_23_cohort_selection(self):
        html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')

        self.assertIn('<select id="target-cohort">', html)
        self.assertIn('<option value="22기">22기</option>', html)
        self.assertIn('<option value="23기">23기</option>', html)


    def test_dashboard_has_no_login_or_source_comment_controls(self):
        dashboard_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        javascript = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')

        self.assertFalse((ROOT / 'web' / 'login.html').exists())
        self.assertFalse((ROOT / 'web' / 'login.js').exists())
        for marker in [
            'gpters-login',
            'gpters-session',
            'gpters-logout',
            'kakao-login',
            'comment-destination',
            '/source-comments',
        ]:
            self.assertNotIn(marker, dashboard_html)
            self.assertNotIn(marker, javascript)


if __name__ == '__main__':
    unittest.main()
