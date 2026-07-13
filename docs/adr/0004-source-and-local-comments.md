# ADR 0004: Combine source comments with local dashboard discussion

## Status
Accepted

## Context
GPTers exposes public reply counts through BetterMode search results and embeds public reply bodies in the detail page's `__BM_DATA__`. Publishing a reply back to GPTers requires an authenticated member session and must not be attempted with the public page access token or an impersonated user.

## Decision
- Store BetterMode `repliesCount` in each post's raw metadata during synchronization and expose it in list responses.
- Extract public source reply author, timestamp, avatar, and text from the selected detail page's embedded BetterMode data.
- Display source replies as read-only entries labelled `GPTers 원본`.
- Add a separate `local_comments` SQLite table for comments written inside this dashboard.
- Display local entries labelled `대시보드`, and clearly state that they are not published to GPTers.
- Validate local author names to 1–40 characters and comment bodies to 1–2000 characters; render them as escaped plain text.
- Show list counts as source replies plus local dashboard comments.

## Consequences
Users can read the public GPTers discussion and write comments immediately without sharing GPTers credentials. Dashboard comments remain local to this deployment. Posting directly to GPTers would require a future authenticated OAuth/session integration with explicit user consent.
