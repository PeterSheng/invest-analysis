#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
四大师报告发布前算术复核器（机械检查，替代手算）

用途
----
1) 扫描报告目录/文件里所有 "(a + b + c + d) / N = X" 型算式（四维均值、概率加权、
   DCF 权重等），逐条复算并给出 PASS/FAIL。
2) --median 模式：复算同业中位数/均值（P/B、PE、ROE 等），防止手算中位数出错。

为什么需要它
------------
2026-12 LEN 轮连续踩到：四维均值 (2.50+2.00+3.25+2.50)/4 实为 2.5625 却报 3.06；
同业 P/B 中位数手填 1.36x（实际 1.23x）、PE 中位 12.6x（实际 11.61x），
连带"折价 49%/结构折价 37%"两处结论全错。派生数字比原始数字更易错，且没人复算。

用法
----
    python score_arithmetic_check.py reports/{公司}/{YYYYMM}/
    python score_arithmetic_check.py *.md --tol 0.011
    python score_arithmetic_check.py --median "1.53,1.61,3.74,1.36,0.63,1.06,0.71,1.10"
    python score_arithmetic_check.py --mean "3.85,12.12,13.86,28.30,13.40,5.91,14.75,11.11"

退出码：0 = 全部通过；1 = 有 FAIL；2 = 输入无效。
"""
import argparse
import glob
import os
import re
import statistics
import sys

# 支持半角/全角括号、除号、加号；只匹配"纯数字求和 / N = X"的算式
EXPR = re.compile(
    r"[\(（]\s*([\d\.\s\+＋]+?)\s*[\)）]\s*[/／]\s*(\d+)\s*=\s*([\d\.]+)\s*[%％]?"
)


def parse_args():
    ap = argparse.ArgumentParser(description="四大师报告算术复核器")
    ap.add_argument("paths", nargs="*", help="报告文件或目录（目录会递归抓 *.md）")
    ap.add_argument("--tol", type=float, default=0.011, help="容差，默认 0.011（两位小数口径）")
    ap.add_argument("--median", help="逗号分隔的数字，输出中位数（用于同业倍数）")
    ap.add_argument("--mean", help="逗号分隔的数字，输出算术平均")
    return ap.parse_args()


def nums(text):
    return [float(x) for x in re.split(r"[,，\s]+", text.strip()) if x.strip()]


def check_files(paths, tol):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files.extend(sorted(glob.glob(os.path.join(p, "**", "*.md"), recursive=True)))
        elif os.path.isfile(p):
            files.append(p)
    if not files:
        print("✗ 没有可检查的 .md 文件：%s" % paths)
        return 2

    fails, total = 0, 0
    for f in files:
        try:
            text = open(f, encoding="utf-8", errors="ignore").read()
        except OSError as e:
            print("✗ 读取失败 %s: %s" % (f, e))
            fails += 1
            continue
        hits = EXPR.findall(text)
        if not hits:
            continue
        for inner, n, stated in hits:
            parts = [float(x) for x in re.split(r"[+＋]", inner) if x.strip()]
            n = int(n)
            if len(parts) != n:
                # 形如 (1,939/0.10 − 4,975)/237.9 不是求和式，跳过
                continue
            calc = sum(parts) / n
            total += 1
            ok = abs(calc - float(stated)) <= tol
            mark = "PASS" if ok else "FAIL"
            if not ok:
                fails += 1
            print(
                "[%s] %s | (%s)/%d = %.4f，文中写 %s"
                % (mark, os.path.basename(f), " + ".join("%.2f" % x for x in parts), n, calc, stated)
            )
    print("\n检查算式 %d 条，FAIL %d 条" % (total, fails))
    return 0 if fails == 0 and total > 0 else (1 if fails else 0)


def main():
    args = parse_args()
    if args.median or args.mean:
        try:
            data = nums(args.median or args.mean)
        except ValueError:
            print("✗ 数字解析失败")
            return 2
        if not data:
            print("✗ 输入为空")
            return 2
        s = sorted(data)
        print("n=%d  sorted=%s" % (len(s), s))
        print("min=%.3f  max=%.3f" % (s[0], s[-1]))
        if len(s) % 2:
            med = s[len(s) // 2]
            print("中位数 = %.3f（奇数位，第 %d 位）" % (med, len(s) // 2 + 1))
        else:
            med = (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2
            print("中位数 = %.3f（偶数位，中间两值 %.3f + %.3f）" % (med, s[len(s) // 2 - 1], s[len(s) // 2]))
        print("均值   = %.3f" % statistics.mean(s))
        return 0

    if not args.paths:
        print("用法见文件头 docstring；示例：python score_arithmetic_check.py reports/Lennar/202612/")
        return 2
    return check_files(args.paths, args.tol)


if __name__ == "__main__":
    sys.exit(main())
