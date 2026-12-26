# astrbot_plugin_second_brain

全平台通用的 AstrBot **第二大脑 & AI 播客**插件（`v0.3.0`，适配 AstrBot `>=4.29.4`）。

它将你的个人知识库（Obsidian / Notion / Logseq / Dify / FastGPT / 自建 RAG 服务）与 AI 播客后端接入微信、QQ、Telegram、飞书等任意 AstrBot 聊天平台，原生支持 **WeChat Native 音乐卡片播客播放**、**引用消息/语音速存**、**多轮 RAG 问答**、**历史笔记回顾**、**长期记忆** 与 **定时主动推送**。

> 本插件与具体后端完全解耦：只要你的服务实现了 [docs/BACKEND_SPEC.md](docs/BACKEND_SPEC.md) 的简洁 REST 契约，即可直接接入；仓库内置可运行的 [examples/minimal_backend.py](examples/minimal_backend.py) 与可直接复制给 AI 编码助手的 [examples/ai_integration_prompt.md](examples/ai_integration_prompt.md)。

## 核心特性

- **微信原生音乐卡片播客**：基于 AstrBot `Music` 组件构建，自动校验标准 HTTP/HTTPS 无端口域名、封面图公网可达性与 UTF-8 字节上限；不兼容平台或链接带端口时自动优雅降级为文字 + 音频直链。
- **定时主动推送（`push_server`）**：内置轻量 `aiohttp` 服务（`GET /health`、`POST /push`，Bearer 常量时间校验），外部后端每天合成播客后可直接将**音乐卡片**或文本推送到任意命名 `push_targets`。
- **多轮 RAG 与知识探索**：支持 `/脑 <问题>` 连续追问、`/脑 新对话`、`/脑 回顾`（历史笔记时光机）、`/脑 记忆` 与 `/脑 状态`。
- **全能速存与精加工**：`/存 <URL或文本>` 智能区分网页链接、音视频链接与纯文本，也支持**引用一条消息/链接卡片/语音消息**后直接发送 `/存`。
- **安全默认与自检**：Fail-Closed 白名单鉴权（支持用户/平台/群聊白名单与可选管理员放行），内置 `/脑 doctor` 输出脱敏自检报告与当前会话 `umo`。

## 安装方式

### 方式一：AstrBot WebUI 从 GitHub 安装

在 AstrBot WebUI「插件管理」中输入仓库地址：

```text
https://github.com/qiupo/astrbot_plugin_second_brain
```

### 方式二：手动克隆到 plugins 目录

```bash
cd /path/to/AstrBot/data/plugins
git clone https://github.com/qiupo/astrbot_plugin_second_brain.git
```

重启 AstrBot 后即可在 WebUI「插件配置」中填写参数。

## 配置说明

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `api_base` | `http://127.0.0.1:8270` | 第二大脑后端 API 地址 |
| `api_token` | `""` | 可选，发送为 `Authorization: Bearer <token>` |
| `public_url` | `""` | 对外可达的无端口 HTTP/HTTPS 基础域名（如 `https://brain.example.com`），**微信音乐卡片必填** |
| `request_timeout_seconds` | `90` | 请求后端超时时间（秒） |
| `allowed_users` | `[]` | 用户白名单，支持 `sender_id` 或 `platform:sender_id` |
| `allow_astrbot_admins` | `true` | 是否允许 AstrBot 管理员使用 |
| `allowed_platforms` | `[]` | 平台白名单（留空不限） |
| `allowed_groups` | `[]` | 群聊白名单（留空不限，私聊不受限） |
| `podcast_send_mode` | `music_card` | `voice_and_text`（wechat_native 推荐，文字摘要 + 原生语音条） / `voice` / `music_card` / `music_and_text` / `text_only` |
| `podcast_cover_url` | `""` | 默认播客封面图 URL（无端口、无 `#` fragment） |
| `podcast_card_page_url` | `""` | 可选，音乐卡片跳转页 URL（若微信校验拒绝自建 `url` 域名，可填公网可接受的 HTTPS 页面 URL，音频与封面仍走自建地址） |
| `podcast_singer_label` | `Second Brain Radio` | 音乐卡片副标题前缀，自动拼接时长 |
| `push_server.enabled` | `false` | 是否启用主动推送 HTTP 服务 |
| `push_server.host` | `127.0.0.1` | 监听地址（跨机调用改为 `0.0.0.0` 并务必设置强 Token） |
| `push_server.port` | `6190` | 监听端口 |
| `push_server.auth_token` | `""` | `POST /push` 的 Bearer Token（未配置时拒绝所有推送） |
| `push_server.push_targets` | `[]` | 命名推送目标列表（`name` + `umo`） |

### 微信原生音乐卡片重要说明

