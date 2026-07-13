import json
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from gpters_dashboard.gpters_auth import GptersClient, GptersMemberSession, GptersSessionStore


class FakeGraphql:
    def __init__(self):
        self.calls = []

    def __call__(self, access_token, query, variables):
        self.calls.append((access_token, query, variables))
        if 'loginWithSso(input' in query:
            return {
                'loginWithSso': {
                    'url': 'https://www.gpters.org/gpters-oauth/authorize?response_type=code&state=oauth-state-1',
                }
            }
        if 'loginWithSsoCode' in query:
            return {
                'loginWithSsoCode': {
                    'accessToken': 'kakao-member-token',
                    'member': {'id': 'member-2', 'name': '카카오 사용자', 'username': 'kakao-user'},
                }
            }
        if 'loginNetwork' in query:
            return {
                'loginNetwork': {
                    'accessToken': 'member-token',
                    'member': {'id': 'member-1', 'name': '리남', 'username': 'rinam'},
                }
            }
        return {
            'addReply': {
                'id': 'reply-1',
                'createdAt': '2026-07-13T12:00:00Z',
                'mappingFields': variables['input']['mappingFields'],
                'owner': {'member': {'name': '리남', 'username': 'rinam'}},
            }
        }


class GptersClientTest(unittest.TestCase):
    def test_login_exchanges_credentials_for_member_token(self):
        graphql = FakeGraphql()
        client = GptersClient(graphql=graphql, guest_token_loader=lambda: 'guest-token')

        session = client.login('rinam@example.com', 'secret-password')

        self.assertEqual(session.access_token, 'member-token')
        self.assertEqual(session.member_name, '리남')
        self.assertEqual(graphql.calls[0][0], 'guest-token')
        self.assertEqual(
            graphql.calls[0][2],
            {'input': {'usernameOrEmail': 'rinam@example.com', 'password': 'secret-password'}},
        )

    def test_build_sso_url_requests_gpters_oauth_with_dashboard_callback(self):
        graphql = FakeGraphql()
        client = GptersClient(graphql=graphql, guest_token_loader=lambda: 'guest-token')

        url, state = client.build_sso_url('https://dashboard.example/api/gpters/kakao/callback')

        self.assertIn('/gpters-oauth/authorize', url)
        self.assertEqual(state, 'oauth-state-1')
        self.assertEqual(graphql.calls[0][2], {
            'input': {
                'type': 'oauth2',
                'callbackUrl': 'https://dashboard.example/api/gpters/kakao/callback',
            }
        })

    def test_login_with_sso_code_exchanges_callback_for_member_token(self):
        graphql = FakeGraphql()
        client = GptersClient(graphql=graphql, guest_token_loader=lambda: 'guest-token')

        session = client.login_with_sso_code('authorization-code', 'oauth-state-1')

        self.assertEqual(session.access_token, 'kakao-member-token')
        self.assertEqual(session.member_name, '카카오 사용자')
        self.assertEqual(graphql.calls[0][2], {
            'input': {'code': 'authorization-code', 'state': 'oauth-state-1'}
        })

    def test_add_reply_escapes_text_and_uses_gpters_reply_type(self):
        graphql = FakeGraphql()
        client = GptersClient(graphql=graphql, guest_token_loader=lambda: 'guest-token')

        reply = client.add_reply('member-token', 'post-1', '<script>alert(1)</script>\n두 번째 줄')

        token, query, variables = graphql.calls[0]
        self.assertEqual(token, 'member-token')
        self.assertIn('addReply', query)
        self.assertEqual(variables['postId'], 'post-1')
        self.assertEqual(variables['input']['postTypeId'], 'iIfJbmEWWuJ5uwC')
        content_field = variables['input']['mappingFields'][0]
        self.assertEqual(content_field['key'], 'content')
        self.assertEqual(
            json.loads(content_field['value']),
            '<p>&lt;script&gt;alert(1)&lt;/script&gt;<br>두 번째 줄</p>',
        )
        self.assertEqual(reply.id, 'reply-1')
        self.assertEqual(reply.author_name, '리남')


class GptersSessionStoreTest(unittest.TestCase):
    def test_session_token_is_random_and_can_be_revoked(self):
        store = GptersSessionStore()
        member = GptersMemberSession('member-token', 'member-1', '리남', 'rinam')

        session_id = store.create(member)

        self.assertNotEqual(session_id, member.access_token)
        self.assertEqual(store.get(session_id), member)
        store.revoke(session_id)
        self.assertIsNone(store.get(session_id))


if __name__ == '__main__':
    unittest.main()
