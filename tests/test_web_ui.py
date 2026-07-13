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


    def test_dashboard_exposes_gpters_login_and_original_comment_destination(self):
        html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        javascript = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')

        self.assertIn('id="gpters-login-form"', html)
        self.assertIn('id="gpters-login-email"', html)
        self.assertIn('id="gpters-login-password"', html)
        self.assertIn('id="gpters-logout-button"', html)
        self.assertIn('id="comment-destination"', javascript)
        self.assertIn("/source-comments`,", javascript)


if __name__ == '__main__':
    unittest.main()
