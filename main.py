"""AstrBot plugin entry point for astrbot_plugin_second_brain."""

from __future__ import annotations

import asyncio
import base64
import re
from pathlib import Path
from typing import Any

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.message_components import Music, Plain, Record, Reply
from astrbot.api.star import Context, Star

from .second_brain import PLUGIN_VERSION
from .second_brain.auth import SenderContext, check_access
from .second_brain.client import SecondBrainClient
from .second_brain.commands import (
    URL_RE,
    extract_arg,
    extract_first_url,
    format_ask_reply,
    format_doctor_reply,
    format_episode_list,
    format_episode_text,
    format_news_digest_reply,
    format_news_list_reply,
    format_stats_reply,
)
from .second_brain.config import PluginConfig
from .second_brain.music_card import prepare_music_card, to_astrbot_music
from .second_brain.push_server import PushServer


class SecondBrainPlugin(Star):
    """Cross-platform AstrBot Second Brain & AI Podcast plugin."""

    def __init__(self, context: Context, config: AstrBotConfig | dict[str, Any] | None = None) -> None:
        super().__init__(context)
        self.context = context
        self.raw_config = config if config is not None else {}
        self._sessions: dict[str, str] = {}
        self._push_server: PushServer | None = None

    def _cfg(self) -> PluginConfig:
        return PluginConfig.from_raw(self.raw_config if isinstance(self.raw_config, dict) else dict(self.raw_config))

    def _client(self) -> SecondBrainClient:
        cfg = self._cfg()
        return SecondBrainClient(cfg.api_base, api_token=cfg.api_token, timeout_seconds=cfg.request_timeout_seconds)

    async def initialize(self) -> None:
        cfg = self._cfg()
        if not cfg.push_server.enabled:
            return
        self._push_server = PushServer(
            get_config=self._cfg,
            send_message=self.context.send_message,
            message_chain_cls=MessageChain,
            plain_cls=Plain,
            music_cls=Music,
            record_cls=Record,
            download_audio=lambda p: self._client().download_audio(p),
        )
        try:
            await self._push_server.start()
        except Exception as exc:
            logger.error("Failed to start Second Brain push server: %s", exc)

    async def terminate(self) -> None:
        if self._push_server is not None:
            await self._push_server.stop()

    def _sender_ctx(self, event: AstrMessageEvent) -> SenderContext:
        is_admin = False
        try:
            is_admin = bool(event.is_admin())
        except Exception:
            is_admin = False
        plat_name = str(getattr(event, "get_platform_name", lambda: "")() or "")
        plat_id = str(getattr(event, "get_platform_id", lambda: "")() or "")
        group_id = str(getattr(event, "get_group_id", lambda: "")() or "")
        umo = str(getattr(event, "unified_msg_origin", "") or "")
        return SenderContext(
            sender_id=str(getattr(event, "get_sender_id", lambda: "")() or ""),
            platform_name=plat_name,
            platform_id=plat_id,
            group_id=group_id,
            is_admin=is_admin,
            umo=umo,
        )

    def _allowed(self, event: AstrMessageEvent) -> bool:
        return check_access(self._sender_ctx(event), self._cfg())

    async def _extract_reply_payload(self, event: AstrMessageEvent) -> tuple[str, bytes | None, str]:
        try:
            comps = event.get_messages() or []
        except Exception:
            comps = []
        for comp in comps:
            if not isinstance(comp, Reply):
                continue
            r_text = str(getattr(comp, "message_str", "") or "").strip()
            chain = getattr(comp, "chain", None) or []
            parts: list[str] = []
            audio_bytes: bytes | None = None
            audio_name = "voice.wav"
            for sub in chain:
                if isinstance(sub, Plain):
                    t = str(getattr(sub, "text", "") or "").strip()
                    if t:
                        parts.append(t)
                elif isinstance(sub, Record) and audio_bytes is None:
                    try:
                        b64 = await sub.convert_to_base64()
                        if b64:
                            audio_bytes = base64.b64decode(b64)
                    except Exception:
                        try:
                            fpath = await sub.convert_to_file_path()
                            if fpath and Path(fpath).exists():
                                audio_bytes = Path(fpath).read_bytes()
                                audio_name = Path(fpath).name
                        except Exception as exc:
                            logger.warning("Failed reading quoted Record: %s", exc)
            return r_text or "\n".join(parts).strip(), audio_bytes, audio_name
        return "", None, "voice.wav"

    async def _send_episode(self, event: AstrMessageEvent, ep: dict[str, Any]):
        cfg = self._cfg()
        pub = cfg.public_url.rstrip("/")
        audio_url = str(ep.get("public_audio_url") or "")
        if not audio_url and pub and ep.get("audio_file"):
            audio_url = f"{pub}/podcast/audio/{ep['audio_file']}"
        cover_url = str(ep.get("public_cover_url") or cfg.podcast_cover_url or "")
        if not cover_url and pub:
            cover_url = f"{pub}/podcast/cover/{ep['id']}.png" if ep.get("cover_file") else f"{pub}/podcast/cover.png"
        text_fallback = format_episode_text(ep, public_url=pub)

        if cfg.podcast_send_mode == "text_only":
            yield event.plain_result(text_fallback)
            return

        if cfg.podcast_send_mode in {"voice", "voice_and_text"}:
            dur = float(ep.get("duration_sec") or 0)
            if dur > 295:
                yield event.plain_result(f"{text_fallback}\n（时长超过 5 分钟微信语音上限，请点击链接收听）")
                return
            local_audio = str(
                ep.get("audio_url")
                or (f"/podcast/audio/{ep['audio_file']}" if ep.get("audio_file") else "")
                or audio_url
            )
            try:
                mp3_bytes = await self._client().download_audio(local_audio)
                rec = Record.fromBase64(base64.b64encode(mp3_bytes).decode("ascii"))
                if cfg.podcast_send_mode == "voice_and_text":
                    yield event.chain_result([Plain(text_fallback), rec])
                else:
                    yield event.chain_result([rec])
                return
            except Exception as exc:
                logger.warning("Voice episode send failed, falling back to text: %s", exc)
                yield event.plain_result(f"{text_fallback}\n（语音发送已降级为文字：{exc}）")
                return

        page_url = cfg.podcast_card_page_url or pub or audio_url
        card = prepare_music_card(
            title=str(ep.get("title") or "AI 播客"),
            url=page_url,
            audio_url=audio_url,
            singer=cfg.podcast_singer_label,
            duration_sec=ep.get("duration_sec"),
            cover_url=cover_url,
        )
        if not card.ok:
            yield event.plain_result(f"{text_fallback}\n（已自动降级为文字：{card.reason}）")
            return

        try:
            music_comp = to_astrbot_music(card, Music)
            yield event.chain_result([music_comp])
            if cfg.podcast_send_mode == "music_and_text":
                yield event.plain_result(text_fallback)
        except Exception as exc:
            logger.warning("Music card send failed, falling back to text: %s", exc)
            yield event.plain_result(f"{text_fallback}\n（当前平台不支持音乐卡片，已自动降级：{exc}）")

    @filter.command("脑", alias={"查"})
    async def cmd_brain(self, event: AstrMessageEvent):
        if not self._allowed(event):
            return
        event.stop_event()
        ctx = self._sender_ctx(event)
        cfg = self._cfg()
        arg = extract_arg(event.get_message_str(), ("脑", "查"))
        if not arg:
            yield event.plain_result(
                "用法：\n"
                "/脑 <问题> — 多轮 RAG 问答\n"
                "/脑 新对话 — 重置会话上下文\n"
                "/脑 回顾 — 随机重温历史笔记\n"
                "/脑 记忆 [添加 <内容>] — 查看或记录长期记忆\n"
                "/脑 状态 — 查看知识库统计\n"
                "/脑 doctor — 插件配置与连通性自检\n"
                "/新闻 [拉取|历史|播客|YYYY-MM-DD] — 每日新闻简报与归档\n"
                "/播客 [新闻|生成|主题 <词>|定制 <内容>] — 播客收听与制作"
            )
            return

        lower = arg.lower()
        if lower in {"新对话", "new", "reset"}:
            self._sessions.pop(ctx.umo or ctx.sender_id, None)
            yield event.plain_result("已开启新的第二大脑对话上下文。")
            return

        if lower in {"doctor", "check", "自检"}:
            ok, info = False, ""
            try:
                h = await self._client().health()
                ok = True
                info = f"version={h.get('version', 'unknown')} status={h.get('status', 'ok')}"
            except Exception as exc:
                info = str(exc)[:160]
            push_running = bool(self._push_server and self._push_server.running)
            yield event.plain_result(
                format_doctor_reply(cfg, backend_ok=ok, backend_info=info, current_umo=ctx.umo, push_running=push_running)
            )
            return

        if lower in {"状态", "status", "stats"}:
            try:
                stats = await self._client().stats()
                yield event.plain_result(format_stats_reply(stats, public_url=cfg.public_url))
            except Exception as exc:
                yield event.plain_result(f"获取状态失败：{exc}")
            return

        if lower in {"回顾", "resurface", "时光机"}:
            try:
                res = await self._client().resurface(count=3)
                items = res.get("items") or []
                if not items:
                    yield event.plain_result("暂无可回顾的历史笔记。")
                    return
                lines = ["🕰️ 历史笔记时光机："]
                for i, it in enumerate(items, start=1):
                    lines.append(f"\n{i}. 《{it.get('title', '')}》（{it.get('folder', '')}）")
                    if it.get("reflection"):
                        lines.append(f"   启发：{it['reflection']}")
                    if it.get("excerpt"):
                        lines.append(f"   摘录：{it['excerpt'][:100]}")
                yield event.plain_result("\n".join(lines))
            except Exception as exc:
                yield event.plain_result(f"获取回顾失败：{exc}")
            return

        if arg.startswith(("记忆", "memory")):
            rest = arg.split(None, 1)[1].strip() if len(arg.split(None, 1)) > 1 else ""
            try:
                if rest.startswith(("添加 ", "add ")):
                    content = rest.split(None, 1)[1].strip()
                    await self._client().add_memory(content, category="general")
                    yield event.plain_result(f"已记住：{content}")
                    return
                mems = (await self._client().list_memories()).get("memories") or []
                if not mems:
                    yield event.plain_result("暂无长期记忆。发送「/脑 记忆 添加 <内容>」新增。")
                    return
                lines = ["🧩 长期记忆列表："]
                for m in mems[:12]:
                    lines.append(f"- [{m.get('category', 'general')}] {m.get('content', '')}")
                yield event.plain_result("\n".join(lines))
            except Exception as exc:
                yield event.plain_result(f"记忆操作失败：{exc}")
            return

        # Standard multi-turn RAG query
        key = ctx.umo or ctx.sender_id
        sid = self._sessions.get(key, "")
        try:
            data = await self._client().ask(arg, session_id=sid)
            if data.get("session_id"):
                self._sessions[key] = str(data["session_id"])
            yield event.plain_result(format_ask_reply(data))
        except Exception as exc:
            yield event.plain_result(f"第二大脑查询失败：{exc}")

    @filter.command("存")
    async def cmd_save(self, event: AstrMessageEvent):
        if not self._allowed(event):
            return
        event.stop_event()
        arg = extract_arg(event.get_message_str(), ("存",))
        audio_bytes: bytes | None = None
        audio_name = "voice.wav"
        if not arg:
            r_text, audio_bytes, audio_name = await self._extract_reply_payload(event)
            arg = r_text

        client = self._client()
        if audio_bytes:
            try:
                data = await client.ingest_audio(audio_bytes, filename=audio_name)
                lines = [f"语音已精加工入库：《{data.get('title', '语音速记')}》"]
                if data.get("summary"):
                    lines.append(f"摘要：{data['summary']}")
                if data.get("suggested_folder"):
                    lines.append(f"推荐目录：{data['suggested_folder']}")
                yield event.plain_result("\n".join(lines))
            except Exception as exc:
                yield event.plain_result(f"语音入库失败：{exc}")
            return

        if not arg:
            yield event.plain_result("用法：/存 <网页链接 / 视频链接 / 文字>，或引用一条消息/语音发送 /存")
            return

        url = extract_first_url(arg)
        try:
            if url:
                note = arg.replace(url, "").strip()
                data = await client.ingest_url(url, note=note)
            else:
                data = await client.ingest_note(arg)
        except Exception as exc:
            yield event.plain_result(f"入库失败：{exc}")
            return

        lines = [str(data.get("message") or data.get("hint") or f"已入库：《{data.get('title', '记录')}》")]
        if data.get("suggested_tags"):
            lines.append("标签：" + " ".join(f"#{t}" for t in data["suggested_tags"][:5]))
        if data.get("related_links"):
            lines.append("推荐关联：" + " ".join(str(x.get("wikilink") or x.get("title") or "") for x in data["related_links"][:3]))
        yield event.plain_result("\n".join(lines))

    @filter.command("记")
    async def cmd_note(self, event: AstrMessageEvent):
        if not self._allowed(event):
            return
        event.stop_event()
        text = extract_arg(event.get_message_str(), ("记",))
        if not text:
            yield event.plain_result("用法：/记 <要保存的灵感或笔记>")
            return
        try:
            data = await self._client().ingest_note(text)
        except Exception as exc:
            yield event.plain_result(f"记录失败：{exc}")
            return
        sync_tag = "已同步" if data.get("obsidian_synced") else "已本地入库"
        lines = [f"已记下《{data.get('title', '速记')}》· {sync_tag}"]
        if data.get("summary"):
            lines.append(f"摘要：{data['summary']}")
        if data.get("suggested_folder"):
            lines.append(f"推荐目录：{data['suggested_folder']}")
        yield event.plain_result("\n".join(lines))

    @filter.command("播客")
    async def cmd_podcast(self, event: AstrMessageEvent):
        if not self._allowed(event):
            return
        event.stop_event()
        arg = extract_arg(event.get_message_str(), ("播客",))
        client = self._client()
        cfg = self._cfg()

        if arg in {"生成", "gen", "new"}:
            try:
                await client.generate_podcast(force=True)
            except Exception as exc:
                yield event.plain_result(f"触发播客生成失败：{exc}")
                return
            yield event.plain_result("已开始合成今日 AI 播客，完成后会自动推送到这里。")
            return

        if arg.startswith(("主题 ", "topic ")):
            topic = arg.split(None, 1)[1].strip()
            if not topic:
                yield event.plain_result("用法：/播客 主题 <关键词>")
                return
            try:
                await client.generate_topic_podcast(topic)
            except Exception as exc:
                yield event.plain_result(f"触发专题播客失败：{exc}")
                return
            yield event.plain_result(f"已开始制作《{topic}》深度专题播客，约需 2-3 分钟，完成后会自动推送。")
            return

        if arg in {"新闻", "news"}:
            try:
                await client.generate_news_podcast(mode="news")
            except Exception as exc:
                yield event.plain_result(f"触发新闻播客失败：{exc}")
                return
            yield event.plain_result("已开始基于今日已归档新闻制作纯新闻播客（若未归档会自动先拉取），约需 2-3 分钟。")
            return

        if arg in {"定制", "custom"} or arg.startswith(("定制 ", "custom ")):
            rest = arg.split(None, 1)[1].strip() if len(arg.split(None, 1)) > 1 else ""
            if not rest:
                r_text, _, _ = await self._extract_reply_payload(event)
                rest = r_text.strip()
            if not rest:
                yield event.plain_result("用法：/播客 定制 <主题/文案/链接>，或引用一条消息发送「/播客 定制」")
                return
            urls = re.findall(URL_RE, rest)[:3]
            try:
                await client.generate_custom_podcast(rest, urls=urls or None, style="deep_dive", include_kb=True)
            except Exception as exc:
                yield event.plain_result(f"触发定制播客失败：{exc}")
                return
            yield event.plain_result("已开始制作自定义内容播客，约需 2-3 分钟，完成后可发送「/播客」收听。")
            return

        try:
            data = await client.list_episodes()
            eps = data.get("episodes") or []
        except Exception as exc:
            yield event.plain_result(f"获取播客列表失败：{exc}")
            return

        if arg in {"列表", "list"}:
            yield event.plain_result(format_episode_list(eps))
            return

        if not eps:
            yield event.plain_result("暂无播客节目。发送「/播客 生成」或「/播客 主题 <关键词>」制作第一期。")
            return

        selected = eps[0]
        if arg.isdigit():
            idx = int(arg) - 1
            if 0 <= idx < len(eps):
                selected = eps[idx]
            else:
                yield event.plain_result(f"序号超出范围，共 {len(eps)} 期。发送「/播客 列表」查看。")
                return

        async for msg in self._send_episode(event, selected):
            yield msg

    @filter.command("新闻", alias={"资讯"})
    async def cmd_news(self, event: AstrMessageEvent):
        if not self._allowed(event):
            return
        event.stop_event()
        arg = extract_arg(event.get_message_str(), ("新闻", "资讯"))
        client = self._client()
        cfg = self._cfg()

        if arg.lower() in {"拉取", "更新", "fetch", "refresh"}:
            try:
                await client.fetch_news(force=True)
            except Exception as exc:
                yield event.plain_result(f"触发新闻拉取失败：{exc}")
                return
            yield event.plain_result("已开始拉取今日新闻、AI 精选并执行归档，约需 30~60 秒，稍后发送「/新闻」查看。")
            return

        if arg.lower() in {"历史", "列表", "list"}:
            try:
                data = await client.list_news_digests(limit=10)
                yield event.plain_result(format_news_list_reply(data.get("digests") or []))
            except Exception as exc:
                yield event.plain_result(f"获取历史新闻失败：{exc}")
            return

        if arg.lower() in {"播客", "podcast"}:
            try:
                await client.generate_news_podcast(mode="news")
            except Exception as exc:
                yield event.plain_result(f"触发新闻播客失败：{exc}")
                return
            yield event.plain_result("已开始基于今日归档新闻合成播客，完成后可发送「/播客」收听。")
            return

        date_str = arg.strip() if re.match(r"^\d{4}-\d{2}-\d{2}$", arg.strip()) else ""
        try:
            data = await client.get_latest_news(date_str=date_str)
            yield event.plain_result(format_news_digest_reply(data, public_url=cfg.public_url))
        except Exception as exc:
            yield event.plain_result(f"获取新闻简报失败：{exc}")

    @filter.command("脑状态")
    async def cmd_status(self, event: AstrMessageEvent):
        if not self._allowed(event):
            return
        event.stop_event()
        try:
            stats = await self._client().stats()
            yield event.plain_result(format_stats_reply(stats, public_url=self._cfg().public_url))
        except Exception as exc:
            yield event.plain_result(f"获取状态失败：{exc}")
