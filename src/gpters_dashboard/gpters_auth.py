from __future__ import annotations

import json
import secrets
import time
from dataclasses import dataclass
from html import escape
from threading import Lock
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

from .bettermode import GRAPHQL_URL, extract_access_token

GPTERS_LOGIN_URL = 'https://www.gpters.org/auth/login/direct'
GPTERS_REPLY_POST_TYPE_ID = 'iIfJbmEWWuJ5uwC'

LOGIN_QUERY = """
query Login($input: LoginNetworkWithPasswordInput!) {
  loginNetwork(input: $input) {
    accessToken
    member { id name username }
  }
}
""".strip()

SSO_URL_QUERY = """
query LoginWithSso($input: SsoUrlInput!) {
  loginWithSso(input: $input) { url }
}
""".strip()

SSO_CODE_QUERY = """
query LoginWithSsoCode($input: LoginWithSsoCodeInput!) {
  loginWithSsoCode(input: $input) {
    accessToken
    member { id name username }
  }
}
""".strip()

ADD_REPLY_MUTATION = """
mutation AddReply($postId: ID!, $input: CreatePostInput!) {
  addReply(postId: $postId, input: $input) {
    id
    createdAt
    mappingFields { key type value }
    owner { member { name username } }
  }
}
""".strip()


class GptersAuthError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class GptersMemberSession:
    access_token: str
    member_id: str
    member_name: str
    username: str


@dataclass(frozen=True, slots=True)
class GptersReply:
    id: str
    author_name: str
    content: str
    created_at: str | None = None


class GptersSessionStore:
    def __init__(self, ttl_seconds: int = 8 * 60 * 60) -> None:
        self._ttl_seconds = ttl_seconds
        self._sessions: dict[str, tuple[float, GptersMemberSession]] = {}
        self._lock = Lock()

    def create(self, member: GptersMemberSession) -> str:
        session_id = secrets.token_urlsafe(32)
        with self._lock:
            self._sessions[session_id] = (time.monotonic() + self._ttl_seconds, member)
        return session_id

    def get(self, session_id: str | None) -> GptersMemberSession | None:
        if not session_id:
            return None
        with self._lock:
            stored = self._sessions.get(session_id)
            if stored is None:
                return None
            expires_at, member = stored
            if expires_at <= time.monotonic():
                self._sessions.pop(session_id, None)
                return None
            return member

    def revoke(self, session_id: str | None) -> None:
        if not session_id:
            return
        with self._lock:
            self._sessions.pop(session_id, None)


def _default_guest_token_loader() -> str:
    request = Request(
        GPTERS_LOGIN_URL,
        headers={'User-Agent': 'Mozilla/5.0 Chrome/126 Safari/537.36'},
    )
    try:
        with urlopen(request, timeout=20) as response:
            html = response.read().decode('utf-8', errors='replace')
    except (HTTPError, URLError) as exc:
        raise GptersAuthError('GPTers 로그인 페이지에 연결하지 못했습니다.') from exc
    try:
        return extract_access_token(html)
    except ValueError as exc:
        raise GptersAuthError('GPTers 로그인 토큰을 확인하지 못했습니다.') from exc


def _default_graphql(access_token: str, query: str, variables: dict[str, Any]) -> dict[str, Any]:
    request = Request(
        GRAPHQL_URL,
        data=json.dumps({'query': query, 'variables': variables}).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {access_token}',
            'User-Agent': 'Mozilla/5.0 Chrome/126 Safari/537.36',
            'Origin': 'https://www.gpters.org',
            'Referer': 'https://www.gpters.org/',
        },
        method='POST',
    )
    try:
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode('utf-8'))
    except HTTPError as exc:
        try:
            payload = json.loads(exc.read().decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise GptersAuthError('GPTers 요청이 거절되었습니다.') from exc
    except (URLError, TimeoutError) as exc:
        raise GptersAuthError('GPTers API에 연결하지 못했습니다.') from exc

    if payload.get('errors'):
        error = payload['errors'][0]
        code = str(error.get('code') or (error.get('extensions') or {}).get('code') or '')
        if code == '110':
            raise GptersAuthError('이메일 또는 비밀번호가 올바르지 않습니다.')
        if code == '102':
            raise GptersAuthError('GPTers에서 댓글 작성 권한을 확인할 수 없습니다.')
        raise GptersAuthError(str(error.get('message') or 'GPTers 요청에 실패했습니다.'))
    return payload.get('data') or {}


def _reply_html(content: str) -> str:
    lines = escape(content.strip()).splitlines()
    return f"<p>{'<br>'.join(lines)}</p>"


class GptersClient:
    def __init__(
        self,
        *,
        graphql: Callable[[str, str, dict[str, Any]], dict[str, Any]] = _default_graphql,
        guest_token_loader: Callable[[], str] = _default_guest_token_loader,
    ) -> None:
        self._graphql = graphql
        self._guest_token_loader = guest_token_loader

    @staticmethod
    def _member_session(result: dict[str, Any]) -> GptersMemberSession:
        member = result.get('member') or {}
        access_token = str(result.get('accessToken') or '')
        if not access_token or not member.get('id'):
            raise GptersAuthError('GPTers 로그인 응답을 확인하지 못했습니다.')
        return GptersMemberSession(
            access_token=access_token,
            member_id=str(member['id']),
            member_name=str(member.get('name') or member.get('username') or 'GPTers 사용자'),
            username=str(member.get('username') or ''),
        )

    def login(self, username_or_email: str, password: str) -> GptersMemberSession:
        data = self._graphql(
            self._guest_token_loader(),
            LOGIN_QUERY,
            {'input': {'usernameOrEmail': username_or_email, 'password': password}},
        )
        return self._member_session(data.get('loginNetwork') or {})

    def build_sso_url(self, callback_url: str) -> tuple[str, str]:
        data = self._graphql(
            self._guest_token_loader(),
            SSO_URL_QUERY,
            {'input': {'type': 'oauth2', 'callbackUrl': callback_url}},
        )
        url = str((data.get('loginWithSso') or {}).get('url') or '')
        state = parse_qs(urlparse(url).query).get('state', [''])[0]
        if not url or not state:
            raise GptersAuthError('GPTers 간편로그인 주소를 확인하지 못했습니다.')
        return url, state

    def login_with_sso_code(self, code: str, state: str) -> GptersMemberSession:
        data = self._graphql(
            self._guest_token_loader(),
            SSO_CODE_QUERY,
            {'input': {'code': code, 'state': state}},
        )
        return self._member_session(data.get('loginWithSsoCode') or {})

    def add_reply(self, access_token: str, post_id: str, content: str) -> GptersReply:
        content = content.strip()
        if not content:
            raise ValueError('댓글 내용을 입력하세요.')
        mapping_fields = [
            {
                'key': 'content',
                'type': 'html',
                'value': json.dumps(_reply_html(content), ensure_ascii=False),
            }
        ]
        data = self._graphql(
            access_token,
            ADD_REPLY_MUTATION,
            {
                'postId': post_id,
                'input': {
                    'postTypeId': GPTERS_REPLY_POST_TYPE_ID,
                    'mappingFields': mapping_fields,
                },
            },
        )
        result = data.get('addReply') or {}
        member = ((result.get('owner') or {}).get('member') or {})
        if not result.get('id'):
            raise GptersAuthError('GPTers 댓글 등록 응답을 확인하지 못했습니다.')
        return GptersReply(
            id=str(result['id']),
            author_name=str(member.get('name') or member.get('username') or 'GPTers 사용자'),
            content=content,
            created_at=result.get('createdAt'),
        )
