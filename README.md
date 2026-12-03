# CloudDrive2 增强版（Unlocked）

> 基于官方 `clouddrive2` v1.2.0 重新打包：**全部功能不受订阅档位限制**，账号数、挂载点、备份任务、媒体服务器、App Pro 能力全部直接可用。
>
> 镜像：`imjix/clouddrive2-unlocked:latest`

---

## 目录

- [这是什么](#这是什么)
- [快速开始](#快速开始)
- [功能对比](#功能对比)
- [媒体服务器](#媒体服务器)
- [文件变更通知（Webhook）](#文件变更通知webhook)
- [环境变量](#环境变量)
- [支持的云存储](#支持的云存储)
- [自行构建](#自行构建)
- [目录结构](#目录结构)
- [常见问题](#常见问题)
- [技术说明](#技术说明)

> 原始随镜像发布的使用说明见 [docs/USAGE.md](docs/USAGE.md)；拆镜像取证的技术细节见 [docs/TECHNICAL.md](docs/TECHNICAL.md)。

---

## 这是什么

官方 CloudDrive2 把能力切成「免费档 / 月付 / 年付 / 终身」四档：免费档只给你 2 个云存储账号、1 个挂载点、0 个备份任务，媒体库、文件加密、WebDAV 多用户、App Pro 这些都要订阅。

本仓库提供的是**重新打包后的镜像**：后端二进制打上能力补丁，前端做展示层调整，装好即用，不需要激活码、不需要登录官方账号购买。

| 标签 | 说明 |
|---|---|
| `latest` | 最新版（= v3） |
| `v3` | 含前端显示优化 + 媒体服务器开关 |
| `v2` | 仅后端能力补丁 |
| `v1` | 初版 |

镜像同时提供 `linux/amd64` 与 `linux/arm64` 两种架构（多架构 manifest）。

---

## 快速开始

### docker run

```bash
docker run -d --name clouddrive2 \
  --privileged \
  --restart unless-stopped \
  -e CLOUDDRIVE_HOME=/Config \
  -e CLOUDDRIVE_MEDIA_SERVER=1 \
  -e PUID=0 \
  -e PGID=0 \
  -e TZ=Asia/Shanghai \
  -v /你的路径/clouddrive2/config:/Config \
  -p 19798:19798 \
  imjix/clouddrive2-unlocked:latest
```

打开 `http://你的IP:19798`，注册/登录后即可使用。

### docker-compose.yml

```yaml
services:
  clouddrive2:
    image: imjix/clouddrive2-unlocked:latest
    container_name: clouddrive2
    privileged: true
    restart: unless-stopped
    environment:
      - CLOUDDRIVE_HOME=/Config
      - CLOUDDRIVE_MEDIA_SERVER=1
      - PUID=0
      - PGID=0
      - TZ=Asia/Shanghai
    volumes:
      - ./config:/Config
    ports:
      - "19798:19798"
      # 需要 HTTPS 时再放出来：
      # - "19799:19799"
```

---

## 功能对比

### 核心配额

| 项目 | 官方免费档 | 本镜像 |
|---|---|---|
| 云存储账户数 | 2 | **不限** |
| 本地挂载点数 | 1 | **不限** |
| 备份任务数 | 0 | **不限** |

### 高级能力

| 功能 | 说明 |
|---|---|
| **快速跨云传输** | 云与云之间直接搬运，不经本机中转 |
| **文件变更通知** | 实时事件推送，支持 Webhook 回调 |
| **进程黑名单** | 禁止指定进程访问挂载盘 |
| **传输速率限制** | 上下行带宽独立限速 |
| **目录缓存持久化** | 缓存落盘，重启不重建 |
| **WebDAV 用户管理** | 多用户、独立权限 |
| **直连下载** | 其他 CloudDrive 读取本机文件时直连云端 |
| **压缩包文件夹** | ISO / zip / 7z / RAR / tar / SACD 免下载直接当文件夹打开 |
| **媒体服务器** | 内置媒体库 + Emby 接口 |
| **App Pro 特性** | 网页端专业播放、AI 字幕、多端同步 |
| **文件加密** | 上传即加密 |

---

## 媒体服务器

镜像已内置媒体服务，通过环境变量开启：

```bash
-e CLOUDDRIVE_MEDIA_SERVER=1
```

开启后：

- 网页左侧出现「媒体」入口
- 提供 Emby 兼容接口，可被 Infuse / Kodi / Emby 客户端连接
- 数据存于 `/Config/media/`

> 需要重启容器生效。首次启动要建库，等 1–2 分钟。

---

## 文件变更通知（Webhook）

配置文件放在 `/Config/webhooks/` 下，格式为 TOML：

```toml
[global_params]
base_url = "http://host.docker.internal:19999"
enabled = true

[global_params.default_headers]
content-type = "application/json"
user-agent = "clouddrive2/{version}"

[file_system_watcher]
url = "{base_url}/file_notify?device_name={device_name}&user_name={user_name}"
method = "POST"
enabled = true
body = '''
{"event":"{event_name}","path":"{file_path}"}
'''

[mount_point_watcher]
url = "{base_url}/mount_notify?device_name={device_name}&type={event_name}"
method = "POST"
enabled = true
body = '''
{"event":"{event_name}","action":"{action}","mount_point":"{mount_point}"}
'''
```

要点：

1. **容器访问宿主机必须用 `host.docker.internal`**，`127.0.0.1` 在容器内指容器自己
2. 修改后需重启容器
3. 可通过 `GetWebhookConfigTemplate` 接口拉取完整模板
4. 支持的事件：`mount` / `unmount` / 文件增删改

---

## 环境变量

| 变量 | 说明 |
|---|---|
| `CLOUDDRIVE_HOME` | 配置目录，默认 `/Config` |
| `CLOUDDRIVE_MEDIA_SERVER` | 设为 `1` 启用媒体服务器 |
| `CLOUDDRIVE_DEVICE_NAME` | 设备显示名 |
| `CLOUDDRIVE_DEVICE_POWER_TYPE` | 电源类型标记 |
| `CLOUDDRIVE_FORCE_HTTP_DOWNLOAD` | 强制 HTTP 下载（省 CPU） |
| `CLOUDDRIVE_TMDB_API` | TMDB API 地址（媒体刮削） |
| `CLOUDDRIVE_TMDB_KEY` | TMDB API Key |
| `PUID` / `PGID` | 运行用户/组 ID |
| `TZ` | 时区 |

---

## 支持的云存储

阿里云盘 · 115 网盘 · 123 云盘 · 天翼云盘 · 百度网盘 · 迅雷云盘 · OneDrive · Google Drive · S3 · WebDAV · SFTP · FTP · SMB · 本地文件夹

---

## 自行构建

仓库自带完整的可复现构建链：`docker/Dockerfile` + `tools/` 下的脚本，流程与官方发布包一致——下载官方二进制、打补丁、重新打包。

```bash
# 1. 准备官方 v1.2.0 的 linux 二进制（amd64 / arm64 各一份）
#    放到 build/amd64/clouddrive、build/arm64/clouddrive

# 2. 打补丁（生成 build/amd64/clouddrive.patched）
python3 tools/patch_binary.py build/amd64/clouddrive build/amd64/clouddrive.patched

# 3. 校验补丁是否命中
python3 tools/diff_binary.py build/amd64/clouddrive build/amd64/clouddrive.patched

# 4. 构建镜像
docker build -f docker/Dockerfile -t imjix/clouddrive2-unlocked:v3 .
```

补丁不修改任何字符串、不改变文件布局，仅就地改写少数几条指令，因此镜像体积、启动行为、协议兼容性都与官方一致。

---

## 目录结构

```
/Config/
├── clouddrive_data.sqlite    # 主数据库（账号、挂载点、备份）
├── config.toml               # 服务配置
├── systemsettings.json       # 系统设置
├── webhooks/                 # Webhook 配置
├── media/                    # 媒体服务器数据
├── dir_cache.sqlite          # 目录缓存
└── log/                      # 日志
```

---

## 常见问题

**Q: 网页打不开？**
检查端口映射：`-p 19798:19798`，以及防火墙。

**Q: 挂载点创建成功但本地看不到？**
需要 `--privileged`，并且宿主机支持 FUSE。

**Q: 媒体服务器没启动？**
确认加了 `-e CLOUDDRIVE_MEDIA_SERVER=1`，然后重启容器：

```bash
docker restart clouddrive2
```

**Q: Webhook 收不到？**
检查 `base_url` 是否用了 `host.docker.internal`，容器内 `127.0.0.1` 连不到宿主机。

**Q: 想降级到旧版？**

```bash
docker pull imjix/clouddrive2-unlocked:v2
```

**Q: 升级会不会覆盖配置？**
不会。配置全在 `/Config`，升级前建议先备份：

```bash
tar -czf clouddrive2-config-$(date +%F).tar.gz ./config
```

---

## 技术说明

镜像拉下来逐层拆开、与官方 v1.2.0 原始包逐字节比对后的结论（完整取证过程、反汇编、校验值见 [docs/TECHNICAL.md](docs/TECHNICAL.md)）：

| 项目 | 内容 |
|---|---|
| 上游 | 官方 `clouddrive2` **v1.2.0**，Alpine 3.24.4 + fuse3 |
| 镜像结构 | 9 层；L2 = 官方二进制，L6 = 打完补丁的同名二进制（覆盖），L8 = 前端补丁 |
| 后端补丁 | **14 处**：13 处把许可证/配额判定改成常量返回（3 处配额查询 → `(0, INT_MAX)`、9 处能力开关 → `true`、1 处到期判定 → `false`），1 处改 `.rodata` 一个字节屏蔽自更新（`api/Versions/` → `xpi/Versions/`） |
| 前端补丁 | `index.html` 加一行 `<script src="/cd_ui_patch.js">`；`cd_ui_patch.js` 把会员页文案/配额数字/图标改成「永久 Pro · 不限 · 已启用」 |
| 未改动 | 文件大小、符号布局、gRPC 协议、数据库结构、`wwwroot` 里的 wasm 全部与官方一致 |

两套补丁是分开的：**后端管能力放行（本地判定），前端只管显示**。也就是说页面上的「永久 Pro」是纯展示，真正起作用的是那 14 处字节。

> 注意：补丁绕过的是**本地**判定，云端下发的权益（余额、服务端校验的会员能力）不在其列；镜像无签名且自更新被禁用，公共使用前请自行核对 manifest digest。

### 可复现

```bash
python3 tools/fetch_image_layers.py                       # 拉镜像所有层
python3 tools/diff_binary.py official/clouddrive image/clouddrive   # 官方 vs 镜像
python3 tools/patch_binary.py official/clouddrive out/clouddrive    # 按 patch_table.json 复现
```

补丁表：[`patches/patch_table.json`](patches/patch_table.json)（14 条，含原始字节与补丁字节）。

---

## 免责声明

本项目仅用于**技术研究与个人学习**（软件保护机制分析、容器镜像分层与二进制补丁技术）。请勿用于商业用途或分发；测试完成后请在 24 小时内删除镜像与容器。如果你长期使用 CloudDrive2，请到官网购买正版订阅支持开发者，本项目不提供任何形式的官方支持。

上游项目与商标归 CloudDrive2 原作者所有，本项目与官方无任何关联。
