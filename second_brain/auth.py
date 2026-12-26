"""Fail-closed authorization checks for user, platform, and group whitelists."""

from __future__ import annotations

from dataclasses import dataclass

from .config import PluginConfig


@dataclass
class SenderContext:
    sender_id: str = ""
    platform_name: str = ""
    platform_id: str = ""
    group_id: str = ""
    is_admin: bool = False
    umo: str = ""


def _matches_scoped(value: str, platform_name: str, platform_id: str, allowlist: list[str]) -> bool:
    candidates = {value}
    if platform_name:
        candidates.add(f"{platform_name}:{value}")
    if platform_id:
        candidates.add(f"{platform_id}:{value}")
    allow_set = {item.strip() for item in allowlist if item.strip()}
    return bool(candidates & allow_set)


def check_access(ctx: SenderContext, cfg: PluginConfig) -> bool:
    # Platform whitelist
    if cfg.allowed_platforms:
        plat_set = {p.strip() for p in cfg.allowed_platforms if p.strip()}
        if ctx.platform_name not in plat_set and ctx.platform_id not in plat_set:
            return False

    # Group whitelist (private chats bypass)
    if ctx.group_id and cfg.allowed_groups:
        if not _matches_scoped(ctx.group_id, ctx.platform_name, ctx.platform_id, cfg.allowed_groups):
            return False

    # Sender whitelist / admin check (fail-closed if neither matches)
    if cfg.allow_astrbot_admins and ctx.is_admin:
        return True
    if ctx.sender_id and cfg.allowed_users:
        if _matches_scoped(ctx.sender_id, ctx.platform_name, ctx.platform_id, cfg.allowed_users):
            return True
    return False
