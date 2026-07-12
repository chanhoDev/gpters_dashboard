from __future__ import annotations

import argparse
import json
from pathlib import Path

from .app import AppContext, DashboardServer
from .fetcher import HttpFetcher
from .service import SyncManager
from .storage import CaseRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='gpters-dashboard')
    sub = parser.add_subparsers(dest='command', required=True)

    init_db = sub.add_parser('init-db', help='Create the SQLite schema')
    init_db.add_argument('--db', default='data/gpters.sqlite3')

    sync = sub.add_parser('sync', help='Crawl gpters and upsert posts')
    sync.add_argument('--db', default='data/gpters.sqlite3')
    sync.add_argument('--source-url', required=True)
    sync.add_argument('--cohort', default='22기')
    sync.add_argument('--max-pages', type=int, default=5)
    sync.add_argument('--timeout', type=int, default=20)
    sync.add_argument('--user-agent', default='gpters-case-dashboard/0.1')

    serve = sub.add_parser('serve', help='Run the dashboard server')
    serve.add_argument('--db', default='data/gpters.sqlite3')
    serve.add_argument('--host', default='127.0.0.1')
    serve.add_argument('--port', type=int, default=8000)
    serve.add_argument('--web-root', default='web')
    serve.add_argument('--timeout', type=int, default=20)
    serve.add_argument('--user-agent', default='gpters-case-dashboard/0.1')

    return parser


def cmd_init_db(args: argparse.Namespace) -> int:
    CaseRepository(Path(args.db))
    print(f'Initialized database at {args.db}')
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    repo = CaseRepository(Path(args.db))
    manager = SyncManager(repo, user_agent=args.user_agent, timeout=args.timeout)
    result = manager.run(source_url=args.source_url, target_cohort=args.cohort, max_pages=args.max_pages)
    print(json.dumps({
        'discovered_count': result.discovered_count,
        'saved_count': result.saved_count,
        'skipped_count': result.skipped_count,
        'failed_count': result.failed_count,
        'updated_count': result.updated_count,
        'run_id': result.run.id,
        'status': result.run.status,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    repo = CaseRepository(Path(args.db))
    context = AppContext(repository=repo, web_root=Path(args.web_root), user_agent=args.user_agent, timeout=args.timeout)
    DashboardServer(context=context, host=args.host, port=args.port).serve_forever()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == 'init-db':
        return cmd_init_db(args)
    if args.command == 'sync':
        return cmd_sync(args)
    if args.command == 'serve':
        return cmd_serve(args)
    raise SystemExit(1)


if __name__ == '__main__':
    raise SystemExit(main())
