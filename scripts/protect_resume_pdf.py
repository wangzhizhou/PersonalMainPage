#!/usr/bin/env python3
"""给简历 PDF 设置只读权限。

允许：阅读、打印、高质量打印、复制文本、无障碍读取。
禁止：修改页面、添加注释/标注、填写表单、组装页面。

注意：PDF 权限是阅读器层面的约定，合规阅读器会遵守；不能阻止截图或
不遵守权限的第三方工具。

依赖：
    python3 -m pip install pymupdf
"""

from __future__ import annotations

import argparse
import secrets
import sys
from pathlib import Path

try:
    import fitz
except ImportError:  # pragma: no cover
    sys.exit("缺少 PyMuPDF，请先运行：python3 -m pip install pymupdf")

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PDF = ROOT / "Orz/static/resume/wangzhizhou-resume.pdf"

READ_ONLY_PERMISSIONS = int(
    fitz.PDF_PERM_PRINT
    | fitz.PDF_PERM_PRINT_HQ
    | fitz.PDF_PERM_COPY
    | fitz.PDF_PERM_ACCESSIBILITY
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    pdf_path = args.pdf.resolve()
    if not pdf_path.exists():
        print(f"找不到 PDF：{pdf_path}", file=sys.stderr)
        return 1

    document = fitz.open(pdf_path)
    if document.needs_pass:
        print(f"PDF 已加密且需要密码，无法设置权限：{pdf_path}", file=sys.stderr)
        return 1

    # Chrome 打印出的 PDF 会按字号拆分字体子集，做一次真子集化能再省 10% 左右。
    # 失败时忽略：subset 失败不应阻断整个生成流程。
    before_kb = pdf_path.stat().st_size / 1024
    try:
        document.subset_fonts()
    except Exception as error:  # pragma: no cover - 依赖字体表结构
        print(f"    （字体子集化跳过：{error}）")

    image_count = sum(len(page.get_images()) for page in document)

    temp_path = pdf_path.with_name(f".{pdf_path.stem}.protected{pdf_path.suffix}")
    document.save(
        temp_path,
        encryption=fitz.PDF_ENCRYPT_AES_256,
        owner_pw=secrets.token_urlsafe(24),
        user_pw="",
        permissions=READ_ONLY_PERMISSIONS,
        garbage=4,
        deflate=True,
    )
    document.close()
    temp_path.replace(pdf_path)
    after_kb = pdf_path.stat().st_size / 1024
    print(
        f"==> 已设置只读权限：{pdf_path.relative_to(ROOT)}"
        f"（{before_kb:.0f} KB → {after_kb:.0f} KB，{image_count} 张图片）"
    )
    if image_count == 0:
        print(
            "    提示：PDF 里没有任何图片。若简历配置了 person.photo，"
            "检查该 img 是否被加了 loading=\"lazy\"（打印前可能还没加载）或被样式隐藏。",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
