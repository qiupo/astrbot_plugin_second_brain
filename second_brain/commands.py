"""Command parsing and mobile-friendly message formatting helpers."""

from __future__ import annotations

import re
from typing import Any

from .config import PluginConfig, mask_secret
from .music_card import format_duration, validate_card_url

URL_RE = re.compile(r"https?://[^\s<>\"'）)】\]]+")


def extract_arg(raw_text: str, cmd_names: tuple[str, ...]) -> str:
    msg = (raw_text or "").strip()
    for name in cmd_names:
        for prefix in (f"/{name}", name):
            if msg == prefix:
                return ""
            if msg.startswith(prefix + " "):
                return msg[len(prefix) :].strip()
    return msg


def extract_first_url(text: str) -> str:
    m = URL_RE.search(text or "")
    return m.group(0) if m else ""


def format_ask_reply(data: dict[str, Any], *, max_chars: int = 2600) -> str:
    answer = str(data.get("answer") or "（无回答）").strip()
    lines = [answer]
    sources = data.get("sources") or []
    if sources:
        lines.append("\n参考来源：")
        for s in sources[:5]:
            folder = f"{s['folder']} · " if s.get("folder") else ""
            lines.append(f"[{s.get('index', '?')}] {s.get('source_label') or s.get('source', '')} · {folder}{s.get('title', '')}")
    graph = data.get("related_graph") or []
    if graph:
        titles = "、".join(str(g.get("title") or "") for g in graph[:4] if g.get("title"))
        if titles:
            lines.append(f"延伸关联：{titles}")
    return "\n".join(lines)[:max_chars]


def format_episode_text(ep: dict[str, Any], public_url: str = "") -> str:
    title = str(ep.get("title") or "未命名播客")
    date_str = str(ep.get("date_str") or "")
    dur = format_duration(ep.get("duration_sec"))
    summary = str(ep.get("summary") or "").strip()
    audio_url = str(ep.get("public_audio_url") or "")
    if not audio_url and public_url and ep.get("audio_file"):
        audio_url = f"{public_url.rstrip('/')}/podcast/audio/{ep['audio_file']}"
    rss_url = f"{public_url.rstrip('/')}/podcast/rss.xml" if public_url else ""
    lines = [f"🎧 《{title}》", f"日期：{date_str} · 时长：{dur}"]
    if summary:
        lines.append(f"简介：{summary}")
    if audio_url:
        lines.append(f"音频：{audio_url}")
    if rss_url:
        lines.append(f"RSS：{rss_url}")
    return "\n".join(lines)


def format_episode_list(episodes: list[dict[str, Any]]) -> str:
    if not episodes:
        return "暂无播客节目。发送「/播客 生成」「/播客 新闻」「/播客 主题 <关键词>」或「/播客 定制 <内容>」制作第一期。"
    mode_labels = {"topic": "专题", "news": "新闻", "custom": "定制", "daily": "晨间"}
    lines = ["🎙️ 最近播客节目（发送「/播客 序号」收听）："]
    for idx, ep in enumerate(episodes[:8], start=1):
        mode = mode_labels.get(str(ep.get("mode") or "daily"), "晨间")
        lines.append(f"{idx}. [{mode}] 《{ep.get('title', '')}》 ({ep.get('date_str', '')} · {format_duration(ep.get('duration_sec'))})")
    return "\n".join(lines)


def format_news_digest_reply(data: dict[str, Any], public_url: str = "", *, max_chars: int = 2600) -> str:
    digest = data.get("digest") or {}
    if not digest:
        return "暂无已归档的每日新闻简报。发送「/新闻 拉取」立即采集。"
    items = [it for it in (data.get("items") or []) if it.get("selected", 1)]
    date_str = str(digest.get("date_str") or "")
    title = str(digest.get("title") or f"{date_str} 每日新闻简报")
    overview = str(digest.get("overview") or "").strip()
    lines = [f"📰 {title}"]
    if overview:
        lines.append(overview)
    if items:
        by_cat: dict[str, list[dict[str, Any]]] = {}
        for it in items:
            by_cat.setdefault(str(it.get("category") or "综合"), []).append(it)
        lines.append("")
        num = 1
        for cat, rows in by_cat.items():
            lines.append(f"【{cat}】")
            for r in rows[:4]:
                t_zh = str(r.get("title_zh") or r.get("title") or "").strip()
                s_zh = str(r.get("summary_zh") or r.get("raw_snippet") or "").strip()
                src = str(r.get("source_name") or "").strip()
                head = f"{num}. {t_zh}" + (f"（{src}）" if src else "")
                lines.append(head)
                if s_zh:
                    lines.append(f"   {s_zh[:100]}")
                num += 1
    meta = [f"精选 {digest.get('item_count', len(items))} 条"]
    if digest.get("obsidian_synced"):
        meta.append("Obsidian 已同步")
    if digest.get("karakeep_count"):
        meta.append(f"Karakeep {digest['karakeep_count']} 条")
    if digest.get("podcast_episode_id"):
        meta.append(f"配套播客 #{digest['podcast_episode_id']}")
    lines.append("\n" + " · ".join(meta))
    if public_url:
        lines.append(f"查看全文与勾选定制播客：{public_url.rstrip('/')}")
    return "\n".join(lines)[:max_chars]


