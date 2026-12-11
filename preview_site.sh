#!/usr/bin/env bash
# -*- coding: utf-8 -*-
#
# 本地预览：启动 Hugo 开发服务器并自动打开浏览器。
#
# 用法:
#   ./preview_site.sh                  # http://localhost:1313
#   PORT=8080 ./preview_site.sh        # 指定端口
#   HOST=0.0.0.0 ./preview_site.sh     # 允许局域网内其他设备访问
#   LAN=1 ./preview_site.sh            # HOST=0.0.0.0 的简写
#   NO_OPEN=1 ./preview_site.sh        # 不自动打开浏览器

set -euo pipefail

cd "$(dirname "$0")"

PORT="${PORT:-1313}"
HOST="${HOST:-127.0.0.1}"
NO_OPEN="${NO_OPEN:-0}"

if [ "${LAN:-0}" = "1" ]; then
  HOST="0.0.0.0"
fi

detect_lan_ip() {
  # macOS
  if command -v ipconfig >/dev/null 2>&1; then
    for iface in en0 en1 en2; do
      ip="$(ipconfig getifaddr "$iface" 2>/dev/null || true)"
      if [ -n "$ip" ]; then
        printf '%s\n' "$ip"
        return 0
      fi
    done
  fi

  # Linux：优先取默认路由的源地址
  if command -v ip >/dev/null 2>&1; then
    ip="$(ip route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") { print $(i + 1); exit }}')"
    if [ -n "$ip" ]; then
      printf '%s\n' "$ip"
      return 0
    fi
  fi

  if command -v hostname >/dev/null 2>&1; then
    hostname -I 2>/dev/null | awk '{print $1}'
  fi
}

if ! command -v hugo >/dev/null 2>&1; then
  echo "未找到 hugo，请先安装：https://gohugo.io/installation/" >&2
  exit 1
fi

echo "==> 同步主题子模块"
git submodule update --init --recursive

LOCAL_URL="http://localhost:${PORT}/"
LAN_IP=""

case "$HOST" in
  0.0.0.0|"")
    LAN_IP="$(detect_lan_ip || true)"
    if [ -n "$LAN_IP" ]; then
      BASE_URL="http://${LAN_IP}:${PORT}/"
    else
      BASE_URL="${LOCAL_URL}"
    fi
    ;;
  127.0.0.1|localhost)
    BASE_URL="${LOCAL_URL}"
    ;;
  *)
    BASE_URL="http://${HOST}:${PORT}/"
    LOCAL_URL="${BASE_URL}"
    LAN_IP="$HOST"
    ;;
esac

echo "==> 启动预览（Ctrl+C 退出）"
echo "    本机:   ${LOCAL_URL}"
if [ "$HOST" = "0.0.0.0" ] || [ "$HOST" = "" ]; then
  if [ -n "$LAN_IP" ]; then
    echo "    局域网: http://${LAN_IP}:${PORT}/"
    echo "    手机 / 其他电脑连到同一个 Wi-Fi 后访问上面的局域网地址。"
  else
    echo "    未检测到局域网 IP；仍可用本机地址访问，或手动指定 HOST=<局域网 IP>。"
  fi
  echo "    如无法访问，请检查 macOS 防火墙是否允许 Hugo 接受传入连接。"
elif [ "$HOST" != "127.0.0.1" ] && [ "$HOST" != "localhost" ]; then
  echo "    局域网: ${BASE_URL}"
fi

# --renderToMemory 必须保留：否则 hugo server 会把渲染结果写进 Orz/public，
# 与 ./scripts/build_site.sh 的生产构建（--minify + 线上 baseURL）写同一目录。
# 结果是本地预览直接服务生产的 public/ 文件，页面里所有链接都指向线上域名。
hugo --source Orz server \
  --buildDrafts \
  --renderToMemory \
  --port "${PORT}" \
  --bind "${HOST}" \
  --baseURL "${BASE_URL}" &
SERVER_PID=$!

cleanup() {
  kill "${SERVER_PID}" 2>/dev/null || true
  wait "${SERVER_PID}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

sleep 2
if [ "${NO_OPEN}" != "1" ]; then
  if command -v open >/dev/null 2>&1; then
    open "${LOCAL_URL}"
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "${LOCAL_URL}" >/dev/null 2>&1 || true
  fi
fi

wait "${SERVER_PID}"
