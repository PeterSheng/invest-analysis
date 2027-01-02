#!/usr/bin/env python3
"""report_qc_check.py — 机械项快检 for investment-team 报告目录.

用法:
    python3 report_qc_check.py <报告目录> [--json]

只做能确定判定的机械检查（不碰需要判断的东西）:
  1. 表格列数 vs 表头列数（逐表，串行比对会误报，已按空行/标题分段）
  2. 标题紧贴表格（标题下一行直接是 | 开头，缺空行 → 多数渲染器不解析）
  3. 结尾标准评分行：`投资吸引力评分：X/5（等权四维口径` 是否存在于每份子报告
  4. 头行 `价格截至 YYYY-MM-DD 收盘` 是否存在于每份文件
  5. 评分均值算术：`(a+b+c+d)/4 = X` 与括号内四值均值是否一致；分母=4 却标「加权」→ 报错

注意：这些是启发式，命中后请回看原文再定性。已知误报见
references/report-audit-playbook.md 第 6 节。
"""
import re
import sys
import json
from pathlib import Path

HEAD_PRICE = re.compile(r"价格截至\s*\d{4}-\d{2}-\d{2}\s*收盘")
STD_SCORE = re.compile(r"投资吸引力评分[：:]\s*\**\s*\d+(?:\.\d+)?\s*/\s*5")
MEAN_ROW = re.compile(
    r"\(\s*([\d.]+)\s*\+\s*([\d.]+)\s*\+\s*([\d.]+)\s*\+\s*([\d.]+)\s*\)\s*"
    r"(?:/|÷)\s*4\s*(?:=|≈)\s*([\d.]+)"
)
LABEL_WEIGHTED = re.compile(r"加权")


def split_cells(line: str):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def is_sep_row(line: str) -> bool:
    return bool(re.fullmatch(r"[\s|:\-]+", line.strip())) and "-" in line


def check_file(path: Path):
    issues = []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    name = path.name

    # 4. 头行价格写法
    head = "\n".join(lines[:6])
    if "价格" in head and not HEAD_PRICE.search(head):
        issues.append(("P2", name, 1, "头行缺「价格截至 YYYY-MM-DD 收盘」写法"))

    # 1/2. 表格列数 & 标题紧贴表格
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("#"):
            nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
            if nxt.startswith("|"):
                issues.append(("P2", name, i + 2, "标题紧贴表格，缺空行"))
        if line.strip().startswith("|") and not is_sep_row(line):
            header = split_cells(line)
            j = i + 1
            if j < len(lines) and is_sep_row(lines[j]):
                j += 1
                while j < len(lines) and lines[j].strip().startswith("|"):
                    if not is_sep_row(lines[j]):
                        n = len(split_cells(lines[j]))
                        if n != len(header):
                            issues.append(
                                ("P1", name, j + 1,
                                 f"表格列数 {n} ≠ 表头 {len(header)}")
                            )
                    j += 1
                i = j
                continue
        i += 1

    # 5. 评分均值算术 + 加权误标
    for idx, line in enumerate(lines, 1):
        m = MEAN_ROW.search(line)
        if m:
            vals = [float(m.group(k)) for k in range(1, 5)]
            stated = float(m.group(5))
            calc = sum(vals) / 4
            if abs(calc - stated) > 0.02:
                issues.append(("P1", name, idx,
                               f"评分均值算术：四值均值 {calc:.2f} ≠ 写出 {stated}"))
            if LABEL_WEIGHTED.search(line) and "等权" not in line:
                issues.append(("P0", name, idx,
                               "分母为 4 的均值行误标「加权」（应为等权）"))

    # 3. 标准结尾评分行（子报告 01-04；00 是数据包，豁免）
    if re.match(r"^0[1-4]", name):
        tail = "\n".join(lines[-12:])
        if not STD_SCORE.search(tail):
            issues.append(("P0", name, len(lines),
                           "文末缺标准结尾评分行「投资吸引力评分：X/5（等权四维口径…」"))
    return issues


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    if not args:
        print(__doc__)
        return 1
    root = Path(args[0])
    files = sorted(root.glob("*.md"))
    if not files:
        print(f"no .md under {root}")
        return 1

    all_issues = []
    for f in files:
        all_issues += check_file(f)

    if as_json:
        print(json.dumps(all_issues, ensure_ascii=False, indent=2))
    else:
        print(f"目录: {root}   文件: {len(files)}")
        print("机械项结果（命中后回看原文再定性；见 playbook §6 已知误报）")
        print("-" * 72)
        if not all_issues:
            print("无机械项命中")
        for sev, name, ln, msg in all_issues:
            print(f"[{sev}] {name}:{ln}  {msg}")
        print("-" * 72)
        print(f"合计 {len(all_issues)} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
