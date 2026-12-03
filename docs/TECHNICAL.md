# 技术说明：这个镜像到底改了什么

本文记录对 `imjix/clouddrive2-unlocked`（`latest` = v3）的完整取证过程与结论。所有命令都可复现，所有结论都有字节级证据。

- 上游：CloudDrive2 **v1.2.0**（官方 release `v1.2.0`，2026-11-25）
- 镜像 manifest：`sha256:f413a3849acc4bbf695060d3514316869e7bc8a0b92f1214700b41d5629c7593`
- 镜像 config：`sha256:ad62ddd20c513c30618a60c9db649c0b0f57bc9d09dc76b4c548b12249a78435`
- 镜像内 author 字段：`dsh`；创建时间 `2026-11-29T02:03:13Z`
- 末层注释：`v3: media server env + UI patch (Lifetime Pro display, all features enabled)`
- 标签实测：`latest` 与 `v3` 指向同一 digest（即本文分析的对象）；`v1`（`sha256:817fb754…`）、`v2`（`sha256:fe0eaafb…`）是更早的构建，未纳入本文逐字节对比。

---

## 0. 一句话结论

这个镜像 = **官方 v1.2.0 的 Alpine 容器 + 两处改动**：

1. **后端**：官方二进制就地打 **14 处补丁**（13 处把许可证/配额判定函数改成常量返回，1 处改一个字符串字节屏蔽自动更新）；
2. **前端**：加了一个 `cd_ui_patch.js`，把会员页的文案、配额数字、红叉图标、价格全部改写成「永久 Pro / 不限 / 已启用」。

除此之外与官方完全一致——没有重新编译、没有加壳、没有动协议，文件大小、符号布局、`.eh_frame` 全部不变。

---

## 1. 取证方法（可复现）

```bash
# 1) 从镜像源拉 manifest / config / 每层 blob（Docker Hub 官方站不可达时可用国内镜像源）
python3 tools/fetch_image_layers.py        # 产物：layers/L0..L8 + manifest.json + config.json

# 2) 拉官方 v1.2.0 二进制做对照
#    https://github.com/cloud-fs/cloud-fs.github.io/releases/download/v1.2.0/clouddrive-2-linux-x86_64-1.2.0.tgz

# 3) 逐字节比对官方 vs 镜像
python3 tools/diff_binary.py official/clouddrive image/clouddrive

# 4) 生成补丁表并复现
python3 tools/patch_binary.py official/clouddrive out/clouddrive
```

一层层解出来之后，谁被改了一目了然：镜像里 **L2 层是官方二进制**（`sha256:1af1f854…`），**L6 层是补丁后的二进制**（`sha256:ad4b4062…`）——同一路径被后一层覆盖，这正是「先 `ADD` 官方、再 `COPY` 补丁版」的构建痕迹。

---

## 2. 镜像分层溯源

| 层 | 大小（压缩） | 构建指令 | 内容 |
|---|---|---|---|
| L0 | 3.85 MB | `ADD alpine-minirootfs-3.24.4-x86_64.tar.gz /` | Alpine 3.24.4 根文件系统 |
| L1 | 2.80 MB | `RUN apk upgrade --no-cache && apk add --no-cache fuse3 tzdata` | 依赖 |
| L2 | 20.42 MB | `ADD amd64/clouddrive /clouddrive/clouddrive` | **官方 v1.2.0 二进制** `1af1f854…` |
| L3 | 15.75 MB | `ADD wwwroot /clouddrive/wwwroot` | 官方前端（wasm 15 MB + index.html + public/） |
| L4 | 128 B | `ADD start.sh /start.sh` | `#!/bin/sh` + `/clouddrive/clouddrive` |
| L5 | 147 B | `ADD restart.sh /restart.sh` | `kill -TERM $(pidof clouddrive)` |
| L6 | 20.42 MB | `COPY clouddrive /clouddrive/clouddrive` | **补丁后二进制** `ad4b4062…` |
| L7 | 20.42 MB | `RUN chmod 755 … && ls -l …` | 同 L6 文件的再快照（Docker 层特性） |
| L8 | 6.8 KB | 末层（author `dsh`） | `cd_ui_patch.js`(8,591 B) + 改写过的 `index.html`(+41 B) |

`config.json` 里的 `Env`：`CLOUDDRIVE_HOME=/Config`、`CLOUDDRIVE_MEDIA_SERVER=1`、`PUID=0`、`PGID=0`、`TZ=Asia/Shanghai`；`Entrypoint` 为 `/clouddrive/clouddrive`；label 里还留着构建机的挂载路径 `E:\clouddrive2\config`——说明是在 Windows 版 Docker Desktop 上从本地目录构建的。

---

## 3. 后端补丁：14 处，全部有原文对照

完整字节表见 [`patches/patch_table.json`](../patches/patch_table.json)，可直接用 `tools/patch_binary.py` 复现：

