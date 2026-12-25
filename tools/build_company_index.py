#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重建 reports/公司研究索引.md —— 按时间倒序的公司研究索引（时间 | 公司 | 链接）。

数据源：reports/ 目录树本身（不做人工维护，可反复重跑，幂等）。
  - reports/{公司}/{YYYYMM}/            → 一轮分析（时间 = 报告正文里的分析日期 YYYY-MM-DD）
  - reports/{公司}/{YYYYMM}-重析/       → 同月重析轮，公司列加「（重析）」
  - reports/{公司}/{YYYYMM}/{YYYYMMDD-xxx}/ → 月内多轮（事件更新/重析轮），时间到日
  - reports/202606/、reports/202512/    → 旧月优先形态，只读历史，不纳入本索引
  - reports/_专题研究/、_制度与口径/    → 非公司研究，不纳入

链接规则：优先 05/06-综合裁决.md → 含「综合」的 md → 含「裁决」→「最终报告」→ 唯一 md → 目录本身。
日期规则：解析主报告正文的「分析日期/分析日/重析日」→ 前 6 行的日期 → H1 标题 → 文末行 →
          月内多轮目录名 YYYYMMDD → git 首次入库日（--follow）。全表时间到日（YYYY-MM-DD）。

用法：
    python3 tools/build_company_index.py            # 重建并写盘
    python3 tools/build_company_index.py --dry-run  # 只打印统计
