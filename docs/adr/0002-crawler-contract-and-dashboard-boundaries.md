# ADR 0002: Crawler contract and dashboard boundaries

## Status
Accepted

## Context
The crawler must tolerate source-site changes while the dashboard remains stable.

## Decision
- The crawler stores canonical fields: `source_url`, `cohort`, `title`, `author_name`, `published_at`, `summary`, `content`, `tags`, and `fetched_at`.
- The dashboard consumes API responses only; it should not know about parsing heuristics or SQLite schema details.
- Sync runs are stored separately from posts so crawl health can be reviewed over time.

## Consequences
- Crawl heuristics can evolve without rewriting the dashboard.
- Dashboard bugs and crawler bugs can be isolated more easily.
- New source-site fields can be added incrementally.
