# ADR 0003: Render GPters rich articles on demand

## Status
Accepted

## Context
The BetterMode search API supplies `textContent`, which is sufficient for search and summaries but drops headings, images, links, lists, blockquotes, and other semantic article structure. Storing that field alone made the dashboard detail modal visibly different from the original GPters article.

Persisting unsanitized page HTML would introduce stale copies and cross-site scripting risk. Fetching arbitrary URLs from a dashboard endpoint would also create an SSRF risk.

## Decision
- Keep normalized plain text in `case_posts.content` for search and fallback rendering.
- Add `GET /api/posts/{id}/rich` to fetch the selected post from its stored source URL on demand.
- Permit only HTTPS URLs on `gpters.org` or its subdomains.
- Extract only the first `article.prose` element.
- Sanitize the article through a semantic allowlist before returning HTML to the browser.
- Preserve headings, paragraphs, blockquotes, lists, links, code, tables, figures, and images; remove scripts, event handlers, embedded frames, and unsafe URL schemes.
- Cache sanitized output in memory by `(case_id, content_hash)` so repeated opens avoid another remote request and cache entries invalidate when synchronized content changes.
- Keep the saved plain-text content as a visible fallback when the original page cannot be fetched.

## Consequences
The modal can reproduce the original GPters article hierarchy and imagery without changing the database schema. The first open of an uncached article depends on GPters availability, while later opens in the same server process are local. The sanitizer must be updated deliberately if GPters introduces new semantic content types.