"""
import os
import re
import sys
import datetime
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
REPORTS = os.path.join(REPO, "reports")
OUT = os.path.join(REPORTS, "公司研究索引.md")

MONTH_DIR = re.compile(r"^(\d{6})(?:-(.+))?$")
ROUND_DIR = re.compile(r"^(\d{8})-(.+)$")
LEGACY = {"202606", "202512"}

DATE_RE = re.compile(r"(20\d{2})\s*[-年/.]\s*(\d{1,2})\s*[-月/.]\s*(\d{1,2})")
DATE_KEYS = (
    "分析日期", "分析日", "报告日期", "重析日", "更新日", "撰写日期",
    "成稿日期", "分析时间", "复核日", "评估日",
)


def _norm(y, m, d):
    try:
        return datetime.date(int(y), int(m), int(d)).isoformat()
    except ValueError:
        return None


def parse_date(path, fallback=None):
    """从报告正文解析「分析日期」→ YYYY-MM-DD。

    优先级：① 含日期关键词的行 ② 前 6 行里出现「日期」的行 ③ 标题行(H1)
    ④ 文末「报告完 … YYYY-MM-DD」 ⑤ 目录名日期(月内多轮) ⑥ git 首次提交日 ⑦ 兜底
    """
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
    except OSError:
        return fallback
    lines = text.splitlines()

    def first_date(ln):
        m = DATE_RE.search(ln)
        return _norm(*m.groups()) if m else None

    for ln in lines[:60]:
        if any(k in ln for k in DATE_KEYS):
            d = first_date(ln)
            if d:
                return d
    for ln in lines[:6]:
        if "日期" in ln:
            d = first_date(ln)
            if d:
                return d
    for ln in lines[:3]:
        if ln.startswith("#"):
            d = first_date(ln)
            if d:
                return d
    tail = [l for l in lines[-8:] if l.strip()]
    for ln in tail:
        d = first_date(ln)
        if d:
            return d
    if fallback:
        return fallback
    return git_add_date(path)


def git_add_date(path):
    """兜底：该文件（含改名）首次入库的提交日期。"""
    try:
        rel = os.path.relpath(path, REPO)
        out = subprocess.run(
            ["git", "-C", REPO, "log", "--follow", "--diff-filter=A",
             "--format=%ad", "--date=short", "--", rel],
            capture_output=True, text=True, timeout=20,
        ).stdout.strip().splitlines()
        if out:
            return out[-1].strip()
    except Exception:
        pass
    return None


def pick_link(dirpath, relprefix):
    """挑主报告文件，返回 (显示名, 相对路径)；找不到则返回目录本身。"""
    mds = sorted(f for f in os.listdir(dirpath) if f.endswith(".md"))
    if not mds:
        return ("目录", relprefix.rstrip("/") + "/")

    def first(pred):
        for f in mds:
            if pred(f):
                return f
        return None

    cand = (
        first(lambda f: f.startswith("05-综合裁决"))
        or first(lambda f: f.startswith("06-综合裁决"))
        or first(lambda f: "综合" in f)
        or first(lambda f: "裁决" in f)
        or first(lambda f: "最终报告" in f)
        or (mds[0] if len(mds) == 1 else None)
    )
    if cand is None:
        # 兜底：排除 00-数据包 / 0X- 子报告后，取体积最大的 md 作主报告
        pool = [f for f in mds if not re.match(r"^0\d-", f)] or mds
        pool.sort(key=lambda f: os.path.getsize(os.path.join(dirpath, f)), reverse=True)
        cand = pool[0]
    if cand is None:
        return ("目录", relprefix.rstrip("/") + "/")
    return (cand, relprefix.rstrip("/") + "/" + cand)


def esc(path):
    return path.replace(" ", "%20")


def rows():
    out = []
    for comp in sorted(os.listdir(REPORTS)):
        cdir = os.path.join(REPORTS, comp)
        if not os.path.isdir(cdir):
            continue
        if comp.startswith("_") or comp in LEGACY:
            continue
        subs = sorted(s for s in os.listdir(cdir) if os.path.isdir(os.path.join(cdir, s)))
        for sub in subs:
            m = MONTH_DIR.match(sub)
            if not m:
                continue
            sdir = os.path.join(cdir, sub)
            ym = m.group(1)
            suffix = m.group(2) or ""
            time_label = f"{ym[:4]}-{ym[4:6]}"
            name = comp + (f"（{suffix}）" if suffix else "")
            has_md = any(f.endswith(".md") for f in os.listdir(sdir))
            inner = sorted(
                d for d in os.listdir(sdir) if os.path.isdir(os.path.join(sdir, d))
            )
            if has_md or not inner:
                disp, path = pick_link(sdir, f"{comp}/{sub}")
                d = parse_date(os.path.join(REPORTS, path), fallback=None)
                out.append((d or time_label, name, disp, path))
            else:
                # 月内多轮（如 Booking/202611/20261101-重析轮）
                for d in inner:
                    rdir = os.path.join(sdir, d)
                    rm = ROUND_DIR.match(d)
                    if rm:
                        t = f"{rm.group(1)[:4]}-{rm.group(1)[4:6]}-{rm.group(1)[6:8]}"
                        nm = f"{comp}（{rm.group(2)}）"
                    else:
                        t = time_label
                        nm = f"{comp}（{d}）"
                    disp, path = pick_link(rdir, f"{comp}/{sub}/{d}")
                    t = parse_date(os.path.join(REPORTS, path), fallback=t) or t
                    out.append((t, nm, disp, path))
    # 时间倒序；同月内公司名正序（两段稳定排序）
    out.sort(key=lambda r: r[1])
    out.sort(key=lambda r: r[0], reverse=True)
    return out


def build(rs):
    today = datetime.date.today().isoformat()
    lines = [
        "# 公司研究索引（按时间倒序）",
        "",
        "> **维护纪律**：每完成一轮新的公司分析（落盘 `reports/{公司}/{YYYYMM}/` 报告后），"
        "必须在本表**最上方**插入一行 —— 时间 | 公司 | 链接；同一轮内与 `git push` 一并完成。",
        "> 时间 = 该轮**分析日期**（`YYYY-MM-DD`，取自报告正文的「分析日期」，缺则回退目录名/git 首次入库日）；"
        "链接 = 该轮主报告（综合裁决/综合报告）。",
        "> 覆盖范围：2026-07 起的公司优先归档形态；2026-06 及更早的旧形态只读留档见 `reports/202606/`，不在本表。",
        "> 本表由 `tools/build_company_index.py` 从目录树生成，可幂等重跑（新增报告后重跑即可自动补行）。",
        f"> 最后更新：{today}　共 {len(rs)} 条",
        "",
        "| 时间 | 公司 | 链接 |",
        "|---|---|---|",
    ]
    for t, name, disp, path in rs:
        lines.append(f"| {t} | {name} | [{disp}]({esc(path)}) |")
    lines.append("")
    return "\n".join(lines)


def main():
    rs = rows()
    text = build(rs)
    if "--dry-run" in sys.argv:
        print(f"rows={len(rs)}")
        for r in rs[:15]:
            print(r)
        print("...")
        for r in rs[-5:]:
            print(r)
        return
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"written {OUT} rows={len(rs)}")


if __name__ == "__main__":
    main()
