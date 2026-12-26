import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from second_brain.client import SecondBrainClient
from second_brain.commands import format_news_digest_reply, format_news_list_reply


def test_format_news_helpers():
    assert "暂无已归档" in format_news_digest_reply({"digest": None, "items": []})
    text = format_news_digest_reply(
        {
            "digest": {
                "date_str": "2026-01-02",
                "title": "2026-01-02 每日新闻简报",
                "overview": "今日科技与商业核心动态。",
                "item_count": 2,
                "obsidian_synced": 1,
                "karakeep_count": 2,
                "podcast_episode_id": 7,
            },
            "items": [
                {
                    "category": "AI前沿",
                    "source_name": "Example Feed",
                    "title_zh": "新模型发布",
                    "summary_zh": "摘要内容。",
                    "selected": 1,
                },
                {
                    "category": "AI前沿",
                    "source_name": "Hidden",
                    "title_zh": "未精选候选",
                    "selected": 0,
                },
            ],
        },
        public_url="https://brain.example.com",
    )
    assert "2026-01-02 每日新闻简报" in text
    assert "新模型发布" in text
    assert "未精选候选" not in text
    assert "Obsidian 已同步" in text
    assert "Karakeep 2 条" in text
    assert "配套播客 #7" in text
    assert "https://brain.example.com" in text

    hist = format_news_list_reply([{"date_str": "2026-01-02", "title": "Daily Digest", "item_count": 14, "podcast_episode_id": 7}])
    assert "2026-01-02" in hist
    assert "播客#7" in hist
    assert "暂无历史新闻归档" in format_news_list_reply([])


@pytest.mark.asyncio
async def test_client_news_and_custom_podcast_endpoints():
    seen = []

    async def digest(req):
        seen.append(("GET", req.path, dict(req.query)))
        return web.json_response({"digest": {"date_str": req.query.get("date", "2026-01-02")}, "items": []})

    async def digests(req):
        seen.append(("GET", req.path, dict(req.query)))
        return web.json_response({"digests": []})

    async def fetch(req):
        seen.append(("POST", req.path, await req.json()))
        return web.json_response({"ok": True, "queued": True})

    async def pod_news(req):
        seen.append(("POST", req.path, await req.json()))
        return web.json_response({"ok": True, "queued": True})

    async def pod_custom(req):
        seen.append(("POST", req.path, await req.json()))
        return web.json_response({"ok": True, "queued": True})

    app = web.Application()
    app.router.add_get("/api/news/digest", digest)
    app.router.add_get("/api/news/digests", digests)
    app.router.add_post("/api/news/fetch", fetch)
    app.router.add_post("/api/podcast/news", pod_news)
    app.router.add_post("/api/podcast/custom", pod_custom)

    async with TestServer(app) as srv:
        base = f"http://{srv.host}:{srv.port}"
        client = SecondBrainClient(base, api_token="tok")
        assert (await client.get_latest_news("2026-01-02"))["digest"]["date_str"] == "2026-01-02"
        await client.list_news_digests(limit=5)
        await client.fetch_news(force=True)
        await client.generate_news_podcast(date_str="2026-01-02", mode="news")
        await client.generate_custom_podcast("Talk about local AI", urls=["https://example.com/a"], style="casual", title="AI Chat")

    assert seen[0] == ("GET", "/api/news/digest", {"date": "2026-01-02"})
    assert seen[1] == ("GET", "/api/news/digests", {"limit": "5"})
    assert seen[2] == ("POST", "/api/news/fetch", {"force": True})
    assert seen[3] == ("POST", "/api/podcast/news", {"mode": "news", "date": "2026-01-02"})
    assert seen[4] == ("POST", "/api/podcast/custom", {
        "content": "Talk about local AI",
        "style": "casual",
        "include_kb": True,
        "urls": ["https://example.com/a"],
        "title": "AI Chat",
    })