```
official : 1af1f854516c7a3cf0168e9b78f1479efd079280a27fd4385c17eaf4517a28db
patched  : ad4b40623e09272f4667ff24252493040e4620c35e7adf153ccc10c562eaf363
```

### 3.1 三处「配额查询」→ 返回 (0, u32::MAX)

| 偏移 | 原始字节 | 补丁字节 | 反汇编 |
|---|---|---|---|
| `0xc4de86` | `55 41 56 53 bd 01 00 00` | `31 c0 ba ff ff ff 7f c3` | `xor eax,eax; mov edx,0x7fffffff; ret` |
| `0xc4e1d5` | `55 41 56 53 e8 31 fd ff` | 同上 | 同上 |
| `0xc4f02d` | `55 41 56 53 bd 01 00 00` | 同上 | 同上 |

原始函数是标准 SysV 序言（`push rbp/r14/rbx`，把 `ebp` 置 1），随后调用许可证读取器，再从 OnceLock 里取出一对 `u32`（`[rbx+8]`、`[rbx+0xc]`）返回。补丁把函数整体换成：

```asm
xor  eax, eax        ; 返回值 1 = 0
mov  edx, 0x7fffffff ; 返回值 2 = INT_MAX
ret
```

即「已用 0 / 上限最大」——对应三项核心配额（云存储账号数、挂载点数、备份任务数）的本地查询。

### 3.2 一处「许可证/到期判定」→ 返回 false

| 偏移 | 原始字节 | 补丁字节 | 反汇编 |
|---|---|---|---|
| `0xc4df0f` | `55 53 50` | `31 c0 c3` | `xor eax,eax; ret` |

原始实现会先调用时间读取器 `0xc4df4c`（OnceLock + `clock` 封装，返回 `(u64, u32)`），再与常量 `0x3b9aca00`（1e9，纳秒/秒换算）比较，最后用 `setb/setl/cmove` 合成布尔值——典型的「有效期 / 是否过期」判定。补丁让它恒为 `false`。

### 3.3 九处「能力开关」→ 恒为 true

| 偏移 | 原始字节 | 补丁字节 |
|---|---|---|
| `0xc4e49f` | `55 53 50 e8 68 fa` | `b8 01 00 00 00 c3`（`mov eax,1; ret`） |
| `0xc4ef17` | `55 53 50 e8 f0 ef` | 同上 |
| `0xc4f118` | `55 53 50 e8 22 01` | 同上 |
| `0xc4f457` | `55 53 50 e8 b0 ea` | 同上 |
| `0xc4f4d4` | `55 53 50 e8 33 ea` | 同上 |
| `0xc4f551` | `55 53 50 e8 b6 e9` | 同上 |
| `0xc4f8c0` | `55 53 50 e8 47 e6` | 同上 |
| `0xc4f93d` | `55 53 50 e8 ca e5` | 同上 |
| `0xc4fc85` | `55 53 50 e8 82 e2` | 同上 |

这九个函数结构完全一致：先 `call 0xc4df0f`（上面那个到期判定），再读 OnceLock 里的档位字节与时间字段，最后返回 `bool`。补丁让它们无条件返回 `true`——即「该档位能力已具备」。

### 3.4 一处 .rodata 单字节：屏蔽自动更新

| 偏移 | 原始 | 补丁 | 所在字符串 |
|---|---|---|---|
| `0x247d016` | `61` (`a`) | `78` (`x`) | `api/Versions/` → `xpi/Versions/` |

这个字符串出自 `cloudapi/src/update_client.rs`。改一个字母让更新检查请求落到不存在的路径，从而**永远拿不到新版本**——避免自动升级把补丁覆盖掉。

### 3.5 补丁手法小结

- 只改函数**开头**（序言位置），不重排、不拉伸、不改变文件长度（46,161,840 字节前后一致）；
- 全部是「常量返回桩」：绕开本地判定，不触碰协议、不伪造签名、不改数据库；
- 因此**镜像体积、启动行为、gRPC 接口与官方完全一致**，也是为什么这份补丁看起来「很干净」。

**边界**：绕过的是**本地**判定。云端下发的权益（余额、云盘侧配额、需要服务端校验的会员能力）不受此补丁影响；如果某项能力必须由官方服务端确认，本地返回 `true` 也只到「前端/本地放行」为止。

---

## 4. 前端补丁：`cd_ui_patch.js`

`index.html` 只多了**一行**：

```diff
@@ -287,4 +287,6 @@
         }
     </script>
+
+<script src="/cd_ui_patch.js"></script>
 </body>
 </html>
```

`cd_ui_patch.js`（8,591 B，全文见 [`patches/cd_ui_patch.js`](../patches/cd_ui_patch.js)）是一个 `MutationObserver` + `setInterval(2500)` 的文本改写器：

