#!/usr/bin/env bash
# 重新生成简历 PDF 并构建站点。
#
# 依赖：
#   - Hugo
#   - Node.js 22+ 与 Chrome / Chromium（生成 PDF）
#   - Python 3 + PyMuPDF（设置 PDF 只读权限）
#
# 用法：
#   ./scripts/generate_resume_assets.sh

set -euo pipefail

cd "$(dirname "$0")/.."

for command in hugo node python3; do
  if ! command -v "${command}" >/dev/null 2>&1; then
    echo "未找到 ${command}，无法生成简历资源。" >&2
    exit 1
  fi
done

echo "==> 构建站点"
./scripts/build_site.sh

echo "==> 生成简历 PDF"
node scripts/generate_resume_pdf.mjs

echo "==> 重新构建站点"
./scripts/build_site.sh

echo "==> 完成"
