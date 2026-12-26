"""Async HTTP client implementing the Second Brain backend REST contract."""

from __future__ import annotations

from typing import Any

import aiohttp


class SecondBrainClient:
    def __init__(self, api_base: str, api_token: str = "", timeout_seconds: int = 90) -> None:
        self.api_base = api_base.rstrip("/")
        self.api_token = api_token.strip()
        self.timeout_seconds = timeout_seconds

    def _headers(self) -> dict[str, str]:
        if not self.api_token:
            return {}
        return {"Authorization": f"Bearer {self.api_token}"}

    async def _request(self, method: str, path: str, *, json_body: dict[str, Any] | None = None, params: dict[str, Any] | None = None, data: aiohttp.FormData | None = None, timeout: float | None = None) -> dict[str, Any]:
        url = f"{self.api_base}{path}"
        to = aiohttp.ClientTimeout(total=timeout or self.timeout_seconds)
        async with aiohttp.ClientSession(timeout=to, headers=self._headers()) as session:
            async with session.request(method, url, json=json_body, params=params, data=data) as resp:
                if resp.status >= 400:
                    text = (await resp.text())[:300]
                    raise RuntimeError(f"HTTP {resp.status}: {text}")
                return await resp.json()

    async def health(self) -> dict[str, Any]:
        return await self._request("GET", "/health", timeout=10)

    async def stats(self) -> dict[str, Any]:
        return await self._request("GET", "/api/stats", timeout=15)

    async def ask(self, query: str, *, session_id: str = "", top_k: int = 6) -> dict[str, Any]:
        body: dict[str, Any] = {"query": query, "top_k": top_k}
        if session_id:
            body["session_id"] = session_id
        return await self._request("POST", "/api/ask", json_body=body)

    async def ingest_url(self, url: str, note: str = "") -> dict[str, Any]:
        return await self._request("POST", "/api/ingest", json_body={"url": url, "text": note}, timeout=45)

    async def ingest_note(self, text: str, *, title: str = "", folder: str = "") -> dict[str, Any]:
        body: dict[str, Any] = {"text": text}
        if title:
            body["title"] = title
        if folder:
            body["folder"] = folder
        return await self._request("POST", "/api/ingest", json_body=body, timeout=45)

    async def ingest_audio(self, audio_bytes: bytes, filename: str = "voice.wav", title: str = "") -> dict[str, Any]:
        form = aiohttp.FormData()
        form.add_field("file", audio_bytes, filename=filename, content_type="application/octet-stream")
        form.add_field("title", title)
        return await self._request("POST", "/api/ingest/audio", data=form, timeout=max(120, self.timeout_seconds))

    async def list_episodes(self) -> dict[str, Any]:
        return await self._request("GET", "/api/podcast/episodes", timeout=15)

    async def generate_podcast(self, *, force: bool = True) -> dict[str, Any]:
        return await self._request("POST", "/api/podcast/generate", json_body={"force": force}, timeout=20)

    async def generate_topic_podcast(self, topic: str) -> dict[str, Any]:
        return await self._request("POST", "/api/podcast/topic", json_body={"topic": topic}, timeout=20)

    async def resurface(self, count: int = 3) -> dict[str, Any]:
        return await self._request("GET", "/api/discover/resurface", params={"count": count, "ai": 1}, timeout=45)

    async def list_memories(self) -> dict[str, Any]:
        return await self._request("GET", "/api/memories", timeout=15)

    async def add_memory(self, content: str, category: str = "general") -> dict[str, Any]:
        return await self._request("POST", "/api/memories", json_body={"content": content, "category": category}, timeout=15)

    async def download_audio(self, path_or_url: str, *, max_bytes: int = 24 * 1024 * 1024) -> bytes:
        ref = (path_or_url or "").strip()
        if not ref:
            raise RuntimeError("empty audio reference")
        if ref.startswith(("http://", "https://")):
            url = ref
        else:
            url = f"{self.api_base}/{ref.lstrip('/')}"
        to = aiohttp.ClientTimeout(total=max(60, self.timeout_seconds))
        async with aiohttp.ClientSession(timeout=to, headers=self._headers()) as session:
            async with session.get(url) as resp:
                if resp.status >= 400:
                    text = (await resp.text())[:200]
                    raise RuntimeError(f"audio HTTP {resp.status}: {text}")
                buf = bytearray()
                async for chunk in resp.content.iter_chunked(65536):
                    buf.extend(chunk)
                    if len(buf) > max_bytes:
                        raise RuntimeError(f"audio exceeds max size ({max_bytes} bytes)")
        if not buf:
            raise RuntimeError("downloaded audio is empty")
        return bytes(buf)
