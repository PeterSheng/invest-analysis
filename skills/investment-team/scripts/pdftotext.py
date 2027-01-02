#!/usr/bin/env python3
"""pdftotext 替代实现（本机无 poppler / 无 sudo 安装权限，用已装 pypdf 实现）。

用法（兼容 pdftotext 常用参数）:
    python3 pdftotext.py -layout in.pdf out.txt
    python3 pdftotext.py -layout in.pdf -        # 输出到 stdout
    python3 pdftotext.py in.pdf out.txt

仅支持 -layout / -png 之外的基本参数；文本按页拼接，页间以 \f 分隔（同 pdftotext）。
"""
import sys
from pathlib import Path

try:
    from pypdf import PdfReader
except ImportError:
    sys.exit("缺少 pypdf。请用带 pypdf 的 python 运行：/home/admin/.hermes/installs/*/environments/*/venv/bin/python3")


def main():
    args = [a for a in sys.argv[1:] if a not in ("-layout", "-raw", "-nopgbrk", "-q")]
    if len(args) < 1:
        sys.exit(__doc__)
    src = Path(args[0])
    out = args[1] if len(args) > 1 else None
    reader = PdfReader(str(src))
    pages = []
    for i, page in enumerate(reader.pages, 1):
        try:
            pages.append(page.extract_text() or "")
        except Exception as e:  # 单页失败不整体崩
            pages.append(f"[页 {i} 提取失败: {e}]")
    text = "\f".join(pages)
    if out in (None, "-"):
        sys.stdout.write(text)
    else:
        Path(out).write_text(text, encoding="utf-8")
        print(f"{src.name}: {len(reader.pages)} 页 -> {out}")


if __name__ == "__main__":
    main()
