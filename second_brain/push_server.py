"""Lightweight aiohttp server for proactive text & Music Card pushes."""

from __future__ import annotations

import base64
import logging
import secrets
from typing import Any, Callable

from aiohttp import web

from .config import PluginConfig
from .music_card import prepare_music_card, to_astrbot_music

logger = logging.getLogger("astrbot_plugin_second_brain.push_server")


class PushServer:
    def __init__(
        self,
        *,
        get_config: Callable[[], PluginConfig],
        send_message: Callable[[str, Any], Any],
        message_chain_cls: Any,
        plain_cls: Any,
        music_cls: Any,
        record_cls: Any = None,
        download_audio: Callable[[str], Any] | None = None,
    ) -> None:
        self._get_config = get_config
        self._send_message = send_message
        self._chain_cls = message_chain_cls
        self._plain_cls = plain_cls
        self._music_cls = music_cls
        self._record_cls = record_cls
        self._download_audio = download_audio
        self._runner: web.AppRunner | None = None
        self._site: web.TCPSite | None = None
        self.running = False

    def _auth_ok(self, request: web.Request, cfg: PluginConfig) -> bool:
        expected = cfg.push_server.auth_token
        if not expected:
            return False
        auth = request.headers.get("Authorization", "")
        if not auth.lower().startswith("bearer "):
            return False
        provided = auth[7:].strip()
        return bool(provided) and secrets.compare_digest(provided, expected)

    def _resolve_target_umo(self, target_name: str, cfg: PluginConfig) -> str | None:
        for t in cfg.push_server.push_targets:
            if t.enabled and t.name == target_name:
                return t.umo
        return None

    async def handle_health(self, request: web.Request) -> web.Response:
        cfg = self._get_config()
        return web.json_response({
            "ok": True,
            "targets": [t.name for t in cfg.push_server.push_targets if t.enabled],
        })

    async def handle_push(self, request: web.Request) -> web.Response:
        cfg = self._get_config()
        if not cfg.push_server.auth_token:
            return web.json_response({"ok": False, "error": "push_server.auth_token not configured"}, status=503)
        if not self._auth_ok(request, cfg):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "invalid json"}, status=400)

        target_name = str(body.get("target") or "").strip()
        umo = str(body.get("umo") or "").strip() or (self._resolve_target_umo(target_name, cfg) if target_name else "")
        if not umo:
            return web.json_response({"ok": False, "error": f"unknown target: {target_name!r}"}, status=404)

        kind = str(body.get("kind") or "text").strip().lower()
        text = str(body.get("text") or "").strip()

        use_voice = (
            (kind == "voice" or (kind == "music" and cfg.podcast_send_mode in {"voice", "voice_and_text"}))
            and self._record_cls is not None
            and self._download_audio is not None
        )
        if use_voice:
            title = str(body.get("title") or "AI 播客").strip()
            link = str(body.get("audio_url") or body.get("url") or "").strip()
            summary_lines = [f"🎧 《{title}》"]
            if text:
                summary_lines.append(text)
            if link:
                summary_lines.append(link)
            fallback = "\n".join(summary_lines).strip()

            dur_val = body.get("duration_sec")
            if isinstance(dur_val, (int, float)) and dur_val > 295:
                await self._send_message(umo, self._chain_cls(chain=[self._plain_cls(f"{fallback}\n（时长超过 5 分钟微信语音上限，请点击链接收听）")]))
                return web.json_response({"ok": True, "kind": "text_fallback", "reason": "duration_exceeded"})

            audio_source = str(body.get("audio_path") or body.get("audio_url") or body.get("url") or "").strip()
            try:
                audio_bytes = await self._download_audio(audio_source)
                rec = self._record_cls.fromBase64(base64.b64encode(audio_bytes).decode("ascii"))
                chain = [self._plain_cls(fallback), rec] if cfg.podcast_send_mode == "voice_and_text" else [rec]
                await self._send_message(umo, self._chain_cls(chain=chain))
                return web.json_response({"ok": True, "kind": "voice", "target": target_name or umo})
            except Exception as exc:
                logger.warning("Voice push failed, falling back to text: %s", exc)
                await self._send_message(umo, self._chain_cls(chain=[self._plain_cls(fallback)]))
                return web.json_response({"ok": True, "kind": "text_fallback", "reason": str(exc)[:160] or "send_error"})

        if kind == "music":
            page_url = cfg.podcast_card_page_url or str(body.get("url") or body.get("audio_url") or "")
            card = prepare_music_card(
                title=str(body.get("title") or ""),
                url=page_url,
                audio_url=str(body.get("audio_url") or ""),
                singer=str(body.get("singer") or cfg.podcast_singer_label),
                duration_sec=body.get("duration_sec"),
                cover_url=str(body.get("cover_url") or cfg.podcast_cover_url),
            )
            if card.ok:
                try:
                    music_comp = to_astrbot_music(card, self._music_cls)
                    await self._send_message(umo, self._chain_cls(chain=[music_comp]))
                    if text and cfg.podcast_send_mode == "music_and_text":
                        await self._send_message(umo, self._chain_cls(chain=[self._plain_cls(text)]))
                    return web.json_response({"ok": True, "kind": "music", "target": target_name or umo})
                except Exception as exc:
                    logger.warning("Music card push failed, falling back to text: %s", exc)
            # Graceful fallback to text+link
            fallback = f"🎧 《{card.title or body.get('title', '播客')}》\n{text}\n{body.get('audio_url') or body.get('url') or ''}".strip()
            await self._send_message(umo, self._chain_cls(chain=[self._plain_cls(fallback)]))
            return web.json_response({"ok": True, "kind": "text_fallback", "reason": card.reason or "send_error"})

        if not text:
            return web.json_response({"ok": False, "error": "text is required"}, status=400)
        await self._send_message(umo, self._chain_cls(chain=[self._plain_cls(text)]))
        return web.json_response({"ok": True, "kind": "text", "target": target_name or umo})

    async def start(self) -> None:
        cfg = self._get_config()
        if not cfg.push_server.enabled:
            return
        app = web.Application()
        app.router.add_get("/health", self.handle_health)
        app.router.add_post("/push", self.handle_push)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        self._site = web.TCPSite(self._runner, cfg.push_server.host, cfg.push_server.port)
        await self._site.start()
        self.running = True
        logger.info("Second Brain push server listening on %s:%s", cfg.push_server.host, cfg.push_server.port)

    async def stop(self) -> None:
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None
            self._site = None
        self.running = False
