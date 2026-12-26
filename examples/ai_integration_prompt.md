# Prompt for AI Coding Assistants (Adapt Any Backend)

Copy and paste the prompt below into Claude / ChatGPT / Cursor when wiring your own knowledge base, RAG pipeline, or podcast generator to `astrbot_plugin_second_brain`:

```text
Please build a thin FastAPI adapter service that exposes the REST API required by
`astrbot_plugin_second_brain` (see `docs/BACKEND_SPEC.md` and `examples/minimal_backend.py`):

1. Implement `GET /health`, `GET /api/stats`, `POST /api/ask`, `POST /api/ingest`,
   `POST /api/ingest/audio`, `GET /api/discover/resurface`, `GET/POST /api/memories`,
   `GET /api/podcast/episodes`, `POST /api/podcast/generate`, and `POST /api/podcast/topic`.
2. Connect them to my existing backend: <DESCRIBE YOUR STACK: e.g. Dify / FastGPT / Obsidian folder / n8n / TTS>.
3. Protect `/api/*` with optional Bearer token auth via `API_TOKEN` env var, while leaving
   `/health` and `/podcast/*` accessible for streaming and RSS readers.
4. For podcast delivery as native WeChat Music Cards, serve MP3 audio with GET/HEAD + Range
   support and ensure `public_audio_url` / `public_cover_url` use a standard HTTPS domain
   without explicit port numbers.
5. After generating a new podcast episode, POST a `kind: "music"` payload to
   `<PLUGIN_PUSH_URL>/push` using `Authorization: Bearer <PLUGIN_PUSH_TOKEN>`.
```