def format_news_list_reply(digests: list[dict[str, Any]]) -> str:
    if not digests:
        return "暂无历史新闻归档。发送「/新闻 拉取」开始采集。"
    lines = ["📚 最近每日新闻归档（发送「/新闻 YYYY-MM-DD」查看）："]
    for d in digests[:10]:
        pod = f" · 播客#{d['podcast_episode_id']}" if d.get("podcast_episode_id") else ""
        lines.append(f"- {d.get('date_str', '')}：《{d.get('title', '')}》（{d.get('item_count', 0)}条{pod}）")
    return "\n".join(lines)


def format_stats_reply(stats: dict[str, Any], public_url: str = "") -> str:
    bs = stats.get("by_source") or {}
    ep = stats.get("latest_episode") or {}
    ep_line = f"《{ep.get('title')}》({ep.get('date_str')})" if ep else "暂无"
    sync_running = bool((stats.get("sync_state") or {}).get("running"))
    sync_s = "同步中" if sync_running else (stats.get("last_sync") or "未同步")
    lines = [
        "🧠 第二大脑状态",
        f"- 文档总数：{stats.get('documents_total', 0)}（向量块 {stats.get('chunks_total', 0)}）",
        f"- Obsidian：{bs.get('obsidian', 0)} | 书签：{bs.get('karakeep', 0)} | 纪要：{bs.get('transcript', 0)} | 速记：{bs.get('note', 0)}"
        + (f" | 新闻：{bs.get('news', 0)}" if bs.get("news") or stats.get("news_digests_total") else ""),
    ]
    if "links_total" in stats:
        lines.append(f"- 双链图谱：{stats.get('links_resolved', 0)}/{stats.get('links_total', 0)} 已解析 · 标签 {stats.get('tags_total', 0)}")
    if "memories_active" in stats:
        lines.append(f"- 长期记忆：{stats.get('memories_active', 0)} · 待审收件箱：{stats.get('inbox_pending', 0)}")
    lines.append(f"- 上次同步：{sync_s}")
    lines.append(f"- 最新播客：{ep_line}")
    if public_url:
        lines.append(f"- 工作台：{public_url}")
    return "\n".join(lines)


def format_doctor_reply(cfg: PluginConfig, *, backend_ok: bool, backend_info: str, current_umo: str, push_running: bool) -> str:
    pub_ok, pub_err = (validate_card_url(cfg.public_url) if cfg.public_url else (False, "未设置（音乐卡片需要标准无端口 HTTP/HTTPS 域名）"))
    lines = [
        "🩺 Second Brain 插件自检",
        f"- 后端地址：{cfg.api_base}",
        f"- 后端连通：{'OK' if backend_ok else 'FAIL'} ({backend_info})",
        f"- API Token：{mask_secret(cfg.api_token)}",
        f"- 对外域名：{cfg.public_url or '(空)'} · 音乐卡片校验：{'OK' if pub_ok else pub_err}",
        f"- 播客模式：{cfg.podcast_send_mode}",
        f"- 允许管理员：{cfg.allow_astrbot_admins} · 白名单人数：{len(cfg.allowed_users)}",
        f"- 主动推送服务：{'运行中' if push_running else ('已禁用' if not cfg.push_server.enabled else '未启动')} ({cfg.push_server.host}:{cfg.push_server.port}, Token: {mask_secret(cfg.push_server.auth_token)})",
        f"- 已配置推送目标：{len(cfg.push_server.push_targets)} 个",
        f"- 当前会话 umo：{current_umo or '(未知)'}",
    ]
    return "\n".join(lines)
