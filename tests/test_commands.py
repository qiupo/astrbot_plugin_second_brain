from second_brain.commands import (
    extract_arg,
    extract_first_url,
    format_ask_reply,
    format_doctor_reply,
    format_episode_list,
    format_episode_text,
    format_stats_reply,
)
from second_brain.config import PluginConfig


def test_extract_arg_and_url():
    assert extract_arg("/脑 什么是 RAG", ("脑", "查")) == "什么是 RAG"
    assert extract_arg("/查", ("脑", "查")) == ""
    assert extract_first_url("看看这个 https://example.com/post 挺不错") == "https://example.com/post"
    assert extract_first_url("没有链接") == ""


def test_format_helpers():
    ask = format_ask_reply({
        "answer": "结论如下 [1]",
        "sources": [{"index": 1, "source_label": "Obsidian", "folder": "Tech", "title": "RAG"}],
        "related_graph": [{"title": "Graph"}],
    })
    assert "[1] Obsidian · Tech · RAG" in ask
    assert "Graph" in ask

    ep_txt = format_episode_text({"title": "Morning", "date_str": "2026-01-01", "duration_sec": 125, "audio_file": "a.mp3"}, "https://brain.example.com")
    assert "02:05" in ep_txt
    assert "https://brain.example.com/podcast/audio/a.mp3" in ep_txt

    assert "1. [专题]" in format_episode_list([{"mode": "topic", "title": "RAG", "date_str": "2026-01-01", "duration_sec": 90}])
    assert "1. [新闻]" in format_episode_list([{"mode": "news", "title": "Daily", "date_str": "2026-01-01", "duration_sec": 120}])
    assert "1. [定制]" in format_episode_list([{"mode": "custom", "title": "Custom", "date_str": "2026-01-01", "duration_sec": 120}])
    assert "双链图谱：10/20" in format_stats_reply({"documents_total": 5, "chunks_total": 12, "links_resolved": 10, "links_total": 20, "tags_total": 4})
    assert "新闻：2" in format_stats_reply({"documents_total": 5, "by_source": {"news": 2}, "chunks_total": 12})

    cfg = PluginConfig.from_raw({"public_url": "https://brain.example.com:8270", "api_token": "secret_value_123"})
    doc = format_doctor_reply(cfg, backend_ok=True, backend_info="ok", current_umo="plat:dm:1", push_running=False)
    assert "secret_value_123" not in doc
    assert "不支持显式端口" in doc
    assert "plat:dm:1" in doc
