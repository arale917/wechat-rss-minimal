# wechat-rss-minimal

极简、低攻击面的微信公众号转全文 RSS 2.0 / OPML 2.0 自托管服务。

直连微信读书 Web（`weread.qq.com`）抓取最新文章并清洗为干净的全文 HTML，零第三方中转、零浏览器依赖（无 Playwright / Chromium），专为 **Miniflux** 等自建 RSS 阅读器设计。

## 特性

- **直连零中转**：仅与 `weread.qq.com` 通信，不经过任何第三方中转服务器，Cookie 仅存在本地 SQLite。
- **全文输出 & 规范链接**：提取 `#js_content` 正文、还原 `data-src` 图片并添加 `referrerpolicy="no-referrer"`，输出规范化 `mp.weixin.qq.com` 原文链接与真实发布时间（`+0800`）。
- **免搜索频控导入**：直接粘贴公众号文章链接（推荐含 `__biz=` 的长链）或 `__biz` 即可导入；内置单页管理界面 `/admin/ui` 支持 **Cookie 网页更新**、**单个查重生成 RSS**、以及 **批量导入（每批最多 50 个）并导出 OPML**。
- **只读缓存 & 显式熔断**：RSS/OPML 端点只读本地 SQLite（支持 `ETag` / `304`），阅读器轮询绝不触发上游请求；Cookie 过期或触发限流时立即熔断，`GET /health` 返回 `503`。
- **默认安全**：容器非 root 运行、默认仅绑定 `127.0.0.1:8090`、不配置 `ADMIN_TOKEN` 时自动禁用 `/admin/*`、日志屏蔽 Cookie / `Set-Cookie`。

## 工作原理与已知限制

- 本项目将公众号 `__biz` 映射为微信读书 `MP_WXS_<数字>`，通过 **Cover 增量模式**（`/api/mp/cover` + `/web/mp/content`）定时拉取最新文章并自动解析 `Set-Cookie` 续期会话。
- **单次仅抓最新 1 篇**：不支持批量回溯历史文章；若一次推送含多条，通常仅捕获最新主条，依靠定时任务持续累积。
- **Cookie 保活**：`wr_skey` 自动续期，当长期凭证（`wr_rt`）失效时需重新登录更新 Cookie；建议优先使用微信小号登录微信读书。

---

## 快速开始

### 方式一：Docker Compose（NAS / 服务器推荐）

1. 准备配置目录并编辑 `.env`：

```bash
mkdir -p wechat-rss-minimal/data && cd wechat-rss-minimal
cp .env.example .env
```

常用环境变量：

```dotenv
# Miniflux 访问本服务的地址（同 Docker 网络填容器名，如 http://wechat-rss-minimal:8090）
FEED_BASE_URL=http://127.0.0.1:8090

# 开启 /admin/ui 和 /admin/* 管理接口时设置一个强密码；留空则完全禁用管理接口
ADMIN_TOKEN=change-me-to-a-strong-token

# 定时抓取间隔（小时）
SYNC_INTERVAL_HOURS=6
```

2. 使用预构建多架构镜像（支持 `linux/amd64` / `linux/arm64`）：

```yaml
services:
  wechat-rss-minimal:
    image: ghcr.io/arale917/wechat-rss-minimal:latest
    container_name: wechat-rss-minimal
    restart: unless-stopped
    env_file:
      - .env
    ports:
      - "127.0.0.1:8090:8090"
    volumes:
      - ./data:/app/data
```

启动与更新：

```bash
docker compose up -d
# 后续更新到最新版本
docker compose pull && docker compose up -d
```

### 方式二：云端部署（Railway / Zeabur）

