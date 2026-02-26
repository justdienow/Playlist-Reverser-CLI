# SoundCloud API Quirks & Gotchas

## Auth header

Use `OAuth <token>`, not `Bearer <token>`.
Some endpoints silently accept both, but `OAuth` is what the docs specify.

## Pagination

- Add `linked_partitioning=true` to any collection endpoint
- Response includes `next_href` (full URL) when more pages exist
- `next_href` already has all params baked in - don't re-send your original params
- Default page size: 50. Max: 200.

## Track access levels

| Value | Meaning |
|-------|---------|
| `playable` | Fully streamable |
| `preview` | Short preview only |
| `blocked` | Metadata only, no stream |

Filter with `?access=playable` to skip non-streamable tracks.

## Client Credentials flow

- For public resources only (no user context)
- Basic auth header required: `Authorization: Basic Base64(client_id:client_secret)`
- Rate limited heavily - reuse tokens, don't request a new one per invocation

## Resolve endpoint

`GET /resolve?url=https://soundcloud.com/artist/track-slug`

Returns the full resource object for any SoundCloud permalink.
Useful when you have a URL but need the ID or other metadata.

## Known inconsistencies

- Some endpoints return a flat array, others wrap in `{ "collection": [...] }`
- The `stream_url` field is only present on playable tracks
- `playback_count` can be `null` for private or restricted tracks
