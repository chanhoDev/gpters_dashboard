# DECISIONS

- [ADR 0001: Source of truth and local runtime](adr/0001-source-of-truth-and-local-runtime.md)
- [ADR 0002: Crawler contract and dashboard boundaries](adr/0002-crawler-contract-and-dashboard-boundaries.md)
- [ADR 0003: Render GPters rich articles on demand](adr/0003-rich-article-rendering.md)
- [ADR 0004: Combine source comments with local dashboard discussion](adr/0004-source-and-local-comments.md)
- [ADR 0005: Incremental synchronization outside the request path](adr/0005-incremental-background-sync.md)

## Common modification patterns
- Parser changes require fixture updates and a service smoke test.
- Storage changes require schema review and repository tests.
- UI changes require browser smoke verification.
- Cross-cutting changes should be recorded in an ADR.
