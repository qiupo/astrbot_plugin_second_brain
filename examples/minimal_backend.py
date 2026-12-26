"""Minimal runnable FastAPI starter backend for astrbot_plugin_second_brain.

Run:
    pip install fastapi uvicorn python-multipart
    uvicorn examples.minimal_backend:app --host 127.0.0.1 --port 8270
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from fastapi import FastAPI, File, Form, UploadFile

app = FastAPI(title="Minimal Second Brain Backend")

NOTES: list[dict[str, Any]] = [
    {"title": "Welcome", "folder": "Inbox", "content": "Hello from the minimal Second Brain backend!"}
]
MEMORIES: list[dict[str, Any]] = []
EPISODES: list[dict[str, Any]] = []


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "version": "0.1.0"}


@app.get("/api/stats")
def stats() -> dict[str, Any]:
    return {
        "documents_total": len(NOTES),
        "by_source": {"note": len(NOTES)},
        "chunks_total": len(NOTES),
        "memories_active": len(MEMORIES),
        "last_sync": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sync_state": {"running": False},
        "latest_episode": EPISODES[-1] if EPISODES else None,
    }


@app.post("/api/ask")
def ask(payload: dict[str, Any]) -> dict[str, Any]:
    query = str(payload.get("query") or "").strip()
    hits = [n for n in NOTES if query.lower() in (n["title"] + n["content"]).lower()] or NOTES[:2]
    answer = f"Found {len(hits)} matching note(s) for '{query}':\n" + "\n".join(
        f"[{i}] {h['title']}: {h['content'][:120]}" for i, h in enumerate(hits, start=1)
    )
    sources = [{"index": i, "source_label": "Note", "folder": h["folder"], "title": h["title"]} for i, h in enumerate(hits, start=1)]
    return {"session_id": payload.get("session_id") or "demo", "answer": answer, "sources": sources, "related_graph": []}


@app.post("/api/ingest")
def ingest(payload: dict[str, Any]) -> dict[str, Any]:
    text = str(payload.get("text") or payload.get("url") or "").strip()
    title = str(payload.get("title") or text[:24] or "Quick Note").strip()
    NOTES.append({"title": title, "folder": str(payload.get("folder") or "Inbox"), "content": text})
    return {
        "ok": True,
        "title": title,
        "summary": text[:80],
        "suggested_tags": ["inbox"],
        "suggested_folder": "Inbox",
        "related_links": [],
        "obsidian_synced": False,
        "message": f"Saved '{title}' to demo store.",
    }


@app.post("/api/ingest/audio")
async def ingest_audio(file: UploadFile = File(...), title: str = Form("")):
    size = len(await file.read())
    label = title or file.filename or "voice.wav"
    NOTES.append({"title": label, "folder": "Inbox", "content": f"Uploaded audio ({size} bytes)"})
    return {"ok": True, "title": label, "summary": f"Received {size} bytes", "suggested_folder": "Inbox"}


@app.get("/api/discover/resurface")
def resurface(count: int = 3, ai: int = 1) -> dict[str, Any]:
    items = [{"title": n["title"], "folder": n["folder"], "excerpt": n["content"][:120], "reflection": "Demo resurfacing item."} for n in NOTES[:count]]
    return {"items": items}


@app.get("/api/memories")
def list_memories() -> dict[str, Any]:
    return {"memories": MEMORIES}


@app.post("/api/memories")
def add_memory(payload: dict[str, Any]) -> dict[str, Any]:
    mid = len(MEMORIES) + 1
    MEMORIES.append({"id": mid, "category": payload.get("category", "general"), "content": payload.get("content", "")})
    return {"ok": True, "id": mid}


@app.get("/api/podcast/episodes")
def list_episodes() -> dict[str, Any]:
    return {"episodes": list(reversed(EPISODES))}


@app.post("/api/podcast/generate")
def gen_podcast(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"ok": True, "queued": True}


@app.post("/api/podcast/topic")
def gen_topic(payload: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "queued": True, "topic": payload.get("topic", "")}
