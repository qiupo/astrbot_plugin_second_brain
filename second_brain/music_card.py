"""Build and validate AstrBot Music components compatible with WeChat Native."""

from __future__ import annotations

import ipaddress
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit


def _strip_control(text: str) -> str:
    return "".join(ch for ch in (text or "") if unicodedata.category(ch) != "Cc").strip()


def _truncate_utf8(text: str, max_bytes: int) -> str:
    cleaned = _strip_control(text)
    encoded = cleaned.encode("utf-8")
    if len(encoded) <= max_bytes:
        return cleaned
    return encoded[:max_bytes].decode("utf-8", errors="ignore").strip()


def validate_card_url(value: str, *, require_public_host: bool = False) -> tuple[bool, str]:
    """Validate URL constraints required by WeChat Native music cards.

    Rules:
    - http or https scheme
    - non-empty hostname, not 'localhost', no '@' in netloc
    - NO explicit port number (e.g. :8270 is rejected by WeChat Native)
    - no whitespace
    - optional: reject '#fragment' and non-global IP literals for cover images
    """
    raw = _strip_control(value)
    if not raw or len(raw.encode("utf-8")) > 4096 or any(ch.isspace() for ch in raw):
        return False, "URL 为空、过长或包含空白字符"
    try:
        parts = urlsplit(raw)
    except ValueError:
        return False, "URL 格式无效"
    if parts.scheme not in {"http", "https"}:
        return False, "协议必须为 http 或 https"
    if not parts.hostname:
        return False, "缺少域名"
    if "@" in parts.netloc:
        return False, "禁止包含用户信息 (@)"
    if parts.port is not None:
        return False, f"微信原生音乐卡片不支持显式端口 (:{parts.port})，请通过 443/80 反代域名访问"
    if parts.hostname.lower() == "localhost":
        return False, "不允许使用 localhost"
    if require_public_host:
        if parts.fragment:
            return False, "封面图 URL 不能包含 # fragment"
        try:
            if not ipaddress.ip_address(parts.hostname).is_global:
                return False, "封面图 URL 不能使用内网 IP"
        except ValueError:
            pass
    return True, ""


def format_duration(seconds: float | int | None) -> str:
    sec = max(0, int(seconds or 0))
    return f"{sec // 60:02d}:{sec % 60:02d}"


@dataclass
class CardBuildResult:
    ok: bool
    title: str
    singer: str
    url: str
    audio: str
    image: str
    reason: str = ""


def prepare_music_card(
    *,
    title: str,
    url: str,
    audio_url: str = "",
    singer: str = "Second Brain Radio",
    duration_sec: float | int | None = None,
    cover_url: str = "",
) -> CardBuildResult:
    clean_title = _truncate_utf8(title or "", 300)
    if not clean_title:
        return CardBuildResult(False, "", "", "", "", "", "缺少播客标题")

    audio = _strip_control(audio_url or url)
    page_url = _strip_control(url or audio_url)

    ok_audio, err_audio = validate_card_url(audio)
    ok_page, err_page = validate_card_url(page_url)
    if not ok_page and not ok_audio:
        return CardBuildResult(False, clean_title, "", page_url, audio, "", err_audio or err_page)

    final_url = page_url if ok_page else audio
    final_audio = audio if ok_audio else ""

    dur_label = format_duration(duration_sec) if duration_sec else ""
    base_singer = _strip_control(singer) or "Second Brain Radio"
    full_singer = f"{base_singer} · {dur_label}" if dur_label and dur_label not in base_singer else base_singer
    clean_singer = _truncate_utf8(full_singer, 240)

    final_cover = ""
    if cover_url:
        ok_cov, _ = validate_card_url(cover_url, require_public_host=True)
        if ok_cov:
            final_cover = _strip_control(cover_url)

    return CardBuildResult(
        ok=True,
        title=clean_title,
        singer=clean_singer,
        url=final_url,
        audio=final_audio,
        image=final_cover,
    )


def to_astrbot_music(card: CardBuildResult, music_cls):
    """Instantiate an AstrBot Music component (injected class for easy testing)."""
    kwargs = {
        "url": card.url,
        "audio": card.audio,
        "title": card.title,
        "content": card.singer,
        "image": card.image,
    }
    try:
        return music_cls(_type="custom", **kwargs)
    except TypeError:
        return music_cls(**kwargs)