`astrbot_plugin_wechat_native` 对音乐卡片有严格 URL 校验：
1. `public_url`、`audio_url`、`cover_url` **必须是标准 `http://` 或 `https://` 域名，不能带 `:8270` 等显式端口号，也不能是 `localhost`**（建议通过 Nginx / Caddy / Lucky 反代到 443）。
2. `cover_url` 不能包含 `#fragment`，若为 IP 字面量必须为公网 IP。
3. 需在 `wechat_native` 平台配置中开启 `enable_music_cards: true`。
4. 部分微信服务端会校验 `type=3` 音乐卡片的 `url` 字段域名（对某些自建域名返回 `service_rejected`），但允许自建 `dataUrl`（音频直链）与 `coverUrl`（封面图）。遇到此类拒收时，可在配置中填入 `podcast_card_page_url` 为公网可接受的 HTTPS 页面地址，卡片即可正常下发并播放自建音频。

若上述条件暂不满足，插件会自动降级为「标题 + 简介 + 音频链接」文本，并在提示中给出具体原因。

## 指令速查

| 指令 | 说明 |
| --- | --- |
| `/脑 <问题>`（别名 `/查`） | 多轮 RAG 问答（自动维护会话上下文与引用来源） |
| `/脑 新对话` | 重置当前聊天的追问上下文 |
| `/脑 回顾` | 历史笔记时光机 / 随机启发 |
| `/脑 记忆` | 查看已沉淀的长期记忆 |
| `/脑 记忆 添加 <内容>` | 新增一条长期记忆 |
| `/脑 状态` / `/脑状态` | 查看知识库文档数、向量块、双链图谱与最新播客 |
| `/脑 doctor` | 输出脱敏配置自检结果与当前聊天 `umo` |
| `/存 <URL或文本>` | 智能保存网页、音视频转写或灵感速记（也支持引用消息/语音发送 `/存`） |
| `/记 <文本>` | 快速保存一条灵感笔记 |
| `/播客` | 发送最新一期播客（默认微信原生音乐卡片） |
| `/播客 列表` | 列出最近 8 期播客 |
| `/播客 <序号>` | 播放指定序号的播客 |
| `/播客 生成` | 触发合成新一期每日播客 |
| `/播客 主题 <关键词>` | 触发合成一期 NotebookLM 式专题深度播客 |
| `/播客 新闻` | 基于今日已归档新闻合成纯新闻播客（未归档会自动先拉取） |
| `/播客 定制 <内容或链接>` | 按自定义主题、文案或链接合成播客（也支持引用消息发送 `/播客 定制`） |
| `/新闻`（别名 `/资讯`） | 查看最新一期已归档的每日新闻简报 |
| `/新闻 拉取` | 立即触发新闻采集、AI 精选与后端三端归档 |
| `/新闻 历史` | 查看最近历史新闻归档列表 |
| `/新闻 YYYY-MM-DD` | 查看指定日期的新闻简报 |
| `/新闻 播客` | 基于今日新闻合成配套播客 |

## 主动推送配置步骤

1. 在插件配置中开启 `push_server.enabled: true`，设置高强度随机 `push_server.auth_token`。
2. 在想接收晨间播客的私聊或群聊窗口发送 `/脑 doctor`，复制输出的 `当前会话 umo`。
3. 将其填入 `push_server.push_targets`，例如 `name: "daily_radio"`，`umo: "<你的会话 umo>"`。
4. 你的后端或定时任务即可使用 [examples/push_client.py](examples/push_client.py) 主动推送：

```bash
python3 examples/push_client.py \
  --base-url http://127.0.0.1:6190 \
  --token "$PUSH_TOKEN" \
  --target daily_radio \
  --kind music \
  --title "今日晨间播客" \
  --audio-url "https://brain.example.com/podcast/audio/episode.mp3" \
  --cover-url "https://brain.example.com/podcast/cover.png" \
  --text "本期聊了知识图谱与本地 AI 工作流。"
```

## 接入你自己的后端（支持让 AI 一键改造）

1. 查看完整 REST 接口规范：[docs/BACKEND_SPEC.md](docs/BACKEND_SPEC.md)。
2. 本地快速体验最小后端：

```bash
pip install fastapi uvicorn python-multipart
uvicorn examples.minimal_backend:app --host 127.0.0.1 --port 8270
```

3. 如果你已有 Dify / FastGPT / n8n / OpenWebUI / Obsidian API，直接把 [examples/ai_integration_prompt.md](examples/ai_integration_prompt.md) 复制给你的 AI 编码助手即可快速生成适配层。

## 本地开发与测试

```bash
uv run --with pytest --with pytest-asyncio --with aiohttp pytest
```

## License

MIT License.
