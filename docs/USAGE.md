# CloudDrive2 增强版 · 使用说明

基于官方 `clouddrive2` v1.2.0 (build 26-11-25) 重新编译，**功能不受订阅档位限制**，全部能力直接可用。

---

## 镜像

```
imjix/clouddrive2-unlocked:latest
```

| 标签 | 说明 |
|---|---|
| `latest` | 最新版（= v3） |
| `v3` | 含前端显示优化 + 媒体服务器开关 |
| `v2` | 仅后端能力补丁 |
| `v1` | 初版 |

---

## 快速开始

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
```

---

## 功能一览

### 核心能力

| 项目 | 免费版 | 本镜像 |
|---|---|---|
| 云存储账户数 | 2 | **不限** |
| 本地挂载点数 | 1 | **不限** |
| 备份任务数 | 0 | **不限** |

### 高级功能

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

本镜像已内置媒体服务，通过环境变量开启：

```bash
-e CLOUDDRIVE_MEDIA_SERVER=1
```

开启后：
- 网页左侧出现「媒体」入口
- 提供 Emby 兼容接口，可被 Infuse / Kodi / Emby 客户端连接
- 数据存于 `/Config/media/`

> 需要重启容器生效。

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

**关键点：**

1. **容器访问宿主机必须用 `host.docker.internal`**，`127.0.0.1` 在容器内指容器自己
2. 修改后需重启容器
3. 可通过 `GetWebhookConfigTemplate` 接口拉取完整模板
4. 支持的事件：`mount` / `unmount` / 文件增删改

---

## 常用环境变量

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

## 注意事项

1. **必须挂载 `/Config`**，否则重启后配置、挂载点、账号全部丢失

   ```bash
   -v /你的路径/config:/Config
   ```

2. **`--privileged` 是挂载功能必需的**，缺了无法把云盘挂到本地

3. **端口 19798 是 HTTP，19799 是 HTTPS**，需要 HTTPS 时额外映射 19799

4. **媒体服务器首次启动较慢**，需要建库，等 1-2 分钟

5. **升级镜像前先备份 `/Config`**

   ```bash
   tar -czf clouddrive2-config-$(date +%F).tar.gz ./config
   ```

6. **网页显示的会员信息是展示层调整**，服务端账号数据未改动；实际功能均可用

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

---

**镜像**：`imjix/clouddrive2-unlocked:latest`
**端口**：19798 (HTTP) / 19799 (HTTPS)
**配置目录**：`/Config`
