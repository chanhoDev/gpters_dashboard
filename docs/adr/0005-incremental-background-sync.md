# ADR 0005: Incremental synchronization outside the request path

## Status
Accepted

## Context
A complete BetterMode crawl reads every result page and rewrites every stored post even when nothing changed. Running that work while loading the dashboard would couple user-visible latency to the remote site and increase unnecessary database writes.

The remote site cannot announce a new post to this deployment, so a lightweight poll is still required.

## Decision
- Dashboard page requests read SQLite only and never trigger synchronization.
- Synchronization is incremental by default; `--full` is the explicit complete-crawl mode.
- Incremental runs fetch the newest BetterMode page first and compare content hashes plus reply counts against SQLite.
- A fully unchanged page stops the crawl immediately.
- If a page contains a new or changed post, continue until the first fully unchanged page or the configured page limit.
- An empty database automatically performs a complete crawl even in default mode.
- A script-only scheduler runs every 15 minutes and remains silent when `saved_count` and `updated_count` are both zero.
- Only new or changed posts produce a user notification.

## Consequences
Normal checks use one list page and perform no writes. A burst larger than one page is still captured because changed pages cause pagination to continue. Periodic explicit full crawls remain available for audits or source-contract changes.
