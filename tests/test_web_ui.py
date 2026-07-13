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


    def test_gpters_login_uses_separate_page_and_session_specific_actions(self):
        dashboard_html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        login_html_path = ROOT / 'web' / 'login.html'
        login_javascript_path = ROOT / 'web' / 'login.js'
        javascript = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')

        self.assertNotIn('id="gpters-login-form"', dashboard_html)
        self.assertNotIn('gpters-auth-panel', dashboard_html)
        self.assertIn('id="gpters-login-link"', dashboard_html)
        self.assertIn('id="gpters-session-actions"', dashboard_html)
        self.assertIn('id="gpters-logout-button"', dashboard_html)
        self.assertIn('id="gpters-session-actions" class="session-actions" hidden', dashboard_html)
        self.assertTrue(login_html_path.exists())
        self.assertTrue(login_javascript_path.exists())

        login_html = login_html_path.read_text(encoding='utf-8')
        self.assertIn('id="gpters-login-form"', login_html)
        self.assertIn('id="gpters-login-email"', login_html)
        self.assertIn('id="gpters-login-password"', login_html)
        self.assertIn('id="kakao-login-link"', login_html)
        self.assertIn('href="/api/gpters/kakao/start"', login_html)
        self.assertNotIn('id="gpters-logout-button"', login_html)
        self.assertIn("gptersLoginLink.hidden = authenticated", javascript)
        self.assertIn("gptersSessionActions.hidden = !authenticated", javascript)
        self.assertIn('id="comment-destination"', javascript)
        self.assertIn("/source-comments`,", javascript)


if __name__ == '__main__':
    unittest.main()
