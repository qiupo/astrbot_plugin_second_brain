from second_brain.config import PluginConfig, mask_secret


def test_config_defaults_and_sanitization():
    cfg = PluginConfig.from_raw({"api_base": "https://brain.example.com/", "public_url": "https://brain.example.com/", "podcast_send_mode": "invalid"})
    assert cfg.api_base == "https://brain.example.com"
    assert cfg.public_url == "https://brain.example.com"
    assert cfg.podcast_send_mode == "music_card"
    assert cfg.allow_astrbot_admins is True
    assert cfg.push_server.enabled is False


def test_config_push_targets():
    cfg = PluginConfig.from_raw({
        "push_server": {
            "enabled": True,
            "port": 6200,
            "auth_token": "secret123456",
            "push_targets": [
                {"name": "daily", "umo": "plat:PrivateMessage:u1", "enabled": True},
                {"name": "missing_umo", "umo": ""},
            ],
        }
    })
    assert cfg.push_server.enabled is True
    assert cfg.push_server.port == 6200
    assert len(cfg.push_server.push_targets) == 1
    assert cfg.push_server.push_targets[0].name == "daily"


def test_config_voice_modes():
    for mode in ("voice", "voice_and_text"):
        cfg = PluginConfig.from_raw({"podcast_send_mode": mode})
        assert cfg.podcast_send_mode == mode


def test_config_podcast_card_page_url():
    assert PluginConfig.from_raw({}).podcast_card_page_url == ""
    cfg = PluginConfig.from_raw({"podcast_card_page_url": "  https://music.example.com/page  "})
    assert cfg.podcast_card_page_url == "https://music.example.com/page"


def test_mask_secret():
    assert mask_secret("") == "(未设置)"
    assert mask_secret("short") == "***"
    assert mask_secret("abcdefgh1234") == "ab***34"
