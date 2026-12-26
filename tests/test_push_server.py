import pytest
from aiohttp.test_utils import TestClient, TestServer
from aiohttp import web

from second_brain.config import PluginConfig
from second_brain.push_server import PushServer
from tests.conftest import FakeMessageChain, FakeMusic, FakePlain, FakeRecord


@pytest.mark.asyncio
async def test_push_server_auth_and_music_card_and_fallback():
    sent = []

    async def fake_send(umo, chain):
        sent.append((umo, chain))

    cfg = PluginConfig.from_raw({
        "podcast_send_mode": "music_card",
        "push_server": {
            "enabled": True,
            "auth_token": "topsecret",
            "push_targets": [{"name": "radio", "umo": "wechat:dm:u1", "enabled": True}],
        },
    })
    ps = PushServer(
        get_config=lambda: cfg,
        send_message=fake_send,
        message_chain_cls=FakeMessageChain,
        plain_cls=FakePlain,
        music_cls=FakeMusic,
    )
    app = web.Application()
    app.router.add_get("/health", ps.handle_health)
    app.router.add_post("/push", ps.handle_push)

    async with TestClient(TestServer(app)) as client:
        r = await client.get("/health")
        assert r.status == 200
        assert (await r.json())["targets"] == ["radio"]

        # Unauthorized
        r = await client.post("/push", json={"target": "radio", "text": "hi"})
        assert r.status == 401

        # Valid Music Card push
        r = await client.post(
            "/push",
            headers={"Authorization": "Bearer topsecret"},
            json={
                "target": "radio",
                "kind": "music",
                "title": "Morning Show",
                "audio_url": "https://brain.example.com/podcast/audio/ep1.mp3",
                "cover_url": "https://brain.example.com/podcast/cover.png",
                "duration_sec": 180,
                "text": "Summary",
            },
        )
        assert r.status == 200
        assert (await r.json())["kind"] == "music"
        assert isinstance(sent[-1][1].chain[0], FakeMusic)

        # Port URL triggers clean text fallback
        r = await client.post(
            "/push",
            headers={"Authorization": "Bearer topsecret"},
            json={
                "target": "radio",
                "kind": "music",
                "title": "Port Show",
                "audio_url": "http://brain.example.com:8270/ep1.mp3",
                "text": "Fallback summary",
            },
        )
        assert r.status == 200
        assert (await r.json())["kind"] == "text_fallback"
        assert isinstance(sent[-1][1].chain[0], FakePlain)


@pytest.mark.asyncio
async def test_push_server_voice_and_duration_fallback():
    sent = []
    downloaded = []

    async def fake_send(umo, chain):
        sent.append((umo, chain))

    async def fake_dl(source):
        downloaded.append(source)
        return b"ID3fake-mp3-bytes"

    cfg = PluginConfig.from_raw({
        "podcast_send_mode": "voice_and_text",
        "push_server": {
            "enabled": True,
            "auth_token": "topsecret",
            "push_targets": [{"name": "radio", "umo": "wechat:dm:u1", "enabled": True}],
        },
    })
    ps = PushServer(
        get_config=lambda: cfg,
        send_message=fake_send,
        message_chain_cls=FakeMessageChain,
        plain_cls=FakePlain,
        music_cls=FakeMusic,
        record_cls=FakeRecord,
        download_audio=fake_dl,
    )
    app = web.Application()
    app.router.add_post("/push", ps.handle_push)

    async with TestClient(TestServer(app)) as client:
        # kind=music respects podcast_send_mode=voice_and_text and prefers audio_path
        r = await client.post(
            "/push",
            headers={"Authorization": "Bearer topsecret"},
            json={
                "target": "radio",
                "kind": "music",
                "title": "Voice Show",
                "audio_path": "/podcast/audio/ep1.mp3",
                "audio_url": "https://brain.example.com/podcast/audio/ep1.mp3",
                "duration_sec": 195,
                "text": "Summary",
            },
        )
        assert r.status == 200
        assert (await r.json())["kind"] == "voice"
        assert downloaded[-1] == "/podcast/audio/ep1.mp3"
        assert len(sent[-1][1].chain) == 2
        assert isinstance(sent[-1][1].chain[0], FakePlain)
        assert isinstance(sent[-1][1].chain[1], FakeRecord)
        assert sent[-1][1].chain[1].file.startswith("base64://")

        # Explicit kind=voice works too
        r = await client.post(
            "/push",
            headers={"Authorization": "Bearer topsecret"},
            json={
                "target": "radio",
                "kind": "voice",
                "title": "Direct Voice",
                "audio_url": "https://brain.example.com/podcast/audio/ep2.mp3",
                "duration_sec": 120,
            },
        )
        assert r.status == 200
        assert (await r.json())["kind"] == "voice"

        # >295s falls back cleanly to text+link
        r = await client.post(
            "/push",
            headers={"Authorization": "Bearer topsecret"},
            json={
                "target": "radio",
                "kind": "music",
                "title": "Long Show",
                "audio_path": "/podcast/audio/long.mp3",
                "audio_url": "https://brain.example.com/podcast/audio/long.mp3",
                "duration_sec": 320,
                "text": "Long summary",
            },
        )
        assert r.status == 200
        body = await r.json()
        assert body["kind"] == "text_fallback"
        assert body["reason"] == "duration_exceeded"
        assert isinstance(sent[-1][1].chain[0], FakePlain)


@pytest.mark.asyncio
async def test_push_server_uses_podcast_card_page_url():
    sent = []

    async def fake_send(umo, chain):
        sent.append((umo, chain))

    cfg = PluginConfig.from_raw({
        "podcast_send_mode": "music_card",
        "podcast_card_page_url": "https://music.example.com/page",
        "push_server": {
            "enabled": True,
            "auth_token": "topsecret",
            "push_targets": [{"name": "radio", "umo": "wechat:dm:u1", "enabled": True}],
        },
    })
    ps = PushServer(
        get_config=lambda: cfg,
        send_message=fake_send,
        message_chain_cls=FakeMessageChain,
        plain_cls=FakePlain,
        music_cls=FakeMusic,
    )
    app = web.Application()
    app.router.add_post("/push", ps.handle_push)

    async with TestClient(TestServer(app)) as client:
        r = await client.post(
            "/push",
            headers={"Authorization": "Bearer topsecret"},
            json={
                "target": "radio",
                "kind": "music",
                "title": "Morning Show",
                "url": "https://brain.example.com/podcast/ep1",
                "audio_url": "https://brain.example.com/podcast/audio/ep1.mp3",
                "cover_url": "https://brain.example.com/podcast/cover.png",
                "duration_sec": 194,
            },
        )
        assert r.status == 200
        assert (await r.json())["kind"] == "music"
        music_comp = sent[-1][1].chain[0]
        assert isinstance(music_comp, FakeMusic)
        assert music_comp._type == "custom"
        assert music_comp.url == "https://music.example.com/page"
        assert music_comp.audio == "https://brain.example.com/podcast/audio/ep1.mp3"
        assert music_comp.image == "https://brain.example.com/podcast/cover.png"
