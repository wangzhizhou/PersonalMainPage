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
    print(f"==> 已设置只读权限：{pdf_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
