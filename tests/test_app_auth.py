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
from gpters_dashboard.storage import CaseRepository


class RemovedGptersAuthTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        context = AppContext(repository=CaseRepository(Path(self.tmp.name) / 'cases.sqlite3'))
        self.httpd = DashboardServer(context=context, host='127.0.0.1', port=0).create_httpd()
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def request(self, method, path, body=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        payload = json.dumps(body).encode() if body is not None else None
        connection.request(method, path, body=payload, headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        content = response.read()
        connection.close()
        return response.status, content

    def test_login_pages_and_authentication_endpoints_are_removed(self):
        requests = [
            ('GET', '/login.html', None),
            ('GET', '/login.js', None),
            ('GET', '/api/gpters/session', None),
            ('GET', '/api/gpters/kakao/start', None),
            ('GET', '/api/gpters/kakao/callback?code=x&state=y', None),
            ('POST', '/api/gpters/login', {'usernameOrEmail': 'x', 'password': 'y'}),
            ('POST', '/api/gpters/logout', {}),
            ('POST', '/api/posts/1/source-comments', {'content': 'x'}),
        ]

        for method, path, body in requests:
            with self.subTest(method=method, path=path):
                status, _ = self.request(method, path, body)
                self.assertEqual(status, 404)


if __name__ == '__main__':
    unittest.main()
