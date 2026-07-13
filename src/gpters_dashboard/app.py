from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .presentation import serialize_case_post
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



class DashboardHTTPRequestHandler(BaseHTTPRequestHandler):
    server_version = "GptersDashboard/0.1"

    @property
    def context(self) -> AppContext:
        return self.server.context  # type: ignore[attr-defined]

    def log_message(self, fmt: str, *args: Any) -> None:  # pragma: no cover - noisy server logs
        return

    def _send_json(self, payload: Any, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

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
        if path in {'/app.js', '/styles.css'}:
            if self._serve_static(path.lstrip('/')):
                return
            self._send_text(f'Missing web asset: {path}', status=404)
            return

        if path == '/api/health':
            self._send_json({'ok': True})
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
