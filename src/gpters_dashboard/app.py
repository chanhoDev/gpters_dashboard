from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .presentation import serialize_case_post
from .gpters_auth import GptersAuthError, GptersClient, GptersSessionStore
from .rich_content import fetch_rich_article
from .service import SyncManager
from .storage import CaseRepository

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WEB_ROOT = PROJECT_ROOT / 'web'


@dataclass(slots=True)
class AppContext:
    repository: CaseRepository
    web_root: Path = DEFAULT_WEB_ROOT
    user_agent: str = "gpters-case-dashboard/0.1"
    timeout: int = 20
    rich_article_cache: dict[tuple[int, str], dict[str, Any]] = field(default_factory=dict)
    gpters_client: GptersClient = field(default_factory=GptersClient)
    gpters_sessions: GptersSessionStore = field(default_factory=GptersSessionStore)


class DashboardHTTPRequestHandler(BaseHTTPRequestHandler):
    server_version = "GptersDashboard/0.1"

    @property
    def context(self) -> AppContext:
        return self.server.context  # type: ignore[attr-defined]

    def log_message(self, fmt: str, *args: Any) -> None:  # pragma: no cover - noisy server logs
        return

    def _send_json(self, payload: Any, status: int = 200, *, headers: dict[str, str] | None = None) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _cookie_value(self, name: str) -> str | None:
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get('Cookie', ''))
        except Exception:
            return None
        morsel = cookie.get(name)
        return morsel.value if morsel else None

    def _gpters_session_id(self) -> str | None:
        return self._cookie_value('gpters_session')

    def _gpters_member(self):
        return self.context.gpters_sessions.get(self._gpters_session_id())

    def _session_cookie(self, session_id: str, *, clear: bool = False) -> str:
        max_age = 0 if clear else 8 * 60 * 60
        value = '' if clear else session_id
        parts = [f'gpters_session={value}', 'Path=/', 'HttpOnly', 'SameSite=Strict', f'Max-Age={max_age}']
        if self.headers.get('X-Forwarded-Proto', '').lower() == 'https':
            parts.append('Secure')
        return '; '.join(parts)

    def _oauth_state_cookie(self, state: str) -> str:
        parts = [f'gpters_oauth_state={state}', 'Path=/', 'HttpOnly', 'SameSite=Lax', 'Max-Age=600']
        if self.headers.get('X-Forwarded-Proto', '').lower() == 'https':
            parts.append('Secure')
        return '; '.join(parts)

    def _public_origin(self) -> str:
        scheme = self.headers.get('X-Forwarded-Proto', '').lower() or 'http'
        if scheme not in {'http', 'https'}:
            scheme = 'http'
        host = self.headers.get('Host', '127.0.0.1').strip()
        return f'{scheme}://{host}'

    def _send_redirect(self, location: str, *, cookie: str | None = None) -> None:
        self.send_response(302)
        self.send_header('Location', location)
        if cookie:
            self.send_header('Set-Cookie', cookie)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def _send_text(self, text: str, content_type: str = 'text/plain; charset=utf-8', status: int = 200) -> None:
        data = text.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get('Content-Length', '0') or '0')
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode('utf-8')
        return json.loads(raw or '{}')

    def _serve_static(self, relative: str) -> bool:
        path = (self.context.web_root / relative).resolve()
        if not str(path).startswith(str(self.context.web_root.resolve())):
            return False
        if not path.exists() or not path.is_file():
            return False
        content_type = 'text/plain; charset=utf-8'
        if path.suffix == '.html':
            content_type = 'text/html; charset=utf-8'
        elif path.suffix == '.js':
            content_type = 'application/javascript; charset=utf-8'
        elif path.suffix == '.css':
            content_type = 'text/css; charset=utf-8'
        self._send_text(path.read_text(encoding='utf-8'), content_type=content_type)
        return True

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        if path in {'/', '/index.html'}:
            if self._serve_static('index.html'):
                return
            self._send_text('Missing web/index.html', status=500)
            return
        if path in {'/app.js', '/login.js', '/styles.css'}:
            if self._serve_static(path.lstrip('/')):
                return
            self._send_text(f'Missing web asset: {path}', status=404)
            return
        if path == '/login.html':
            if self._serve_static('login.html'):
                return
            self._send_text('Missing web/login.html', status=500)
            return
        if path == '/api/health':
            self._send_json({'ok': True})
            return
        if path == '/api/gpters/kakao/start':
            callback_url = f'{self._public_origin()}/api/gpters/kakao/callback'
            try:
                authorization_url, state = self.context.gpters_client.build_sso_url(callback_url)
            except GptersAuthError:
                self._send_redirect('/login.html?error=oauth_start')
                return
            self._send_redirect(authorization_url, cookie=self._oauth_state_cookie(state))
            return
        if path == '/api/gpters/kakao/callback':
            query = parse_qs(parsed.query)
            code = query.get('code', [''])[0]
            state = query.get('state', [''])[0]
            expected_state = self._cookie_value('gpters_oauth_state')
            if query.get('error') or not code or not state or not expected_state or state != expected_state:
                self._send_redirect('/login.html?error=oauth_callback')
                return
            try:
                member = self.context.gpters_client.login_with_sso_code(code, state)
            except GptersAuthError:
                self._send_redirect('/login.html?error=oauth_exchange')
                return
            session_id = self.context.gpters_sessions.create(member)
            self._send_redirect('/', cookie=self._session_cookie(session_id))
            return
        if path == '/api/gpters/session':
            member = self._gpters_member()
            self._send_json({
                'authenticated': member is not None,
                'member': ({
                    'id': member.member_id,
                    'name': member.member_name,
                    'username': member.username,
                } if member else None),
            })
            return
        if path == '/api/posts':
            query = parse_qs(parsed.query)
            items = self.context.repository.list_cases(
                query=query.get('query', [''])[0],
                cohort=query.get('cohort', [None])[0],
                category=query.get('category', [None])[0],
                tag=query.get('tag', [None])[0],
                from_date=query.get('from', [None])[0],
                to_date=query.get('to', [None])[0],
                sort=query.get('sort', ['recent'])[0],
                limit=int(query.get('limit', ['10'])[0]),
                offset=int(query.get('offset', ['0'])[0]),
            )
            cohort = query.get('cohort', [None])[0] or '22기'
            local_counts = self.context.repository.local_comment_counts([item.id for item in items if item.id is not None])
            serialized_items = []
            for item in items:
                payload = serialize_case_post(item, cohort=cohort)
                local_count = local_counts.get(item.id or -1, 0)
                source_count = int(payload.get('source_comment_count') or 0)
                payload['local_comment_count'] = local_count
                payload['comment_count'] = source_count + local_count
                serialized_items.append(payload)
            category_counts = self.context.repository.category_counts(
                cohort=cohort,
                query=query.get('query', [''])[0],
                tag=query.get('tag', [None])[0],
                from_date=query.get('from', [None])[0],
                to_date=query.get('to', [None])[0],
            )
            self._send_json({
                'items': serialized_items,
                'count': len(items),
                'total': self.context.repository.count_filtered_cases(
                    query=query.get('query', [''])[0],
                    cohort=query.get('cohort', [None])[0],
                    category=query.get('category', [None])[0],
                    tag=query.get('tag', [None])[0],
                    from_date=query.get('from', [None])[0],
                    to_date=query.get('to', [None])[0],
                ),
                'categoryCounts': category_counts,
            })
            return
        if path.startswith('/api/posts/') and path.endswith('/comments'):
            parts = path.strip('/').split('/')
            if len(parts) != 4:
                self._send_json({'error': 'invalid comments path'}, status=400)
                return
            try:
                case_id = int(parts[2])
            except ValueError:
                self._send_json({'error': 'invalid id'}, status=400)
                return
            if not self.context.repository.get_case(case_id):
                self._send_json({'error': 'not found'}, status=404)
                return
            comments = self.context.repository.list_local_comments(case_id)
            self._send_json({'items': [asdict(comment) for comment in comments], 'count': len(comments)})
            return
        if path.startswith('/api/posts/') and path.endswith('/rich'):
            parts = path.strip('/').split('/')
            if len(parts) != 4:
                self._send_json({'error': 'invalid rich article path'}, status=400)
                return
            try:
                case_id = int(parts[2])
            except ValueError:
                self._send_json({'error': 'invalid id'}, status=400)
                return
            case = self.context.repository.get_case(case_id)
            if not case:
                self._send_json({'error': 'not found'}, status=404)
                return
            cache_key = (case_id, case.content_hash)
            cached = self.context.rich_article_cache.get(cache_key)
            if cached is not None:
                self._send_json(cached)
                return
            try:
                article = fetch_rich_article(
                    case.source_url,
                    user_agent=self.context.user_agent,
                    timeout=self.context.timeout,
                )
            except ValueError as exc:
                self._send_json({'error': str(exc)}, status=422)
                return
            except Exception:
                self._send_json({'error': 'could not load the original gpters article'}, status=502)
                return
            payload = {
                'contentHtml': article.html,
                'imageCount': article.image_count,
                'sourceUrl': case.source_url,
                'sourceCommentCount': max(int(case.raw_metadata.get('repliesCount') or 0), len(article.comments)),
                'sourceComments': [asdict(comment) for comment in article.comments],
            }
            if len(self.context.rich_article_cache) >= 128:
                self.context.rich_article_cache.pop(next(iter(self.context.rich_article_cache)))
            self.context.rich_article_cache[cache_key] = payload
            self._send_json(payload)
            return
        if path.startswith('/api/posts/'):
            try:
                case_id = int(path.rsplit('/', 1)[-1])
            except ValueError:
                self._send_json({'error': 'invalid id'}, status=400)
                return
            case = self.context.repository.get_case(case_id)
            if not case:
                self._send_json({'error': 'not found'}, status=404)
                return
            payload = serialize_case_post(case, cohort=case.cohort)
            local_count = self.context.repository.local_comment_counts([case_id]).get(case_id, 0)
            payload['local_comment_count'] = local_count
            payload['comment_count'] = int(payload.get('source_comment_count') or 0) + local_count
            self._send_json(payload)
            return
        if path == '/api/sync/runs':
            self._send_json({'items': [asdict(run) for run in self.context.repository.list_sync_runs()]})
            return
        self._send_json({'error': 'not found'}, status=404)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()
        except json.JSONDecodeError:
            self._send_json({'error': 'invalid json'}, status=400)
            return

        if path == '/api/gpters/login':
            username_or_email = str(body.get('usernameOrEmail') or '').strip()
            password = str(body.get('password') or '')
            if not username_or_email or not password:
                self._send_json({'error': '이메일과 비밀번호를 입력하세요.'}, status=400)
                return
            try:
                member = self.context.gpters_client.login(username_or_email, password)
            except GptersAuthError as exc:
                self._send_json({'error': str(exc)}, status=401)
                return
            session_id = self.context.gpters_sessions.create(member)
            self._send_json(
                {
                    'authenticated': True,
                    'member': {'id': member.member_id, 'name': member.member_name, 'username': member.username},
                },
                headers={'Set-Cookie': self._session_cookie(session_id)},
            )
            return

        if path == '/api/gpters/logout':
            session_id = self._gpters_session_id()
            self.context.gpters_sessions.revoke(session_id)
            self._send_json(
                {'authenticated': False, 'member': None},
                headers={'Set-Cookie': self._session_cookie('', clear=True)},
            )
            return

        if path.startswith('/api/posts/') and path.endswith('/source-comments'):
            parts = path.strip('/').split('/')
            if len(parts) != 4:
                self._send_json({'error': 'invalid source comments path'}, status=400)
                return
            try:
                case_id = int(parts[2])
            except ValueError:
                self._send_json({'error': 'invalid id'}, status=400)
                return
            member = self._gpters_member()
            if member is None:
                self._send_json({'error': 'GPTers 로그인이 필요합니다.'}, status=401)
                return
            case = self.context.repository.get_case(case_id)
            if not case:
                self._send_json({'error': 'not found'}, status=404)
                return
            if not case.source_id:
                self._send_json({'error': '원본 GPTers 게시글 ID가 없습니다.'}, status=422)
                return
            content = str(body.get('content') or '').replace('\x00', '').strip()
            if not content or len(content) > 2000:
                self._send_json({'error': 'content must be between 1 and 2000 characters'}, status=400)
                return
            try:
                reply = self.context.gpters_client.add_reply(member.access_token, case.source_id, content)
            except (GptersAuthError, ValueError) as exc:
                self._send_json({'error': str(exc)}, status=502)
                return
            for cache_key in [key for key in self.context.rich_article_cache if key[0] == case_id]:
                self.context.rich_article_cache.pop(cache_key, None)
            self._send_json(asdict(reply), status=201)
            return

        if path.startswith('/api/posts/') and path.endswith('/comments'):
            parts = path.strip('/').split('/')
            if len(parts) != 4:
                self._send_json({'error': 'invalid comments path'}, status=400)
                return
            try:
                case_id = int(parts[2])
            except ValueError:
                self._send_json({'error': 'invalid id'}, status=400)
                return
            if not self.context.repository.get_case(case_id):
                self._send_json({'error': 'not found'}, status=404)
                return
            author_name = str(body.get('authorName') or body.get('author_name') or '게스트').strip()
            content = str(body.get('content') or '').replace('\x00', '').strip()
            if not author_name or len(author_name) > 40:
                self._send_json({'error': 'authorName must be between 1 and 40 characters'}, status=400)
                return
            if not content or len(content) > 2000:
                self._send_json({'error': 'content must be between 1 and 2000 characters'}, status=400)
                return
            comment = self.context.repository.add_local_comment(
                case_id,
                author_name=author_name,
                content=content,
            )
            self._send_json(asdict(comment), status=201)
            return

        if path != '/api/sync':
            self._send_json({'error': 'not found'}, status=404)
            return
        source_url = body.get('sourceUrl') or body.get('source_url')
        if not source_url:
            self._send_json({'error': 'sourceUrl is required'}, status=400)
            return
        target_cohort = body.get('targetCohort') or body.get('target_cohort') or '22기'
        max_pages = int(body.get('maxPages') or body.get('max_pages') or 5)
        full = bool(body.get('full', False))
        manager = SyncManager(self.context.repository, user_agent=self.context.user_agent, timeout=self.context.timeout)
        result = manager.run(
            source_url=source_url,
            target_cohort=target_cohort,
            max_pages=max_pages,
            incremental=not full,
        )
        self._send_json({
            'discoveredCount': result.discovered_count,
            'savedCount': result.saved_count,
            'skippedCount': result.skipped_count,
            'failedCount': result.failed_count,
            'updatedCount': result.updated_count,
            'removedCount': result.removed_count,
            'run': asdict(result.run),
            'details': result.details,
        })


@dataclass(slots=True)
class DashboardServer:
    context: AppContext
    host: str = '127.0.0.1'
    port: int = 8000

    def create_httpd(self) -> ThreadingHTTPServer:
        httpd = ThreadingHTTPServer((self.host, self.port), DashboardHTTPRequestHandler)
        httpd.context = self.context  # type: ignore[attr-defined]
        return httpd

    def serve_forever(self) -> None:
        httpd = self.create_httpd()
        print(f'Serving on http://{self.host}:{self.port}')
        httpd.serve_forever()
