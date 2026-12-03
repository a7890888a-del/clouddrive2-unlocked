# CloudDrive2 增强版镜像
#
# 构建前先准备好：
#   build/amd64/clouddrive      官方 v1.2.0 linux-x86_64 二进制（打补丁后）
#   build/wwwroot/              官方 v1.2.0 前端静态资源
#
# 官方原始包：https://github.com/cloud-fs/cloud-fs.github.io/releases/tag/v1.2.0
#   clouddrive-2-linux-x86_64-1.2.0.tgz   -> clouddrive
#   clouddrive-2-linux-aarch64-1.2.0.tgz  -> 同理 arm64
#
# 打补丁：
#   python3 tools/patch_binary.py build/amd64/clouddrive build/amd64/clouddrive.patched
#   mv build/amd64/clouddrive.patched build/amd64/clouddrive
#
# 构建：
#   docker build -f docker/Dockerfile -t imjix/clouddrive2-unlocked:v3 .

ARG ALPINE_VERSION=3.24.4
FROM alpine:${ALPINE_VERSION}

ARG TARGETARCH=amd64

RUN apk upgrade --no-cache && apk add --no-cache fuse3 tzdata

ADD build/${TARGETARCH}/clouddrive /clouddrive/clouddrive
ADD build/wwwroot /clouddrive/wwwroot
ADD docker/start.sh /start.sh
ADD docker/restart.sh /restart.sh

RUN chmod 755 /clouddrive/clouddrive /start.sh /restart.sh && ls -l /clouddrive/clouddrive

ENV CLOUDDRIVE_HOME=/Config \
    CLOUDDRIVE_MEDIA_SERVER=1 \
    PUID=0 \
    PGID=0 \
    TZ=Asia/Shanghai

EXPOSE 19798

ENTRYPOINT ["/clouddrive/clouddrive"]
