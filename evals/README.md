# Evals

This directory keeps lightweight agent-facing checks for the crawler/dashboard project.

## Current checks
- `smoke_sync.md` — end-to-end sanity criteria for one crawl run
- `smoke_sync.json` — expected fields for the sync summary

## How to use
Run the unittests first, then replay one local sync against a fixture server and compare the observed summary with the expected JSON.
