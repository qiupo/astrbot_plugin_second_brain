import pytest
from aiohttp.test_utils import TestClient, TestServer
from aiohttp import web

from second_brain.config import PluginConfig
from second_brain.push_server import PushServer
from tests.conftest import FakeMessageChain, FakeMusic, FakePlain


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
