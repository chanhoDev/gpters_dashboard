# ADR 0005: Incremental synchronization outside the request path

## Status
Accepted

## Context
A complete BetterMode crawl reads every result page and rewrites every stored post even when nothing changed. Running that work while loading the dashboard would couple user-visible latency to the remote site and increase unnecessary database writes.

The remote site cannot announce a new post to this deployment, so a lightweight poll is still required.

## Decision
- Dashboard page requests read SQLite only and never trigger synchronization.
- Synchronization is incremental by default; `--full` is the explicit complete-crawl mode.
- Incremental runs check the newest page of each of the 21 configured cohort tags and compare content hashes plus reply counts against SQLite.
- A fully unchanged tag page stops pagination for that tag immediately.
- If a tag page contains a new or changed post, continue that tag until the first fully unchanged page or the configured per-tag page limit.
- An empty database automatically performs a complete crawl even in default mode.
- A script-only scheduler runs every 15 minutes and remains silent when `saved_count` and `updated_count` are both zero.
- Only new or changed posts produce a user notification.

## Consequences
Normal checks fetch one newest page for each of the 21 cohort tags and perform no writes when all records are unchanged. The work runs outside the dashboard request path. A burst larger than one page is still captured because changed tag pages cause pagination to continue. Periodic explicit full crawls remain available for audits or source-contract changes.
