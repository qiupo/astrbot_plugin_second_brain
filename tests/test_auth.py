from second_brain.auth import SenderContext, check_access
from second_brain.config import PluginConfig


def test_fail_closed_when_empty_and_admin_disabled():
    cfg = PluginConfig.from_raw({"allow_astrbot_admins": False, "allowed_users": []})
    ctx = SenderContext(sender_id="u1", platform_name="wechat", is_admin=True)
    assert check_access(ctx, cfg) is False


def test_admin_allowed_when_enabled():
    cfg = PluginConfig.from_raw({"allow_astrbot_admins": True})
    assert check_access(SenderContext(sender_id="u1", is_admin=True), cfg) is True
    assert check_access(SenderContext(sender_id="u1", is_admin=False), cfg) is False


def test_scoped_user_and_group_allowlist():
    cfg = PluginConfig.from_raw({
        "allow_astrbot_admins": False,
        "allowed_users": ["wechat:user42"],
        "allowed_platforms": ["wechat"],
        "allowed_groups": ["g1"],
    })
    assert check_access(SenderContext(sender_id="user42", platform_name="wechat", group_id="g1"), cfg) is True
    assert check_access(SenderContext(sender_id="user42", platform_name="wechat", group_id="g2"), cfg) is False
    assert check_access(SenderContext(sender_id="user42", platform_name="qq", group_id="g1"), cfg) is False
    assert check_access(SenderContext(sender_id="user42", platform_name="wechat", group_id=""), cfg) is True
