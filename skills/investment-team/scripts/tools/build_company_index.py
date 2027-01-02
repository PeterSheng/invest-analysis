#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重建 reports/公司研究索引.md —— 按时间倒序的公司研究索引（时间 | 公司 | 综合分 | 链接）。

数据源：reports/ 目录树本身（不做人工维护，可反复重跑，幂等）。
  - reports/{公司}/{YYYYMM}/            → 一轮分析（时间 = 报告正文里的分析日期 YYYY-MM-DD）
  - reports/{公司}/{YYYYMM}-重析/       → 同月重析轮，公司列加「（重析）」
  - reports/{公司}/{YYYYMM}/{YYYYMMDD-xxx}/ → 月内多轮（事件更新/重析轮），时间到日
  - reports/202606/、reports/202512/    → 旧月优先形态，只读历史，不纳入本索引
  - reports/_专题研究/、_制度与口径/    → 非公司研究，不纳入

链接规则：优先 05/06-综合裁决.md → 含「综合」的 md → 含「裁决」→「最终报告」→ 唯一 md → 目录本身。
日期规则：解析主报告正文的「分析日期/分析日/重析日」→ 前 6 行的日期 → H1 标题 → 文末行 →
          月内多轮目录名 YYYYMMDD → git 首次入库日（--follow）。全表时间到日（YYYY-MM-DD）。
综合分规则：从主报告正文抓「综合评分」——按优先级尝试 ① `<关键词> … X / 5` ② 行内任意 `X/5`
          ③ `X/10`（÷2 折算到 5 分制）④ `X/4`（×5/4）⑤ `(a+b+c+d)/4` 算术式 ⑥ `等权平均 X`
          ⑦ 表中带「综合」的行取最后一个 1–5 区间数值 ⑧ 四位大师 `/5` 行取均值。
          全部失败 → 留空（如中国财险 202610 只给评级未给分）。

用法：
    python3 tools/build_company_index.py            # 重建并写盘
    python3 tools/build_company_index.py --dry-run  # 只打印统计