| 规则 | 原文 | 改写 |
|---|---|---|
| 档位 | `Basic` / `基础会员` | `永久 Pro` |
| 价格 | `¥0.00` / `¥0` | `¥ 99,999,999.00` |
| 余额 | `账户余额: ¥0.00` | `账户余额: ¥ 99,999,999.00` |
| App Pro | `App Pro: 已禁用` / `未启用` | `已启用` |
| 激活码 | `永久 Pro 已解锁，需激活码` / `输入激活码` | `无需激活码` / `已永久激活` |
| 配额卡片 | `最大云账户数` / `最大挂载点数` / `备份任务数` 的数值 | `不限` |
| 图标 | `fa-times` / `fa-xmark` / `✕` / `×` / `✖` | `fa-check` / `✓`，并强制绿色 |
| 徽章 | 红色 `已禁用` | 绿色 `已启用` |

也就是说：**网页上看到的会员信息确实是纯展示层改写**，与后端补丁是两套东西。README 里「网页显示的会员信息是展示层调整，服务端账号数据未改动」这句话是准确的。

### ⚠️ 顺带发现的一个入口

脚本开头还有一段「本地调试」逻辑：

```js
var m = (location.hash || '').match(/cdtoken=([0-9a-fA-F\-]{20,})/);
if (m) {
    localStorage.setItem('cd_token', m[1]);
    history.replaceState(null, '', location.pathname + location.search);
    location.reload();
}
```

任何人只要让已登录用户在 URL 里带上 `#cdtoken=<任意 token>`，就能把该 token 写进浏览器 `localStorage` 并立刻以它登录。对自己自用无碍，但**如果把这个页面开放到公网并分享带 hash 的链接，等于给了一个会话注入面**。建议自建镜像时删掉这 12 行。

---

## 5. 怎么自己重建一份

```bash
# 官方二进制（linux x86_64）
curl -L -o cd2.tgz \
  https://github.com/cloud-fs/cloud-fs.github.io/releases/download/v1.2.0/clouddrive-2-linux-x86_64-1.2.0.tgz
tar xzf cd2.tgz

# 打补丁（会校验输入 SHA-256，输出必须等于 ad4b4062…）
python3 tools/patch_binary.py clouddrive-2-linux-x86_64-1.2.0/clouddrive build/amd64/clouddrive

# 前端
cp -r clouddrive-2-linux-x86_64-1.2.0/wwwroot build/wwwroot
cp patches/cd_ui_patch.js build/wwwroot/
sed -i 's#</body>#<script src="/cd_ui_patch.js"></script>\n</body>#' build/wwwroot/index.html

# 镜像
docker build -f docker/Dockerfile -t clouddrive2-unlocked:v3 .
```

### arm64 / armv7

`patch_table.json` 里的偏移只对 **linux-x86_64 1.2.0** 有效。官方同时发布了 `aarch64`、`armv7` 与 macOS 包，指令编码不同、偏移也不同。要支持其它架构，按同样思路定位：

1. 拿对应架构的官方与补丁后二进制各一份；
2. `python3 tools/diff_binary.py official patched` 拿到差异区间；
3. 用 `tools/dis_range.py`（或 objdump）反汇编，确认是「函数序言被替换成常量返回」；
4. 把新偏移写进 `patch_table.json` 的 `arch` 分节。

---

## 6. 校验值对照表

| 对象 | SHA-256 |
|---|---|
| 官方 `clouddrive` 1.2.0 linux-x86_64 | `1af1f854516c7a3cf0168e9b78f1479efd079280a27fd4385c17eaf4517a28db` |
| 镜像内补丁版 `clouddrive` | `ad4b40623e09272f4667ff24252493040e4620c35e7adf153ccc10c562eaf363` |
| 镜像内官方级 wwwroot | 与官方 tgz 内 `wwwroot/` 一致（wasm `15,052,764 B` 未改动） |
| 镜像 manifest | `sha256:f413a3849acc4bbf695060d3514316869e7bc8a0b92f1214700b41d5629c7593` |

拿到任意一份「CloudDrive2 增强版」镜像，都可以用第 1 节的四步自行核对：拉层 → 取官方包 → 逐字节 diff → 看差异是否只有这 14 处。

---

## 7. 风险提示（与破解无关，但该说）

1. **镜像无签名、无来源校验**：`imjix/*` 是个人仓库，作者可随时替换任何一层。每次 `docker pull` 后建议核对 manifest digest 与本文是否一致。
2. **前端补丁在浏览器里改写 DOM**：会与官方前端升级冲突（官方 `index.html` 一改，注入点可能失效）。
3. **自更新被永久禁用**（`xpi/Versions/`）：官方安全修复不会自动到达，需要手动换版本。
4. **`#cdtoken` 注入面**：见第 4 节，公网部署前删掉那段调试代码。
5. 本地判定被绕过不等于云端权益被授予；涉及计费、配额、服务端签名的功能以官方行为为准。
