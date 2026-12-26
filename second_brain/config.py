"""Typed configuration parsing and secret redaction helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


def mask_secret(value: str) -> str:
    s = (value or "").strip()
    if not s:
        return "(未设置)"
    if len(s) <= 6:
        return "***"
    return f"{s[:2]}***{s[-2:]}"


def _clean_str_list(raw: Any) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        return [x.strip() for x in raw.split(",") if x.strip()]
    if isinstance(raw, (list, tuple, set)):
        return [str(x).strip() for x in raw if str(x).strip()]
    return []


@dataclass
class PushTarget:
    name: str
    umo: str
    enabled: bool = True


@dataclass
class PushServerConfig:
    enabled: bool = False
    host: str = "127.0.0.1"
    port: int = 6190
    auth_token: str = ""
    push_targets: list[PushTarget] = field(default_factory=list)


@dataclass
class PluginConfig:
    api_base: str = "http://127.0.0.1:8270"
    api_token: str = ""
    public_url: str = ""
    request_timeout_seconds: int = 90
    allowed_users: list[str] = field(default_factory=list)
    allow_astrbot_admins: bool = True
    allowed_platforms: list[str] = field(default_factory=list)
    allowed_groups: list[str] = field(default_factory=list)
    podcast_send_mode: str = "music_card"
    podcast_cover_url: str = ""
    podcast_card_page_url: str = ""
    podcast_singer_label: str = "Second Brain Radio"
    push_server: PushServerConfig = field(default_factory=PushServerConfig)

    @classmethod
    def from_raw(cls, raw: dict[str, Any] | None) -> PluginConfig:
        d = raw or {}
        mode = str(d.get("podcast_send_mode") or "music_card").strip().lower()
        if mode not in {"voice_and_text", "voice", "music_card", "music_and_text", "text_only"}:
            mode = "music_card"

        ps_raw = d.get("push_server") if isinstance(d.get("push_server"), dict) else {}
        targets: list[PushTarget] = []
        for item in ps_raw.get("push_targets") or []:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            umo = str(item.get("umo") or "").strip()
            if name and umo:
                targets.append(PushTarget(name=name, umo=umo, enabled=bool(item.get("enabled", True))))

        timeout = 90
        try:
            timeout = max(10, min(600, int(d.get("request_timeout_seconds") or 90)))
        except (TypeError, ValueError):
            timeout = 90

        port = 6190
        try:
            port = max(1024, min(65535, int(ps_raw.get("port") or 6190)))
        except (TypeError, ValueError):
            port = 6190

        return cls(
            api_base=str(d.get("api_base") or "http://127.0.0.1:8270").strip().rstrip("/"),
            api_token=str(d.get("api_token") or "").strip(),
            public_url=str(d.get("public_url") or "").strip().rstrip("/"),
            request_timeout_seconds=timeout,
            allowed_users=_clean_str_list(d.get("allowed_users")),
            allow_astrbot_admins=bool(d.get("allow_astrbot_admins", True)),
            allowed_platforms=_clean_str_list(d.get("allowed_platforms")),
            allowed_groups=_clean_str_list(d.get("allowed_groups")),
            podcast_send_mode=mode,
            podcast_cover_url=str(d.get("podcast_cover_url") or "").strip(),
            podcast_card_page_url=str(d.get("podcast_card_page_url") or "").strip(),
            podcast_singer_label=str(d.get("podcast_singer_label") or "Second Brain Radio").strip(),
            push_server=PushServerConfig(
                enabled=bool(ps_raw.get("enabled", False)),
                host=str(ps_raw.get("host") or "127.0.0.1").strip(),
                port=port,
                auth_token=str(ps_raw.get("auth_token") or "").strip(),
                push_targets=targets,
            ),
        )
