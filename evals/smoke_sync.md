# Smoke Sync Eval

## Goal
Verify that a local fixture server can be crawled end-to-end and that the dashboard backend stores only the target cohort.

## Expected signal
- `discovered_count`: 2
- `saved_count`: 1 (or `updated_count`: 1 on rerun)
- `skipped_count`: 1
- `failed_count`: 0
- `status`: `success`

## Command outline
1. Start a static file server for the HTML fixtures.
2. Post `/api/sync` to the dashboard with the fixture source URL and `maxPages=1`.
3. Query `/api/posts?cohort=22기` and confirm one stored case.
