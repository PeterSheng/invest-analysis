#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""四大师估值计算器（DCF 情景 + 敏感性矩阵 + 反推隐含增长 + 资产加回 PE 法）

单位约定（全脚本统一）：
  - 金额：本币「亿」（人民币亿）
  - 股数：百万股
  - 价格：每股，目标币种（港股填 HKD，美股填 USD）
  - fx：1 目标币种 = fx 本币。HKD→CNY 取 0.912，USD→CNY 取 6.78（用时更新）

示例（携程 202612）：
  python3 valuation_calc.py --fcf 140 --shares 618.38 --price 341 --fx 0.912 \
    --net-cash 490 --lt-inv 489 --haircut 0.7 --sbc 25 \
    --scen "压力:100:0:25" "悲观:120:0.03:40" "基准:140:0.06:30" "乐观:160:0.09:5" \
    --op-ni "温和:133:13:30" "中等:125:12.5:45" "严厉:112:10.5:25"

口径提醒：
  1) PE 法必须"经营净利×PE + 净现金 + 长期投资(折价)"，不要用总净利×PE（现金富裕标的会系统性低估）。
  2) DCF 主口径应扣 SBC（脚本同时输出未扣/已扣两行）。
  3) 反推隐含 g 用核心 EV（已剥离净现金与长期投资）。
"""
import argparse


def dcf_ev(fcf0, g1, tg, wacc, years=5):
    f = fcf0
    pv = 0.0
    for t in range(1, years + 1):
        f *= (1 + g1)
        pv += f / (1 + wacc) ** t
    tv = f * (1 + tg) / (wacc - tg)
    return pv + tv / (1 + wacc) ** years


def per_share(equity, shares, fx):
    return equity * 100.0 / shares / fx


def parse_scen(items):
    out = []
    for s in items or []:
        name, fcf, g, w = s.split(":")
        out.append((name, float(fcf), float(g), float(w)))
    return out


def parse_pe(items):
    out = []
    for s in items or []:
        name, ni, pe, w = s.split(":")
        out.append((name, float(ni), float(pe), float(w)))
    return out


def wavg(rows):
    tot = sum(w for *_, w in rows)
    if tot <= 0:
        return 0.0
    return sum(v * w for *_, v, w in rows) / tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcf", type=float, required=True, help="基准情景 FCF0（亿）")
    ap.add_argument("--shares", type=float, required=True, help="股本（百万股）")
    ap.add_argument("--price", type=float, required=True, help="现价（目标币种/股）")
    ap.add_argument("--fx", type=float, default=1.0, help="1 目标币种 = fx 本币")
    ap.add_argument("--net-cash", type=float, default=0.0, help="净现金（亿）")
    ap.add_argument("--lt-inv", type=float, default=0.0, help="长期投资账面（亿）")
    ap.add_argument("--haircut", type=float, default=0.7, help="长投折算比例，默认 0.7")
    ap.add_argument("--sbc", type=float, default=0.0, help="年化 SBC（亿）")
    ap.add_argument("--wacc", type=float, default=0.10)
    ap.add_argument("--tg", type=float, default=0.03)
    ap.add_argument("--scen", nargs="+", help='情景 "名称:FCF0:g1:权重"')
    ap.add_argument("--op-ni", nargs="+", help='相对法 "名称:经营净利:PE:权重"')
    ap.add_argument("--sens-g", type=float, nargs="+", default=[0.03, 0.05, 0.07])
    ap.add_argument("--sens-w", type=float, nargs="+", default=[0.095, 0.10, 0.105])
    a = ap.parse_args()

    addon = a.net_cash + a.lt_inv * a.haircut
    mcap = a.price * a.fx * a.shares / 100.0

    print(f"\n市值 {mcap:,.0f} 亿 | 非经营资产 {addon:,.0f} 亿"
          f"（净现金 {a.net_cash:,.0f} + 长投*{a.haircut:.0%} {a.lt_inv * a.haircut:,.0f}）")

    scens = parse_scen(a.scen)
    if scens:
        print("\n=== DCF 情景（WACC %.2f%%, tg %.2f%%）===" % (a.wacc * 100, a.tg * 100))
        print(f"{'情景':<6}{'FCF0':>8}{'g1':>8}{'EV':>10}{'权益':>10}{'每股':>10}{'空间':>9}")
        vals, raw = [], []
        for name, f0, g, w in scens:
            ev = dcf_ev(f0, g, a.tg, a.wacc)
            eq = ev + addon
            ps = per_share(eq, a.shares, a.fx)
            vals.append((name, f0, g, w, ev, eq, ps))
            raw.append((name, f0, g, w, ps))
            print(f"{name:<6}{f0:>8.0f}{g:>8.0%}{ev:>10,.0f}{eq:>10,.0f}{ps:>10,.1f}{ps / a.price - 1:>9.1%}")
        wps = wavg(raw)
        print(f"{'加权':<6}{'':>8}{'':>8}{'':>10}{'':>10}{wps:>10,.1f}{wps / a.price - 1:>9.1%}")

        if a.sbc > 0:
            adj = [(n, f0 - a.sbc, g, w, per_share(dcf_ev(f0 - a.sbc, g, a.tg, a.wacc) + addon, a.shares, a.fx))
                   for n, f0, g, w, _, _, _ in vals]
            wps_adj = wavg(adj)
            print(f"\n扣 SBC({a.sbc:.0f} 亿) 后：")
            for n, _, _, _, ps in adj:
                print(f"  {n:<6} {ps:>10,.1f}")
            print(f"  {'加权':<6} {wps_adj:>10,.1f}  ({wps_adj / a.price - 1:+.1%})")

    if a.op_ni:
        print("\n=== 相对法（经营净利*PE + 非经营资产）===")
        print(f"{'情景':<6}{'经营净利':>10}{'PE':>7}{'权益':>10}{'每股':>10}{'空间':>9}")
        rows = []
        for name, ni, pe, w in parse_pe(a.op_ni):
            eq = ni * pe + addon
            ps = per_share(eq, a.shares, a.fx)
            rows.append((name, ni, pe, w, ps))
            print(f"{name:<6}{ni:>10.0f}{pe:>7.1f}{eq:>10,.0f}{ps:>10,.1f}{ps / a.price - 1:>9.1%}")
        wps = wavg(rows)
        print(f"{'加权':<6}{'':>10}{'':>7}{'':>10}{wps:>10,.1f}{wps / a.price - 1:>9.1%}")

    print("\n=== 反推：市场隐含了什么 ===")
    ev = mcap - a.net_cash
    core_ev = ev - a.lt_inv * a.haircut
    for label, e in (("EV(市值-净现金)", ev), ("核心EV(再剥长投)", core_ev)):
        if e <= 0:
            continue
        mult = e / a.fcf
        g = a.wacc - a.fcf / e
        print(f"{label:<16} {e:>9,.0f} 亿 | EV/FCF {mult:>5.1f}x | 隐含永续 g {g:>+7.2%}")

    print("\n=== 敏感性矩阵（每股，FCF0=%.0f 亿，tg=%.1f%%）===" % (a.fcf, a.tg * 100))
    head = "g1 \\ WACC".ljust(12) + "".join(f"{w:>9.1%}" for w in a.sens_w)
    print(head)
    for g in a.sens_g:
        line = f"{g:>8.1%}".ljust(12)
        for w in a.sens_w:
            line += f"{per_share(dcf_ev(a.fcf, g, a.tg, w) + addon, a.shares, a.fx):>9.1f}"
        print(line)
    print()


if __name__ == "__main__":
    main()