[![Deploy on Railway](https://railway.com/button.svg)](https://railway.app/new/template?template=https://github.com/arale917/wechat-rss-minimal&envs=ADMIN_TOKEN,FEED_BASE_URL)

- **Zeabur**：在 [Zeabur 控制台](https://zeabur.com/)选择「从 GitHub 仓库部署」并导入 `arale917/wechat-rss-minimal`（自动识别 `Dockerfile`）。

> **云端部署提醒**：
> 1. 请务必挂载持久化卷到 `/app/data`（保存 SQLite 数据库与续期后的 Cookie）；
> 2. 在环境变量中设置 `ADMIN_TOKEN` 与 `FEED_BASE_URL=https://<你的云端域名>`；
> 3. 部署完成后直接访问 `https://<你的云端域名>/admin/ui` 在网页中填入微信读书 Cookie 并导入公众号，无需 SSH 进容器。

### 方式三：PyPI / 本地安装

```bash
# 直接运行（需 Python 3.12+）
pip install wechat-rss-minimal
# 或使用 uvx
uvx wechat-rss-minimal serve
```

---

## 配置微信读书 Cookie 与导入公众号

### 1. 获取微信读书 Cookie

浏览器登录 [weread.qq.com](https://weread.qq.com/)，打开 DevTools → Network，复制任意 `weread.qq.com` 请求头中的完整 `Cookie`（需包含 `wr_vid`、`wr_skey`，最好含 `wr_rt`）。

### 2. 通过内置管理页操作（推荐）

在 `.env` 配置 `ADMIN_TOKEN` 后打开 `http://127.0.0.1:8090/admin/ui`：
1. 顶部输入 `ADMIN_TOKEN` 点击「连接」；
2. 在「微信读书登录态」卡片粘贴 Cookie 保存（后续也可在此查看状态或一键触发续期）；
3. **单个查重导入**：粘贴文章链接或 `__biz` → 查重 → 一键生成并复制 RSS 链接；
4. **批量导入（每批最多 50 个）**：每行一条 `文章链接` 或 `__biz,公众号名,分类`，自动跳过已存在账号，完成后可直接点击「下载本次 OPML」或「下载全量 OPML」导入 Miniflux。

### 3. 通过 CLI 操作（可选）

```bash
# 写入 Cookie 并查看状态
docker compose exec -T wechat-rss-minimal /app/.venv/bin/wechat-rss auth set --cookie-file /dev/stdin < /tmp/weread_cookie.txt
docker compose exec wechat-rss-minimal /app/.venv/bin/wechat-rss auth status

# 批量导入与手动同步
docker compose exec wechat-rss-minimal /app/.venv/bin/wechat-rss import /app/data/accounts.txt --dry-run
docker compose exec wechat-rss-minimal /app/.venv/bin/wechat-rss import /app/data/accounts.txt
docker compose exec wechat-rss-minimal /app/.venv/bin/wechat-rss sync
```

---

## 本地开发

```bash
cp .env.example .env
uv sync
uv run pytest -v
uv run wechat-rss serve
```

## 常用端点

| 路径 | 说明 |
|---|---|
| `GET /feed/{slug}.xml` | 单公众号全文 RSS 2.0（支持 `ETag` / `304`） |
| `GET /opml.xml` | 全量 OPML 2.0（按分类分组，可直接导入 Miniflux） |
| `GET /health` | 健康检查（正常返回 `200`，Cookie 过期/限流返回 `503`） |
| `GET /admin/ui` | 极简管理页（Cookie 管理、单号查重、批量导入 ≤50、导出 OPML） |

## 安全提示与免责声明

- **请勿将无保护的 `/admin/*` 暴露至公网**。如需通过反代域名对外分享 RSS，仅放行 `/feed/` 与 `/opml.xml`，拦截 `/admin/*`（或为 `/admin/*` 配置强 `ADMIN_TOKEN` + Cloudflare Access）。
- 请勿在 Git 仓库中提交 `.env`、`data/` 或任何 Cookie 文件。
- 本项目仅供个人学习与自托管 RSS 阅读使用，请遵守相关平台服务条款，合理控制抓取频率，切勿用于高频采集或商业用途。

## License

[MIT](./LICENSE)
