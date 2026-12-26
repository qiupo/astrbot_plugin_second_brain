# Backend REST API Contract

`astrbot_plugin_second_brain` is completely backend-agnostic. Any HTTP service implementing the endpoints below can power the plugin.

## Authentication (Optional)

If `api_token` is configured in the plugin, every request includes:

```http
Authorization: Bearer <api_token>
```

Your backend should leave `/health` and public podcast streaming paths (`/podcast/*`) readable without auth if you use WeChat Music Cards or podcast RSS players.

## Endpoints

### `GET /health`
```json
{"status": "ok", "version": "1.0.0"}
```

### `GET /api/stats`
```json
{
  "documents_total": 120,
  "by_source": {"obsidian": 100, "karakeep": 12, "transcript": 5, "note": 3},
  "chunks_total": 680,
  "links_total": 420,
  "links_resolved": 350,
  "tags_total": 90,
  "memories_active": 6,
  "inbox_pending": 2,
  "last_sync": "2026-01-01 08:00:00",
  "sync_state": {"running": false},
  "latest_episode": {"id": 1, "title": "Episode Title", "date_str": "2026-01-01"}
}
```
Only `documents_total`, `by_source`, and `chunks_total` are required; extra fields are displayed automatically when present.

### `POST /api/ask`
Request:
```json
{"query": "What notes do I have about RAG?", "session_id": "optional-id", "top_k": 6}
```
Response:
```json
{
  "session_id": "abc123",
  "answer": "Markdown/plain answer with [1] citations...",
  "sources": [
    {"index": 1, "source_label": "Obsidian", "folder": "Knowledge", "title": "RAG Notes"}
  ],
  "related_graph": [
    {"title": "Graph Retrieval"}
  ]
}
```

### `POST /api/ingest`
Accepts either a URL or plain text note:
```json
{"url": "https://example.com/article", "text": "optional note"}
```
or:
```json
{"text": "Idea to save", "title": "optional title", "folder": "Inbox"}
```
Response:
```json
{
  "ok": true,
  "title": "Saved Title",
  "summary": "One-sentence summary",
  "suggested_tags": ["ai", "notes"],
  "suggested_folder": "Knowledge",
  "related_links": [{"title": "Related Note", "wikilink": "[[Related Note]]"}],
  "obsidian_synced": false,
  "message": "Optional custom confirmation string"
}
```

### `POST /api/ingest/audio`
`multipart/form-data` with fields: `file` (audio bytes) and optional `title`. Returns the same JSON structure as `POST /api/ingest`.

### `GET /api/discover/resurface?count=3&ai=1`
```json
{
  "items": [
    {
      "title": "Old Note Title",
      "folder": "Ideas",
      "excerpt": "Short excerpt...",
      "reflection": "Why this note is worth revisiting today."
    }
  ]
}
```

### `GET /api/memories` & `POST /api/memories`
`GET`:
```json
{"memories": [{"id": 1, "category": "preference", "content": "Prefers concise summaries"}]}
```
`POST` request: `{"category": "general", "content": "..."}` -> `{"ok": true, "id": 1}`

### `GET /api/podcast/episodes`
```json
{
  "episodes": [
    {
      "id": 1,
      "date_str": "2026-01-01",
      "mode": "daily",
      "title": "Morning Briefing",
      "summary": "Short summary",
      "audio_file": "ep1.mp3",
      "public_audio_url": "https://brain.example.com/podcast/audio/ep1.mp3",
      "public_cover_url": "https://brain.example.com/podcast/cover.png",
      "duration_sec": 180
    }
  ]
}
```
Note: For WeChat Native Music Cards, `public_audio_url` and `public_cover_url` must use standard HTTP/HTTPS domains without explicit ports.

### `POST /api/podcast/generate`
Request: `{"force": true}` -> Response: `{"ok": true, "queued": true}`

### `POST /api/podcast/topic`
Request: `{"topic": "Knowledge Graphs"}` -> Response: `{"ok": true, "queued": true}`

### `POST /api/podcast/news`
Request: `{"date": "2026-01-01", "mode": "news", "item_ids": [1, 2]}` (all optional; `mode` may be `"news"` or `"daily"`) -> Response: `{"ok": true, "queued": true, "mode": "news"}`

### `POST /api/podcast/custom`
Request:
```json
{
  "title": "Optional Custom Title",
  "content": "Custom instructions, notes, or article text",
  "urls": ["https://example.com/article"],
  "item_ids": [1, 2],
  "doc_ids": ["obsidian:12"],
  "style": "deep_dive",
  "include_kb": true
}
```
Response: `{"ok": true, "queued": true, "mode": "custom"}`

### `GET /api/news/digest?date=YYYY-MM-DD`
`date` is optional (defaults to latest digest).
```json
{
  "digest": {
    "date_str": "2026-01-01",
    "title": "2026-01-01 Daily News Digest",
    "overview": "Short summary of today's top developments.",
    "item_count": 14,
    "obsidian_synced": 1,
    "karakeep_count": 14,
    "podcast_episode_id": 5
  },
  "items": [
    {
      "id": 1,
      "category": "AI",
      "source_name": "Example Feed",
      "title": "Original Title",
      "title_zh": "Localized Title",
      "summary_zh": "Concise summary",
      "url": "https://example.com/story",
      "score": 9.1,
      "selected": 1
    }
  ]
}
```

### `GET /api/news/digests?limit=10`
```json
{"digests": [{"date_str": "2026-01-01", "title": "Digest Title", "item_count": 14, "podcast_episode_id": 5}]}
```

### `POST /api/news/fetch`
Request: `{"force": true}` -> Response: `{"ok": true, "queued": true, "status": "started"}`

## Proactive Push Server (`POST /push`)

Exposed by this plugin when `push_server.enabled` is `true`:
- Headers: `Authorization: Bearer <push_server.auth_token>`
- Text push:
```json
{"target": "daily_radio", "kind": "text", "text": "Hello from scheduler!"}
```
- Music card / Voice podcast push:
```json
{
  "target": "daily_radio",
  "kind": "music",
  "title": "Morning Briefing",
  "singer": "Second Brain Radio",
  "url": "https://brain.example.com/podcast/audio/ep1.mp3",
  "audio_url": "https://brain.example.com/podcast/audio/ep1.mp3",
  "audio_path": "/podcast/audio/ep1.mp3",
  "cover_url": "https://brain.example.com/podcast/cover.png",
  "duration_sec": 180,
  "text": "Fallback summary shown if platform does not support music cards."
}
```
When `podcast_send_mode` is `voice_and_text` or `voice` (or `kind` is `"voice"`), the plugin fetches `audio_path` (preferred, relative to `api_base`) or `audio_url` and sends it as a native `Record` voice message (falling back to text if `duration_sec > 295` or download fails).
