import http.client
import json
import sys
from pathlib import Path
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from gpters_dashboard.app import AppContext, DashboardServer
from gpters_dashboard.gpters_auth import GptersMemberSession, GptersReply
from gpters_dashboard.models import CasePost
from gpters_dashboard.storage import CaseRepository


class FakeGptersClient:
    def __init__(self):
        self.reply_calls = []
        self.sso_callbacks = []
        self.sso_code_calls = []

    def build_sso_url(self, callback_url):
        self.sso_callbacks.append(callback_url)
        return (
            'https://www.gpters.org/gpters-oauth/authorize?response_type=code&state=oauth-state-1',
            'oauth-state-1',
        )

    def login_with_sso_code(self, code, state):
        self.sso_code_calls.append((code, state))
        return GptersMemberSession('kakao-token', 'member-2', '카카오 사용자', 'kakao-user')

    def login(self, username_or_email, password):
        if password != 'correct-password':
            raise AssertionError('unexpected password')
        return GptersMemberSession('member-token', 'member-1', '리남', 'rinam')

    def add_reply(self, access_token, post_id, content):
        self.reply_calls.append((access_token, post_id, content))
        return GptersReply('reply-1', '리남', content, '2026-07-13T12:00:00Z')


class AppGptersAuthTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = CaseRepository(Path(self.tmp.name) / 'cases.sqlite3')
        self.repo.upsert(CasePost(
            source_url='https://www.gpters.org/marketing/post/example-source-post',
            source_id='source-post-1',
            cohort='22기',
            title='원본 댓글 테스트',
            author_name='작성자',
            published_at='2026-07-13T09:00:00Z',
            summary='요약',
            content='본문',
            tags=['22기 테스트'],
            thumbnail_url=None,
            fetched_at='2026-07-13T10:00:00Z',
            content_hash='hash',
        ))
        self.case_id = self.repo.list_cases()[0].id
        self.client = FakeGptersClient()
        context = AppContext(repository=self.repo, gpters_client=self.client)
        self.httpd = DashboardServer(context=context, host='127.0.0.1', port=0).create_httpd()
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def request(self, method, path, body=None, cookie=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        headers = {'Content-Type': 'application/json'}
        if cookie:
            headers['Cookie'] = cookie
        payload = json.dumps(body).encode() if body is not None else None
        connection.request(method, path, body=payload, headers=headers)
        response = connection.getresponse()
        data = json.loads(response.read().decode())
        headers = dict(response.getheaders())
        connection.close()
        return response.status, headers, data

    def test_server_serves_separate_login_page_and_script(self):
        for path, marker in [('/login.html', 'gpters-login-form'), ('/login.js', '/api/gpters/login')]:
            connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
            connection.request('GET', path)
            response = connection.getresponse()
            body = response.read().decode()
            connection.close()
            self.assertEqual(response.status, 200)
            self.assertIn(marker, body)

    def test_kakao_oauth_redirect_and_callback_create_dashboard_session(self):
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        connection.request('GET', '/api/gpters/kakao/start', headers={
            'Host': 'dashboard.example',
            'X-Forwarded-Proto': 'https',
        })
        start_response = connection.getresponse()
        start_response.read()
        start_headers = dict(start_response.getheaders())
        connection.close()

        self.assertEqual(start_response.status, 302)
        self.assertIn('/gpters-oauth/authorize', start_headers['Location'])
        self.assertIn('gpters_oauth_state=oauth-state-1', start_headers['Set-Cookie'])
        self.assertIn('SameSite=Lax', start_headers['Set-Cookie'])
        self.assertEqual(
            self.client.sso_callbacks,
            ['https://dashboard.example/api/gpters/kakao/callback'],
        )

        oauth_cookie = start_headers['Set-Cookie'].split(';', 1)[0]
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        connection.request(
            'GET',
            '/api/gpters/kakao/callback?code=authorization-code&state=oauth-state-1',
            headers={'Cookie': oauth_cookie},
        )
        callback_response = connection.getresponse()
        callback_response.read()
        callback_headers = dict(callback_response.getheaders())
        connection.close()

        self.assertEqual(callback_response.status, 302)
        self.assertEqual(callback_headers['Location'], '/')
        self.assertIn('gpters_session=', callback_headers['Set-Cookie'])
        self.assertEqual(self.client.sso_code_calls, [('authorization-code', 'oauth-state-1')])

    def test_login_creates_http_only_dashboard_session_without_exposing_member_token(self):
        status, headers, data = self.request('POST', '/api/gpters/login', {
            'usernameOrEmail': 'rinam@example.com',
            'password': 'correct-password',
        })

        self.assertEqual(status, 200)
        self.assertTrue(data['authenticated'])
        self.assertEqual(data['member']['name'], '리남')
        self.assertNotIn('accessToken', data)
        self.assertNotIn('member-token', json.dumps(data))
        self.assertIn('gpters_session=', headers['Set-Cookie'])
        self.assertIn('HttpOnly', headers['Set-Cookie'])

    def test_authenticated_session_can_write_comment_to_original_gpters_post(self):
        _, headers, _ = self.request('POST', '/api/gpters/login', {
            'usernameOrEmail': 'rinam@example.com',
            'password': 'correct-password',
        })
        cookie = headers['Set-Cookie'].split(';', 1)[0]

        status, _, data = self.request(
            'POST',
            f'/api/posts/{self.case_id}/source-comments',
            {'content': '원본에 등록할 댓글'},
            cookie=cookie,
        )

        self.assertEqual(status, 201)
        self.assertEqual(data['id'], 'reply-1')
        self.assertEqual(self.client.reply_calls, [('member-token', 'source-post-1', '원본에 등록할 댓글')])


if __name__ == '__main__':
    unittest.main()
