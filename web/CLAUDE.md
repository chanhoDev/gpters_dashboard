# web/ module guide

## Purpose
- `web/` is the browser-facing dashboard.
- It should be a thin client: fetch JSON from `/api/*` and render state.

## Quick commands
```bash
python3 -m http.server 8001 --directory web
```

## Files
- `web/index.html` — layout and controls
- `web/styles.css` — visual system
- `web/app.js` — data loading, filtering, sync action

## Design rules
- Keep the source URL input visible so sync can be triggered from the UI.
- Filter and sort should remain client-side after the initial fetch.
- The detail panel must always show the selected source URL.

## Gotchas
- The server returns camelCase fields for the dashboard API.
- Keep asset names stable because the server serves them by path.
- **Note:** if API shapes change, update the UI and the API smoke test together.
