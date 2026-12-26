from second_brain.music_card import format_duration, prepare_music_card, to_astrbot_music, validate_card_url
from tests.conftest import FakeMusic


def test_validate_card_url_rules():
    assert validate_card_url("https://brain.example.com/podcast/audio/ep1.mp3")[0] is True
    assert validate_card_url("https://brain.example.com:8270/ep1.mp3")[0] is False
    assert validate_card_url("http://localhost/ep1.mp3")[0] is False
    assert validate_card_url("https://brain.example.com/cover.png#frag", require_public_host=True)[0] is False
    assert validate_card_url("http://10.0.0.5/cover.png", require_public_host=True)[0] is False
    assert validate_card_url("ftp://brain.example.com/ep1.mp3")[0] is False


def test_prepare_music_card_and_truncation():
    long_title = "播" * 150
    card = prepare_music_card(
        title=long_title,
        url="https://brain.example.com/podcast/audio/ep1.mp3",
        audio_url="https://brain.example.com/podcast/audio/ep1.mp3",
        singer="Demo\nRadio",
        duration_sec=210,
        cover_url="https://brain.example.com/podcast/cover.png",
    )
    assert card.ok is True
    assert len(card.title.encode("utf-8")) <= 300
    assert "\n" not in card.singer
    assert "03:30" in card.singer
    assert card.image == "https://brain.example.com/podcast/cover.png"

    comp = to_astrbot_music(card, FakeMusic)
    assert comp._type == "custom"
    assert comp.audio == card.audio
    assert comp.content == card.singer


def test_to_astrbot_music_fallback_without_underscore_type():
    class LegacyMusic:
        def __init__(self, *, url="", audio="", title="", content="", image=""):
            self.url = url
            self.audio = audio
            self.title = title
            self.content = content
            self.image = image

    card = prepare_music_card(
        title="Ep",
        url="https://music.example.com/page",
        audio_url="https://brain.example.com/podcast/audio/ep.mp3",
    )
    comp = to_astrbot_music(card, LegacyMusic)
    assert comp.url == "https://music.example.com/page"
    assert comp.audio == "https://brain.example.com/podcast/audio/ep.mp3"


def test_prepare_music_card_drops_bad_cover_and_rejects_port():
    bad = prepare_music_card(title="Ep", url="http://brain.example.com:8270/ep.mp3")
    assert bad.ok is False
    assert "端口" in bad.reason

    ok_no_cover = prepare_music_card(
        title="Ep",
        url="https://brain.example.com/ep.mp3",
        cover_url="https://brain.example.com/c.png#top",
    )
    assert ok_no_cover.ok is True
    assert ok_no_cover.image == ""


def test_format_duration():
    assert format_duration(0) == "00:00"
    assert format_duration(210.56) == "03:30"
