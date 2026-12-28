# 财险 / 再保险（P&C）标的口径与估值（Kinsale 202612 校准）

> 适用：美股/港股财险、专业险、再保险（KNSL、RLI、中国财险、伯克希尔保险段等）。
> 与银行/数字银行不同：P&C 用**统一 WACC 10% / tg 3% + 承保质量 + PB/ROE**，不套 Ke build-up 例外。

## 1. 承保质量：CR 必须拆「准备金释放」

- `CR = loss ratio + expense ratio`（含 LAE）。但报表 CR 常被**上年度准备金释放（prior-year development / reserve releases）**美化。
- 求「基础 CR」= 报表 CR + 当年释放点数（release / net earned premium 计）。连续多年释放 = ①盈利质量折扣，②未来可释放空间递减，③周期转向时反向补提风险。
- 校准（Kinsale 2026）：报表 CR 76.1%，含 FY25 释放 3.9 pts、9M26 推算 4.5–5 pts，且 2026 巨灾仅 0.6 pts（低巨灾年）→ **基础 CR≈80–81%**，与报表值差 ~5 pts，足以吞掉一半承保利润。
- 判据：若基础 CR 在 80%+ 而市场按 76% 的稀缺性给估值，安全边际是虚的。

## 2. 增长：GWP 是周期温度计

- GWP（gross written premium）连续 2–3 季负增长 = 费率 softening 周期确认，比管理层措辞可靠。
- 一致预期 EPS 通常滞后 GWP 1–2 季下修；GWP 转负时不可用「当年 EPS 仍增长」作为安全边际。
- 校准：Kinsale GWP Q1 −0.5% / Q2 −5.0% / Q3 −4.8%；2027 一致预期 EPS 已 −4.3%，仍可能再降。

## 3. 浮存金与费用率（护城河量化）

- 浮存金成本 `float cost = 承保盈亏 / 平均浮存金`；负成本浮存金（承保盈利）= 真护城河，等效于「别人付钱让你用钱」。
- 费用率（G&A / net earned premium）横向对标同业：结构性低成本（Kinsale 21.6% vs 行业 30%+）是份额来源，需验证其可持续性（技术投入/再保结构/理赔外包）。

## 4. 资本与回购口径

- 净承保杠杆 = 净保费 / 权益（premiums-to-surplus）；>1.0 意味着增长需外部资本，会稀释 ROE 或触发增发。
- **回购价高于 BVPS 时，回购只提升 EPS，不增厚 BVPS**——不要用 EPS 增速掩盖 BVPS 停滞。校准：Kinsale 2026 BVPS 全年仅 +0.7%（$312.5M 回购价 > 账面价）。

## 5. 估值：PB/ROE 才是主锚

- 合理 PB ≈ `1 + (ROE − Ke)/(Ke − g)`（Gordon 一致性式）。Kinsale ROE 26.7%、Ke 10%、g 3% → 合理 PB≈3.0x，市场 4.76x。
- 反向校验：由现价 PB 反推所需永续 BVPS 增速。4.76x @ ROE 26.7%、Ke 10% → 需 g≈6.3%（高于名义 GDP，偏乐观）。
- 双列口径：`PE vs 同业中位` + `PE/ROE`（纵向便宜/贵）+ `PB/ROE`（真溢价所在）。
  校准：Kinsale PE 17.7x vs 中位 12.4x（溢价 43%），但 PE/ROE 持平；**PB/ROE 贵 70%+** → 溢价来自 ROE 而非倍数，估值容错低。
- DCF：用 EPS / owner earnings，悲观-基准-乐观三情景 + 敏感性矩阵 + 隐含增速反推，与本项目统一口径一致。

## 6. 数据源

- 财报：SEC 8-K（10-Q/10-K）原文；关键科目——net earned premium、losses & LAE、ceded premium、DAC、unearned premium reserve、loss reserves、AOCI（债券浮亏影响 BVPS 与 ROE）。
- 行情/统计：stockanalysis.com（overview / financials / statistics 四页）、腾讯行情 `us` 前缀收盘价（当日必取）。
- 预期：Zacks / 公司指引；**指引与 GWP 实际值矛盾时以 GWP 实际值优先**。

## 7. Kinsale 202612 实测（校准样本，勿直接复用结论）

- 现价 $406.17（12-18 收盘）；四维 3.19（段 3.50 / 巴 3.00 / 芒 2.75 / 李 3.50）；旧档 202607 为 3.81。
- DCF 悲观 251.1（25%）/ 基准 360.8（50%）/ 乐观 518.8（25%）→ 加权 372.9；零增长锚 220.6。
- 隐含 10 年 EPS 增速 6.0%；EY 5.43% vs 10Y 4.1%；击球区 $255–275（≈3.0x PB / 12–13x 2027E），观察仓 $300–330（≤1/3）。
- 核心风险排序：①基础 CR 回归 80%+；②GWP 负增长延续；③PB 4.76x 无安全边际。