"""
import os
import re
import sys
import datetime
import subprocess
from decimal import Decimal, ROUND_HALF_UP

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

# 手工维护的显示名覆盖：脚本只看目录名，同月重析目录（如 凌霄泵业/202612）
# 没有 -重析 后缀时会被写回裸公司名 → 在此显式钉住，保证幂等重跑不丢标记。
LABEL_OVERRIDES = {
    ("凌霄泵业", "202612"): "凌霄泵业（重析）",
}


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


# ---------------- 综合分提取 ----------------

_KW = ("综合", "等权", "四大师")
_MASTERS = ("段永平", "巴菲特", "芒格", "李录")


def _r2(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _line_rules(line):
    """对单行按优先级尝试各种分值写法，返回 float 或 None。"""
    # ① X / 5
    m = re.search(r"(\d\.\d{1,2})\s*/\s*5(?:\.0{1,2})?", line)
    if m and 1 <= float(m.group(1)) <= 5:
        return _r2(float(m.group(1)))
    # ② X / 10 → 5 分制
    m = re.search(r"(\d\.\d{1,2})\s*/\s*10\b", line)
    if m and 1 <= float(m.group(1)) <= 10:
        return _r2(float(m.group(1)) / 2)
    # ③ X / 4 → 5 分制
    m = re.search(r"(\d\.\d{1,2})\s*/\s*4(?:\.0)?\b", line)
    if m and 1 <= float(m.group(1)) <= 4:
        return _r2(float(m.group(1)) * 5 / 4)
    # ④ 显式「综合评分 …= X」（必须带「评分/分」字样，避免抓到表格首列）
    m = re.search(
        r"(?:综合评分|综合分|四大师综合(?:加权)?评分|加权(?:综合)?评分)"
        r"[^0-9\n]{0,16}?(\d\.\d{1,2})", line)
    if m and 1 <= float(m.group(1)) <= 5:
        return _r2(float(m.group(1)))
    # ⑤ 四项算术平均 (a+b+c+d)/4 或 ÷4
    m = re.search(
        r"[（(]\s*([\d.]+)\s*\+\s*([\d.]+)\s*\+\s*([\d.]+)\s*\+\s*([\d.]+)\s*[）)]"
        r"\s*(?:=\s*[\d.]+\s*)?(?:÷|/)\s*4", line)
    if m:
        v = sum(float(x) for x in m.groups()) / 4
        if 1 <= v <= 5:
            return _r2(v)
    # ⑤b 上轮 → 本轮（箭头右侧为本轮）
    m = re.search(r"(\d\.\d{1,2})\s*(?:→|->|⇒)\s*\**?(\d\.\d{1,2})", line)
    if m and 1 <= float(m.group(2)) <= 5:
        return _r2(float(m.group(2)))
    # ⑥ ★★.50（3.50） / ★★★.38 (3.38)
    m = re.search(r"★+[^\d\n]{0,4}\d?\.?\d*\s*[（(](\d\.\d{1,2})[）)]", line)
    if m and 1 <= float(m.group(1)) <= 5:
        return _r2(float(m.group(1)))
    # ⑦ 等权平均 3.0625
    m = re.search(r"等权(?:平均|综合)?\s*\**(\d\.\d{1,3})\**", line)
    if m and 1 <= float(m.group(1)) <= 5:
        return _r2(float(m.group(1)))
    # ⑧ 表格：先按「变化列」反推本轮分，再退回取最后一个 1–5 区间数值
    if "|" in line:
        v = _table_score(line)
        if v is not None:
            return v
    return None


def _table_cells(line):
    """返回 [(sign, value)]，sign ∈ {'','+','-'}；只收单元格开头的数值。"""
    out = []
    for cell in line.split("|"):
        c = re.sub(r"[*★\s]", "", cell)
        if not c:
            continue
        m = re.match(r"([+\-−↓↑]?)(\d+\.\d{1,2})", c)
        if m:
            sg = m.group(1)
            sg = ("-" if sg in "-−↓" else "+") if sg else ""
            out.append((sg, float(m.group(2))))
    return out


def _table_score(line):
    cells = _table_cells(line)
    scores = [(i, v) for i, (sg, v) in enumerate(cells) if sg != "-" and 1 <= v <= 5]
    deltas = [(i, (-1 if sg == "-" else 1) * v) for i, (sg, v) in enumerate(cells)
              if sg in "+-" and abs(v) <= 1.5]
    # 变化列自检：|a − b| == delta  → 谁是「本轮」
    for di, d in deltas:
        for ia in range(len(cells)):
            for ib in range(ia + 1, len(cells)):
                a, b = cells[ia][1], cells[ib][1]
                if a == b or not (1 <= a <= 5 and 1 <= b <= 5):
                    continue
                if abs((b - a) - d) < 0.005:
                    return _r2(b)
                if abs((a - b) - d) < 0.005:
                    return _r2(a)
    if scores:
        return _r2(scores[-1][1])
    return None


def extract_score(path):
    """从主报告正文提取综合分（5 分制，两位小数，四舍五入）。失败返回 None。"""
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
    except OSError:
        return None
    lines = text.splitlines()
    label = re.compile(r"^\|\s*[*\s!]*(综合|等权平均|等权综合|加权)", re.I)
    strong = re.compile(r"综合\s*(评分|分|得分|评级|=\s*\d)|综合[（(]|综合[^\n]{0,4}\|\s*\*?\*?\d")

    # pass 1：表头带「综合」标签的行
    for line in lines:
        if "|" in line and label.search(line) and any(k in line for k in _KW):
            v = _line_rules(line)
            if v is not None:
                return v
    # pass 2：任意含「综合」的行（强标签/正文/标题都算，_line_rules 自带格式约束）
    for line in lines:
        if "综合" in line:
            v = _line_rules(line)
            if v is not None:
                return v
    # pass 3：含「等权 / 四大师」的行
    for line in lines:
        if any(k in line for k in ("等权", "四大师")):
            v = _line_rules(line)
            if v is not None:
                return v
    # pass 4：兜底 —— 四位大师各一行 X/5 → 取均值
    sc = []
    for mk in _MASTERS:
        for line in lines:
            if mk in line and "|" in line:
                m = re.search(r"(\d(?:\.\d{1,2})?)\s*/\s*5", line)
                if m:
                    sc.append(float(m.group(1)))
                    break
    if len(sc) == 4:
        return _r2(sum(sc) / 4)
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
            name = LABEL_OVERRIDES.get((comp, sub)) or (comp + (f"（{suffix}）" if suffix else ""))
            has_md = any(f.endswith(".md") for f in os.listdir(sdir))
            inner = sorted(
                d for d in os.listdir(sdir) if os.path.isdir(os.path.join(sdir, d))
            )
            if has_md or not inner:
                disp, path = pick_link(sdir, f"{comp}/{sub}")
                d = parse_date(os.path.join(REPORTS, path), fallback=None)
                s = extract_score(os.path.join(REPORTS, path))
                out.append((d or time_label, name, s, disp, path))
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
                    s = extract_score(os.path.join(REPORTS, path))
                    out.append((t, nm, s, disp, path))
    # 时间倒序；同月内公司名正序（两段稳定排序）
    out.sort(key=lambda r: r[1])
    out.sort(key=lambda r: r[0], reverse=True)
    return out


def build(rs):
    today = datetime.date.today().isoformat()
    lines = [
        "# 公司研究索引（按时间倒序）",
        "",
        "> **维护纪律（每轮必做，与报告同轮 commit/push）**：每完成一轮新的公司分析（落盘 `reports/{公司}/{YYYYMM}/` 报告后），"
        "必须 `python3 tools/build_company_index.py` 重建本表 —— 时间 | 公司 | 综合分 | 链接；"
        "**漏更新 = 该轮未入库**，与漏 push 同级。",
        "> 时间 = 该轮**分析日期**（`YYYY-MM-DD`，取自报告正文的「分析日期」，缺则回退目录名/git 首次入库日）；"
        "综合分 = 四大师等权平均（5 分制，两位小数；`/10` `/4` 已折算，无分留空）；链接 = 该轮主报告（综合裁决/综合报告）。",
        "> 覆盖范围：2026-07 起的公司优先归档形态；2026-06 及更早的旧形态只读留档见 `reports/202606/`，不在本表。",
        "> 本表由 `tools/build_company_index.py` 从目录树生成，可幂等重跑（新增报告后重跑即可自动补行）。",
        f"> 最后更新：{today}　共 {len(rs)} 条",
        "",
        "| 时间 | 公司 | 综合分 | 链接 |",
        "|---|---|---:|---|",
    ]
    for t, name, s, disp, path in rs:
        sc = f"{s:.2f}" if s is not None else "—"
        lines.append(f"| {t} | {name} | {sc} | [{disp}]({esc(path)}) |")
    lines.append("")
    return "\n".join(lines)


def main():
    rs = rows()
    text = build(rs)
    miss = [r[1] for r in rs if r[2] is None]
    if "--dry-run" in sys.argv:
        print(f"rows={len(rs)} missing_score={len(miss)} {miss}")
        for r in rs[:15]:
            print(r)
        print("...")
        for r in rs[-5:]:
            print(r)
        return
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"written {OUT} rows={len(rs)} missing_score={len(miss)} {miss}")


if __name__ == "__main__":
    main()
