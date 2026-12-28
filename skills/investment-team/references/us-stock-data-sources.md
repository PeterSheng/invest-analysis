# 美股数据源实测清单（2026-08 Netflix/NFLX 实战验证）

> 美股财务数据**首选直接抓 stockanalysis.com**（urllib 即可，无需 web_extract/browser）。
> 之前"美股财务靠 web_search 拼新闻"是低效路径——本文件给出完整配方。

## 1. 首选：stockanalysis.com 直接抓取

URL 模式（ticker 小写）：

| 页面 | URL |
|------|-----|
| 利润表 | `https://stockanalysis.com/stocks/{ticker}/financials/` |
| 资产负债表 | `https://stockanalysis.com/stocks/{ticker}/financials/balance-sheet/` |
| 现金流量表 | `https://stockanalysis.com/stocks/{ticker}/financials/cash-flow-statement/` |
| 比率 | `https://stockanalysis.com/stocks/{ticker}/financials/ratios/` |
| **概览页（行情快照）** | `https://stockanalysis.com/stocks/{ticker}/` —— 52周高低 / Beta / 分析师评级与目标价 / 下次财报日 / 员工数 / 行业 / 交易所 |
| **季度页（周期拐点检测）** | 上述任一 URL 加 `?p=quarterly`（如 `.../financials/?p=quarterly`）——返回**逐季序列（最新在前）+ 各季 YoY 增速**，是判断周期位置/拐点的一手来源（POOL 实战：2023Q1 -14.6% → 2026Q2 +2.2%，三年下行后首次连续正增长只能从季度页确认，年度页和 web_search 都拿不到） |

**季度页实测要点（POOL 2026-08 验证）**：
- income / cash-flow / ratios 三页加 `?p=quarterly` 正常解析；**balance-sheet 季度页解析为空**——季度资产负债表不可用，用年度页替代
- 季度页列顺序 = 最新季在前（如 2026Q2 | 2026Q1 | 2025Q4 | ...），无需再猜列序
- 单季 EPS YoY 增速列在 `EPS Growth` 行；单季毛利率/净利率/营业利润率同行给出——**判断"收入企稳但利润未确认拐点"（POOL 2026H1：收入 +2.2%/+6.2% 但净利仍 -2.7%）全靠这一页**

实测要点（NFLX 2026-08 验证）：
- `urllib.request` + 浏览器 UA 头即返回 200，无需 cookie/JS
- **列结构**：`TTM | FY2025 | FY2024 | FY2023 | FY2022 | FY2021`（TTM = 最近季度末，如 Jun '26）
- **单位**：$M（百万美元）
- **列序确认法**：建模前先用已知历史值核对列序（LULU：最旧列营收 $6,257M = FY2021 真实值；ADBE：$15,785M = FY2021）——确认 TTM 在最左、年份从新到旧，防止 FY 标签错位导致整套建模全错。零售股财年以"结束所在日历月"命名（LULU FY2025 = 2026-02-01 止）
- **年度净利跳增必查季度**：年度净利同比 >20% 时，把季度页净利按财年求和验证（ADBE FY2025 +28% 之谜：Q1'24 净利仅 $620M = Figma 终止相关税项低基数 → FY2024 被压低，FY2025 是低基数修复而非经营突变）。季度页同时暴露被年度平滑掉的单季崩塌（LULU Q1'26 净利 -38%、毛利率 -4.2pct、营业利润率 -7.3pct——仅看年度页会漏掉拐点）
- **概览页提取配方**：`https://stockanalysis.com/stocks/{ticker}/` 去 script/style 后正则搜 "52-Week Range" 附近 120 字符，一次拿全行情快照（52周高低/Beta/分析师评级与目标价/下次财报日/员工数），写报告头部所需全在这
- **解析**：正则 `<table>` → `<tr>` → 每行 = `指标名 + 值数组`；跳过表头行（含 "Fiscal Year"/"Period Ending" 的行）；cell 内指标名与增速可能同格（如 `Revenue    Revenue Growth`），取第一个
- **ratios 页一次拿全估值口径**：Market Cap、Last Close Price、PE、Forward PE、PEG、PB、PS、P/FCF、FCF Yield、ROE、ROA、ROIC、D/E、Net Debt、Buyback Yield、资产周转率——比手动算省一半时间
- 分部营收也在利润表页（如 Netflix 的 UCAN/EMEA/LATAM/APAC 分列）

抓取模板：

```python
import urllib.request, re, html as htmllib
def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36"})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", errors="ignore")

def parse_tables(html_text):
    tables = re.findall(r'<table.*?</table>', html_text, re.S)
    result = {}
    for t in tables:
        rows = re.findall(r'<tr.*?</tr>', t, re.S)
        header = None
        for r in rows:
            cells = re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.S)
            cells = [htmllib.unescape(re.sub(r'<[^>]+>', '', c)).strip() for c in cells]
            if not cells: continue
            if any('Fiscal Year' in c or 'Period Ending' in c for c in cells):
                header = cells; continue
            if header and len(cells) >= len(header) - 1:
                result[cells[0]] = cells[1:len(header)]
    return result
```

**交叉验证配方**：
- Last Close Price（ratios 页）↔ 腾讯 API `us{ticker}` 字段[3]（⚠ 时区：北京时间晚上 = 美东未开盘，取上一交易日收盘；⚠ 响应为 **GBK 编码**：`resp.read().decode('gbk')`，按 UTF-8 解码会乱码——PFE 2026-10 实战）
- Market Cap（ratios 页，$M）↔ 腾讯 API 字段[45]（亿 USD）
- ⚠ 腾讯美股字段[46] **不是 PB**（2026-08 LULU/ADBE 实测返回公司名）——PB 一律以 ratios 页为准；字段[45] 市值（亿 USD）实测可靠（LULU $13.1B / ADBE $108.2B 与 ratios 页一致）
- PE = 价格 ÷ TTM EPS ↔ ratios 页 PE ↔ 腾讯字段[39]，三处一致才采信
- 市值 ÷ 价格 = 股本（NFLX：$325.8B ÷ $78.24 ≈ 41.6 亿股，与回购史吻合）

## 2. 美股特有陷阱（Netflix 实战）

| 陷阱 | 处理 |
|------|------|
| **自定义 DCF 模型的 $M/$B 单位因子** | `dupont_analysis.py` 模板里 `iv = eq × 1000 / shares` 只适用于 **$B 单位**输入（$B→$M 转换）。**直接从 stockanalysis 拿 $M 数据建自定义模型时，equity 也是 $M，`iv = eq / shares_m`（百万/百万 = 美元/股），多乘 1000 会让 IV 虚高 1000 倍**（POOL 实战：$159,269 vs 正确 $159；**镁光 2026-10 三犯**——周期股 DCF 的 FCF 起点常以 $B 口径取得、股本为 $M，混用即错 1000 倍，IV 自检不可跳过）。同理 OCF/股 = `ocf_m / shares_m`，不是 ×1000。跑完先做合理性检查：IV 应与股价同量级 |
| **ROE 均值回归公式的单位一致性** | `pb_norm = roe_norm / roe_now × pb_now` 中两数必须**同口径**（都用百分数，如 25/31.25）。混用小数（0.25）和百分数（31.25）会让 PB 收缩到 0.04x 的荒谬值（POOL 实战：算出股价 $2，修正后 $150 才合理） |
| **拆股口径** | NFLX 2025-10 做过 1:10 拆股，所有历史 EPS/价格须确认是否拆股后口径。快速判断：52 周高低价与现价是否同量级（拆股前 $900+ → 拆股后 $90） |
| **一次性收益污染** | Netflix 2026 WBD 竞购战退出后获 Paramount $28 亿分手费，或计入 2026 净利 → TTM 净利 $13.65B 可能含 $2.8B 水分 → 表面 PE 24.6x vs 核心 PE ~30x。**必须做"剔除一次性收益"敏感性**，用核心口径做估值锚 |
| **内容资产计入无形资产** | Netflix 内容资产 $33.8B 为最大资产项 → 有形净资产为负（-$3.7B）、资产周转率偏高（0.83，轻资产公司本应 ~0.5）。DuPont 解读必须说明该结构，并用 ROIC（34.7%）交叉验证 ROE 真实性 |
| **订阅数估算** | 服务类公司若财报不强调订阅数（Netflix 2025 起以收入/engagement 为核心 KPI），用 ARPU 反推：`平均订阅 = TTM 营收 ÷ (ARPU × 12)`。Netflix ARPU ~$12-12.5/月 → ~3.3-3.4 亿。报告中标注"估" |
| **⚠️ 四页数据单位是 $M，不是 $B** | stockanalysis.com 全部单位 $M。dupont_analysis.py 模板硬编码 $B 转换（`eq*1000/shares`）。**$M 口径下：`IV = eq / shares_m`、`OCF/股 = ocf / shares_m`**。POOL 实战（2026-08）：误用 `*1000` → IV=$159,269、OCF/EPS=540x。跑完自检三件套：IV 与股价同量级、资产周转率 0.5-1.5、OCF/EPS 0.5-2.5x |
| **分销商库存周期（POOL 类）** | 批发分销商 OCF/NI 随库存周期大幅摆动（POOL：0.49x→1.71x→0.90x——补库时低、去库存时高），**单年 OCF/NI 不可信，看 5 年均值**（POOL ~1.06x 健康）。DCF base FCF 用归一化均值（POOL $450M = 5 年均值 $491M 打 92 折），不能用 TTM 谷底值（$301M，会低估）也不能用收缩释放峰值（$828M，会高估） |
| **非美列报公司：四页数据单位是财报货币（HK$M 等），不是 USD** | **FUTU 2026-08 实战**：富途纳斯达克上市但以港元列报，四页单位全部 HK$M（TTM 净利 11,116 = HK$111.2亿 = $14.3亿，不是 $111亿）。检测链（遇到"净利巨大 + PE 对不上"必做）：① `NI ÷ EPS = 股本`（11,116/78.65 = 141.3M = ADS 数，与市值÷价格反推 1.4 亿一致）→ 每股数据是"每股 ADS × 财报货币"；② `价格 ÷ PE(TTM) = 隐含 EPS`（115.81/11.55 = $10.03 ≈ HK$78.65/7.8）→ 汇率换算吻合即确认货币；③ **用已知真实值锚定**（FY2024 NI HK$5,443M ÷ 7.8 = $698M = 富途 2024 实际净利 $698M ✓）。确认后全模型统一按该货币跑，报告标注换算汇率 |
| **同链第二个实例：RMB M（FINV 2026-08 实战）** | 信也科技纽交所上市但以**人民币**列报（营收 TTM ¥131.6亿，非 $131.6亿）。检测链同上：`NI ÷ EPS = 股本`（2,383/9.05 = 263M ≈ 当时 ADS 数 253M ✓）；**汇率从公司新闻稿的 US$ 换算反推**（RMB金额÷US$金额，FINV Q2'26 新闻稿 3,259.4/480.4 = 6.78）——**不要凭记忆写死汇率**（2026-06 实际 USDCNY≈6.78，非常见的 7.14）。**收入口径变化陷阱**：监管新规驱动重新分类时，最新新闻稿"净收入"会把历史季重述（FINV Q2'25 从 ¥3,578M 重述至 ¥2,781.3M，-22%）——对比历史必须标注口径，五年序列用 stockanalysis 一致口径 |
| **ADS 比例验证（1 ADS = 8 普通股）** | FUTU：腾讯行情含 "1:8" 字段；电话会纪要 INDUSTRY GLOSSARY 明确 "ADS: representing eight Class A ordinary shares"。验证配方：`NI ÷ EPS = ADS 数` 必须与 `市值 ÷ 价格` 一致。**EPS 永远用 ADS 口径（NI ÷ ADS 数）**，勿混用普通股口径——stockanalysis 的每股数据（EPS/BVPS/股息）都是 ADS 口径，与 ADS 价格直接匹配 |
| **季度页单季净利率骤变 = 事件触发器** | FUTU：Q1'26 净利率骤降至 15.6%（相邻季度 50-56%）→ 顺藤摸瓜发现 CSRC RMB 18.5亿罚款（2026-05-22 宣布）。年度页会把单季异常平滑掉，季度页（`?p=quarterly`）的 Net Income 行 + Profit Margin 行是监管/一次性事件的第一线索。季度净利异常 → 必查当季新闻（罚款/诉讼/减值/一次性收益），再用"剔除非经常项"重算正常化 TTM |

## 2.5 微股本公司 / 保险公司抓取补充（WTM 白山保险 2026-09 实战）

- **腾讯美股市值字段对微股本（<3M 股）公司不可靠**：WTM 股本 2.36M 股、股价 $2,110，腾讯字段[45] 返回 $5.04B 而实际市值 $4.97B（stockanalysis）= 2110.51 × 2.36M——差 ~5%。**微股本高股价公司（WTM/BRK 类）一律用 `stockanalysis` 概览页的 Market Cap ÷ Shares Out 验证，PB 直接用 价格 ÷ BVPS 计算**（BVPS 从公司新闻稿拿，不要依赖 ratios 页）
- **stockanalysis 利润表对保险公司解析为空/行名变体**：保险公司无 "Revenue" 行——行名是分部名（WTM: "Ark/WM Outrigger - Ark"、"Kudu"、"HG Global"），`parse_tables` 正常返回但 key 是分部；总营收在 "Total" 行。季度页（`?p=quarterly`）逐季分部序列是业务动向雷达（分部并表/出表/出售完成都能看到）。解析为空时先打印全部 key，不要断定抓取失败
- **公司官网 IR 403 时抓 prnewswire**：investor.whitemountains.com 对 urllib 返回 403，但 `prnewswire.com/news-releases/...` 同稿可抓（UA 伪装即可）。新闻稿是金矿：CEO 评论（含换帅线索）、分部 CEO 原话（市场/费率判断）、回购股数+价格（资本配置纪律）、未部署资本

## 2.6 费用科目精确口径：SEC XBRL companyconcept API（2026-09 OTA 对比实战）

stockanalysis 四页**不提供费用科目**（营销/研发/销售费用）。要拿精确的「营销费用占营收」做同业对比，走 SEC XBRL：

```python
# 公司 CIK 九位补零；tag 名因公司而异，需试几个
for cik, name in [("0001324424","EXPE"), ("0001075531","BKNG")]:
    for tag in ["SellingAndMarketingExpense","MarketingExpense","SellingGeneralAndAdministrativeExpense"]:
        u = f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json"
        req = urllib.request.Request(u, headers={"User-Agent":"research contact@example.com"})  # UA 必填
        d = json.loads(urllib.request.urlopen(req, timeout=25).read())
```
实测：**BKNG 用 `MarketingExpense`**（FY25 $8,186M）、**EXPE 用 `SellingAndMarketingExpense`**（FY25 $7,349M）；tag 不存在时返回 404，静默跳过即可（用 try/except 遍历候选 tag）。同一 filing 会重复出现（10-K 次年带可比期），去重按 `end` 日期取最新。

**同业对比的正确口径**：不要直接比「营销/营收」（两家变现率不同会失真），改比 **营销费用 ÷ 总预订额（Gross Bookings）**——BKNG 4.4 美分 vs EXPE 6.1 美分，这才是获客效率的可比语言。

## 2.7 电话会原文 PDF：公司 IR 的 q4cdn 直链（2026-09 EXPE 实战）

比二手新闻摘要信息量大一个数量级，且可直接 urllib 抓取 + `pdftotext -layout`：
```
https://s202.q4cdn.com/{tenant_id}/files/doc_financials/{YYYY}/q{N}/{TICKER}-USQ_Transcript_{YYYY-MM-DD}.pdf
```
- EXPE 实例：`https://s202.q4cdn.com/757635260/files/doc_financials/2026/q2/EXPE-USQ_Transcript_2026-08-05.pdf`（~50K 字符，含完整经营指标 + 12 位分析师 Q&A）
- 找不到文件名时：先搜 `"{公司} Q{N} {年} earnings call transcript pdf"`，或从 IR 网站 doc_financials 目录模式推；**LSEG StreetEvents 编辑版**为常见来源
- 从原文里能拿到二手报道**永远不会有**的东西：分部 margin 驱动归因、成本削减是否 lapping、CFO 本人陈述（EXPE 案例："I've had an exciting first quarter as part of the Expedia Group team" → 直接暴露 **CFO 换人**，二手新闻只说"appointed new CFO"）、渠道口径（direct mix / AEO / organic 趋势）
- ⚠️ **CFO/CEO 换人信号**：对比相邻两季 transcript 的 CORPORATE PARTICIPANTS 名单，变化即治理事件（EXPE 两年三任 CFO 就是这样发现的）

### 2.8 数据中心重资产公司的 CapEx 双口径与股权重估一次性收益（MSFT 2026-09 实战）

**① 现金流页 CapEx ≠ 真实资本开支（融资租赁表外化）**：数据中心自建商（MSFT/AMZN/GOOGL/META 类）通过融资租赁把部分 capex 移出现金流口径——MSFT FY26 现金口径 CapEx **$116.0B**（stockanalysis 现金流页）vs 公司"全口径指引" **$175B**（含租赁）。两口径差 ~50%，混用让 FCF/NI 差一倍（现金口径 50% vs 全口径 ~15%）。硬规则：
- DCF 的 FCF 起点必须**声明口径**；公司指引"含租赁"时，两口径各给一行
- **OCF 翻倍而 FCF 原地踏步 = capex 吞噬信号**（MSFT FY22→26：OCF 89→183B、FCF 65→67B），比单看 FCF 绝对值信息量大
- ⚠️ **旧报告中标"估"的数字下一轮必须与实际披露核对**——MSFT 2026-08 旧报告写"FY26 FCF ~$20B、FCF/NI 15%、Q4 单季 FCF 转负"，实际 **$67.0B / 50% / Q4 +$19.6B**（旧版混淆租赁口径+季度误记+符号错，三连错都源于拿"全口径 capex 减现金口径 OCF"）

**② 季度净利增速 >> 营业利润增速 = 权益法/公允价值重估一次性收益**（FUTU 罚款案例的反向，收益方向）：MSFT FY26Q2 EPS +59.8% vs 经营利润仅 +21% → 2025-10-28 OpenAI 重组后 27% 股权（~$135B）重估确认 ~+$9B 一次性收益。处理：
- 建**"表面净利 vs 核心净利"双口径**（133.7 vs 124.7B），PE 双标（27.5x vs 29.4x），DCF 用核心口径起步
- stockanalysis ratios 页的 PE/FCF Yield/FCF Yield 全部用污染后 TTM 净利——同业对比前先声明该口径
- 检测触发器：单季 EPS YoY 与营收 YoY 差 >15pct、或单季净利率较相邻季跳升 >3pct → 回查当季权益法/其他收益行

**③ 同业对比循环抓取 + TTM PE 污染信号**：概览页循环（7 个 ticker 一次 urllib 循环 ~35s）拿全市值/PE/FwdPE/52周/营收增速。**TTM PE < FwdPE（成长公司不该出现）= TTM 净利被一次性收益抬高**（GOOGL TTM 17.5x vs Fwd 26.1x）——这类公司在同业表中用 FwdPE 或核心 PE 替代，并加脚注。

## 2.9 财年/TTM 口径陷阱 + 巨型收购后的建模口径（TDG/SNPS 2026-09-30 实战）

**① 财年止 10/11 月的公司：TTM 列 ≠ 当前财年**
- stockanalysis 10Y 页列头为 `TTM | FY2025 | FY2024...`。SNPS（FY 止 10-31）在 2026-09-30 分析时：TTM 止 Jul'26 = FY25Q4+FY26Q1-Q3，而"进行中的 FY2026"没有独立列；TDG（FY 止 9-30）的 TTM 恰好=刚结束的完整财年。**两者含义完全不同，数据包头部必须显式声明 TTM 构成**（如"TTM = FY25Q4+FY26Q1-Q3（止 2026-07-31）"），否则子报告/估值整体错位一年
- ratios 页第一列列头是 "Current"、期末日期为快照日（如 Sep '26）——含义同样是 TTM 快照，不是最新完整 FY
- **腾讯 us 前缀 52 周高低字段不可靠**（SNPS 实测：字段[47] 返回 5.72 垃圾值、[48] 才是 52 周高 539.48）——52 周区间一律以 stockanalysis 概览页 "52-Week Range" 为主源（再用 Markets Insider 等第二源交叉，SNPS 362.55/362.60 ✓）；价格[3]与市值[45]（亿 USD）仍可靠
- **季度现金流页可用**：`cash-flow-statement/?p=quarterly` 给单季 SBC/OCF/FCF/FCF margin + levered/unlevered FCF（balance-sheet 季度页仍为空）

**② 巨型收购并表后 GAAP 全面失真 → 数据包头部"口径总声明"前置**
- SNPS（Ansys $35B，2025-07 交割）：D&A 1,037（营收 11.0%）+ SBC 950（10.1%）把 GAAP 营业利润率砸到 11.0%、GAAP PE 73.6x——**GAAP PE/ROE/ROIC 全部仅存档**；声明唯一口径：估值主锚=调整前瞻 PE（FY26E 指引拼合 EPS），质量锚=OCF/NI（2.73，现金真实性强）+ 含商誉调整 ROIC（SNPS 6.8% < WACC 9% = "为增长付全价"的定量证据；vs TDG 15.6% > WACC = 并购真赚钱——同一指标讲出相反故事，必须双口径并列）
- 负权益公司（TDG 权益 -$9.7B）：ROE/PB 整条禁用，质量锚换 ROA + ROIC 双口径（含商誉 vs 有形对照）
- 通用格式：数据包第 0 节逐条列死（主锚/存档口径/禁用口径），四份子报告禁止另立口径——本季 TDG/SNPS 两轮子代理全部零口径漂移，靠的就是这一节

**③ 巨型收购次年的 DCF 起点规则**
- 收购当年 FCF 被整合成本+利息压低（SNPS FY25 FCF 1,349 vs TTM 2,748）→ **DCF 不从失真年份起步，用正常化 FY N+1 FCF**（指引外推：FY27 营收 × 正常 FCF margin）
- EV 法口径自洽：uFCF = levered FCF + 税后利息（SNPS：2,600 + ~430 ≈ 3,030），终值后 EV→股权 = EV - 净债务
- 四路交叉验证标配：概率加权 DCF（25/50/25）+ 现价隐含 g1（二分法反解）+ 零增长锚（FCF/CoE）+ EPS 路径法（FY27E EPS × 退出倍数贴回）——四数同向才下结论，冲突时写明分歧来源

## 2.10 52/53 周财年公司：指引与建模的双口径（DIS 2026-10 实战）

迪士尼 FY2026（止 2026-10-03）= **53 周财年**。零售/媒体公司每 5-6 年出现一次，是「增速换挡真伪」判断的隐形陷阱：

- **指引双口径必须并读**：DIS FY26E adj EPS $6.71-6.95 → 前瞻 PE 14.7x（含 53 周）/ 15.3x（剔）。额外一周对当年 EPS/营收的抬升约 2-4pp 量级——用含 53 周口径会系统性高估真实增速，直接决定「增速换挡还是继续加速」的结论方向
- **跨年比较（FY26 vs FY25）与 DCF g1 一律用剔除口径**；报告中两个倍数并列标注，与一次性项目剔除同属「口径总声明」第 0 节
- **下一财年反向受压**：FY27 的 YoY 落在 52 周对 53 周的高基数上，FY27 外推同样须声明口径（勿把 FY27 增速放缓误读为基本面恶化）
- **识别信号**：新闻稿/指引注明 "53-week year"、同一指引出现两个增速数字、财年止日期在 10 月初（DIS 止 10-03）且距上次 53 周年约 5-6 年
- 同类公司：零售（WMT/TGT/HD/LOW 等 1 月末止财年）与媒体（DIS 10 月止）均为 52/53 周制——**分析前先核对财年止日期**，stockanalysis 列头不标注 52/53 周差异

## 2.11 REIT 抓取与行情补充（EQIX 2026-10 实战）

- **季度页列序消歧配方**：季度页（`?p=quarterly`）的 Revenue Growth 行是逐季 YoY，**用每一列 ÷ 上年同季列验证列序**（EQIX：2646/2268=+16.67% ✓ → 首列=Q2'26 而非 Q3'26）。二手新闻的季度归属会错（financemagnates 把 Q1'26 报成 $2.44B，实际 $2.47B）——**增速行数学自洽优先于新闻稿转述**
- **52 周低点日期常拿不到**：history 页 HTML 表格行正则抓不到（EQIX 0 rows）、stooq CSV 返回 JS 挑战页、stockanalysis JSON API 403 → 退路：腾讯 52 周高低字段 + wallstreetzen/pandaforecast 等第三方快照，报告中**只写区间不写日期**（"52周区间 $709.79-1,118.60，较高点 -8.3%"），不要猜低点月份
- **⚠️ 个别站点会让整个脚本挂死**：hindenburgresearch.com 类站点 urllib 无响应时，300s script 超时会杀掉**全部已产生输出**。硬规则：`socket.setdefaulttimeout(12)` 全局兜底 + 每次只抓 1 个站点 + 增量 print（不要把多个 fetch 攒到最后一起打印）
- **AFFO 序列重建配方（REIT 专用）**：stockanalysis 四页无 AFFO → 用 Zacks/TradingView 财报快照拼：季值+增速反推上年同季（Q2'26 $11.78 +19% → Q2'25 $9.90），FY 值找 Q4 报道（"FY25 $38.33 +9.5%"），两条路径互验（FY26 指引中值隐含增速 vs 季度加总），对不上的年份标"估"
- **REIT 净杠杆双口径**：公司口径用**年化/run-rate** 调整后 EBITDA（EQIX 3.6x @Q3'25），自算 TTM 口径会给 ~4.0x——capex 高速爬坡期两口径差 0.4-0.5x，报告双列并注明基期

## 2.12 SEC 官方兜底：XBRL 年度序列 + 8-K EX-99.1 新闻稿（UNH 2026-10 实战）

**① stockanalysis 会中途 403，别死磕**：同一会话前半段 200、后半段 403（UA 伪装失效）。兜底走 SEC 官方 XBRL，且 FY 年度序列比聚合站更权威——UNH 实战借此纠正旧报告两处硬伤（FY25 净利实为 $12.06B 而非旧报告 ~$13.3B、OCF $19.7B 而非 ~$28B）：

```python
# CIK 九位补零（UNH=0000731766）；UA 必填（sec.gov 规则，带联系方式）
tags = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
        "NetIncomeLoss", "NetCashProvidedByUsedInOperatingActivities", "EarningsPerShareDiluted"]
for tag in tags:
    u = f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json"
    d = json.loads(urllib.request.urlopen(urllib.request.Request(
        u, headers={"User-Agent": "research contact@example.com"}), timeout=25).read())
    for e in d["units"]["USD"]:
        if e.get("form") == "10-K" and e.get("fp") == "FY" and (e.get("frame") or "").startswith("CY"):
            ...  # 每个日历年一条；NetIncomeLoss = 归母口径
```
- tag 404 静默跳过（§2.6 同款）；同 period 重复出现（10-K 次年带可比期）按 `end` 取最新
- **季度概念多数无 frame**（如 StockholdersEquity 季度值）→ 改按 `end` 日期过滤，勿依赖 frame
- **倍数计算的 $M/$B 混用陷阱（§2 单位陷阱的倍数版）**：报表值 $M、模型假设 $B 混用时倍数虚高 1000 倍（UNH：P/B 36.0x / EV/EBIT 148.6x → 统一 $M 后 3.60x / 16.5x）。倍数合理性自检：成熟公司 PB 1-5x、EV/EBIT 8-25x、FCF yield 3-10%

**② 8-K EX-99.1 新闻稿 = 指引演化/分部/会员表的一手来源**（替代"web_search 拼新闻"）：
```
data.sec.gov/submissions/CIK{cik}.json    # recent[] 取 form=='8-K' 且 date≈财报日
→ https://www.sec.gov/Archives/edgar/data/{cik}/{acc去横线}/index.json
→ 找 earningsrelease*.htm（EX-99.1）→ 去 HTML 标签 → 正则抓 outlook/指引表
```
UNH 实战：Q3'26 8-K（2026-10-13）一次拿全——单季营收 $112.7B / 调整后 EPS $4.69 / MCR 88.4% / 分部 EFO / 会员数 / 债务资本比 / **指引演化表（prior vs current 两列对照）**。硬规则：**"指引上调/下调"类断言必须引用新闻稿演化表，禁止新闻转述**。

## 2.13 全年价格史 API：/api/symbol/s/ 路径（镁光 MU 2026-10 实战）

§2.11 曾记录"stockanalysis JSON API 403"（EQIX，当时用的端点路径不同）——镁光实测**换对路径即可用**，这是美股价格史的可靠主源：

```python
u = f"https://stockanalysis.com/api/symbol/s/{ticker}/history?range=1Y&period=daily"
# 返回 252 行全量日线（date/open/close/volume），range 可换 5Y/10Y/max
```

- **HTML history 页只渲染最近 ~50 行**，正则抓表格会漏——完整周期史必须走 API
- stooq 返回 JS 挑战页、Yahoo 403（与 EQIX 经验一致）；该 API 覆盖缺口
- 用途：历史周期顶同构解剖学（取上轮顶点价）、52 周高低点、回撤幅度计算
- **52周高点定位与均线趋势判读（LAMR 2026-09 实战）**：日线史用于定位 52 周高点的**具体日期**、还原"何时见顶/近期是否跌破 50 日均线"（Lamar：50 日均线 $155 > 现价 $146.81 = 近两月走弱，而 200 日均线 $141.69 < 现价 = 一年维度仍上行），比只拿 52 周区间高低更有信息量。⚠️ HTML history 页渲染行数有限（本节 MU 实测 ~50 行），6 个月以上日线一律走上方 API 路径

**⚠️ `financials/?p=10Y` 只返回 5 个财年**（MU 实测 FY2022-2026，参数名义 10Y 实际 5 列）。跨 ≥1 完整周期的归一化/同构分析需要更早财年时：SEC XBRL 年度序列（§2.12①）兜底 + 公司 10-K 转录，数据包声明来源与口径。

**⚠️ `/api/symbol/s/` 只有 `history` 端点可用（MA 2026-11 实测）**：`/api/symbol/s/{ticker}/overview`、`/financials` 等财务数据类 API 路径一律 404——财务四页仍然走 §1 的 HTML 直抓配方，不要把本节 history API 的成功经验泛化到财务端点。另注意 `?p=quarterly` 参数（§1）在 HTML 页正常工作，是季度拐点检测的快捷路径。

## 2.14 统计页/预测页 + 同业逐票取数纪律（GWW 固安捷 2026-11 实战）

**① §1 四页之外的两个补充页**：

| 页面 | URL | 用途 |
|------|-----|------|
| 统计页 | `https://stockanalysis.com/stocks/{ticker}/statistics/` | 一次拿全估值与质量快照：市值、EV、PE/FwdPE/PEG/PB/PS/P-FCF、EV/EBITDA、ROE/ROIC、毛利率/营业利润率、净债、股息率、股本、Beta、52 周区间。**同业对比表每一行都以此为取数源** |
| 预测页 | `https://stockanalysis.com/stocks/{ticker}/forecast/` | 分析师一致预期：当年/次年收入与 EPS 共识、目标价区间、评级分布、3 年营收 CAGR。报告里"共识增速 +x%""目标价 $xxx"必须引自此页并注明取数日 |

**② 同业对比表禁止"估算配平"口径（GWW 轮返工两次的根因）**：
- 首版对比表曾按"营收量级"估算填市值 → 整表倍数错位：**MSM 估算 $2.6B vs 实际 $6.33B（差 2.4 倍）**，随之 PE/EV-EBITDA/ROIC 全部失真，只能返工重写。
- 硬规则：同业表每行的市值、EV、PE、FwdPE、EV/EBITDA、ROIC、ROE、毛利率、营业利润率**逐票从 statistics 页取一次**（7 个 ticker 一次 urllib 循环即可），**禁止任何"约/估/按比例推算"进入单元格**；确实拿不到的留空并写"未取到"，不许填估算值。
- 表下固定一行：数据源 + 取数日（如"stockanalysis statistics 页，2026-11-06 收盘"）。跨市场对比（美股 vs 港股/A 股）时逐票核对货币与财年口径。

**③ SEC Archive 直链 404 时的正确姿势**（不要再猜文件名重试）：
```
https://www.sec.gov/Archives/edgar/data/{CIK}/{accession去横线}/index.json   ← 先打这个
```
- 目录内真实文件名是公司自命名的（如 `gww-20261104.htm`、`exhibit991.htm`），**凭规律拼 URL 几乎必 404**。`index.json` / `index.html` 返回的是目录清单，从中取 `name` 字段再用真实路径抓文件。
- `index.json` 本身 404 = 该 accession 目录不存在或不可访问 → 直接转 stockanalysis + web_search，别在猜文件名上耗轮次。
- **连通性对照法**：同会话换一个已知可用的 EDGAR 文档（如 AAPL 10-K）测一次 200/404，就能区分"SEC 整体不通"和"单个 URL 拼错"——本轮 GWW 8-K 直链 404 而 AAPL 返回 200，据此判定是文件名问题而非网络问题。

## 2.15 中概 ADR 一手源：6-K EX-99.1 财报新闻稿（FUTU 2026-11 重析实战）

中概股（外国私人发行人）不发 8-K 而发 **6-K**，且公司 IR 站点在境内常不可达（`ir.futuholdings.com`、`futuhk.com` 本轮全部超时/network unreachable，finviz 403）。**6-K 是本轮唯一拿到一手数的路径**：

```
https://www.sec.gov/files/company_tickers.json          # 全市场 ticker→CIK（别硬猜 CIK：本轮曾误用 1748797=BRP）
→ https://data.sec.gov/submissions/CIK{十位补零}.json    # recent[] 里筛 form=='6-K' 且 filingDate≈财报日
→ https://www.sec.gov/Archives/edgar/data/{cik}/{acc去横线}/index.json
→ 取 name 类似 ex991.htm / ex99-1.htm 的展品（封面 6-K 本身是空的，财报全在展品里）
```
- 一次拿全：营收拆分（佣金/利息/其他）、成本四项、营业利润、净利润、稀释 EPS、资产负债表全表、KPI（账户数/客户资产/保证金/成交额/获客成本）、指引、回购、管理层观点。**中概 ADR 的季度重析一律以此为主源，新闻站只用于归因与市场反应**。
- **⚠️ 财报段没有 `<table>` 标签**：EX-99.1 的利润表/资产负债表是文本排版，`re.findall('<table.*?</table>')` 返回 **0 张表**（本轮第一次解析即空手而归）。正确做法：去 script/style → 去标签成行 → 逐行读。**列序必须从头行确认**，中概稿常见 6 列：`Q2'25 | Q2'26 | Q2'26 US$ | H1'25 | H1'26 | H1'26 US$`（两列 US$ 易被误当同比列，错位即整套建模作废）。
- **⚠️ 聚合站营收 ≠ 官方营收（券商/银行尤甚）**：FUTU FY2025 stockanalysis 营收 **21,089** vs 6-K 一手 **22,846.9（HK$M，差 8.3%）**——聚合站把利息支出净额化，营收被系统性压低。凡毛利率/费用率/营业利润率的分母，一律用新闻稿一手营收；stockanalysis 只用于取价格、股本、ROE、PB、同业快照。
- **统计页的两个日期字段**（`/stocks/{t}/statistics/`）：`Earnings Date`（下次财报日，FUTU=2026-11-19）+ `Ex-Dividend Date`。财报日在 2-3 周内的标的，结论必须写成"二元事件"并给出财报前后两套动作（本轮即因 11/19 仅剩 8 天而把仓位建议改为"先观察仓、别打满"）。
- **股息构成别猜**：`/stocks/{t}/dividend/` 给逐次派息史。FUTU = 2024-12-06 $2.00 特别息 + 2026-04-16 $2.60 年度息 → TTM $2.60、派息率 25.9%。只写 TTM 合计而不查构成，容易把一次性特别息说成常规股息率。
- 电话会：IR transcript 不可达时用 fool.com（`fool.com/earnings/call-transcripts/{YYYY}/{MM}/{DD}/{slug}/`），管理层对"内地存量客户/资金流出/留存率"的口径只在 Q&A 里（FUTU：Q2'26 累计资产流出占总客户资产 mid-single-digit%、香港留存 >98%、CAC HK$2,600）。

## 2.16 META / 美国超大盘：8-K 财报稿季度三表 + 分部/表外承诺（META 2026-11 实战）

**① 季度主源 = 8-K EX-99.1，不是 stockanalysis**

```
company_tickers.json → CIK 1326801（META）
data.sec.gov/submissions/CIK0001326801.json → recent[] 筛 form=='8-K'，filingDate≈财报日
www.sec.gov/Archives/edgar/data/1326801/{acc去横线}/index.json → 取 EX-99.1 的 name
```

- 8-K 财报稿一次拿全：单季利润表、资产负债表、现金流量表、分部（Family of Apps / Reality Labs）、Family DAP、广告展示量/单价增速、capex（含融资租赁口径）、SBC、有效税率、稀释 EPS、headcount、下一季/全年指引。
- **stockanalysis 季度页只有合并数，没有分部**；把合并营收当 FoA 营收、把总成本当 FoA 成本，是最常见的错。分部 KPI 一律回 8-K/10-Q。
- 若 8-K 表格无 `<table>` 标签（文本排版），去标签逐行读；**先确认列序**（Q3'26 | Q3'25 | 九个月 | 九个月），中概/美股财报稿都可能把「年初至今」列混在同比列里。
- **季度 YoY 表与 8-K 冲突时以 8-K 为准**：聚合站会做重分类/取 XBRL 口径，与公司新闻稿的 segment/口径可能不同。

**② 10-Q 附注必取四项**

- 经营租赁/融资租赁负债、未开始租赁（uncommenced leases）
- purchase commitments / cloud compute commitments（表外准债务）
- 优先股（若有）与回购授权余额
- 诉讼/税务 contingency

**③ 净债务与 capex 口径**

- 公司定义 capex 常含融资租赁；现金流表 capex 是现金口径。两口径都写，DCF 起点声明用哪个。
- 净债务 = 短债 + 长债 + 融资租赁 + 经营租赁（资本化）+ 优先股 − 现金及有价证券；先核对长债是否已含租赁，避免重复。
- 表外承诺给 `承诺 ÷ 年 OCF` 倍数，>2x 在风险章单列「建成即过剩」。
- **表外承诺分四层报，不可混加**：①材料采购承诺（注明其中 multi-year infra/energy take-or-pay 占比）②未起租租赁 ③股权投资出资承诺 → 三者合计为「刚性小计」；④backstop/财务担保列为「或有」，单列不计入刚性小计。谷歌 2026-12 实例：924.4 + 130.5 + 21.9 = **$1,076.8B = 6.0x TTM OCF**，另有 backstop $75.7B + 担保 $22.8B。
- **避免租赁重复计算**：若总债务口径（stockanalysis/公司口径）已含资本化租赁，10-Q 的 operating lease liabilities 不得再加一遍；只加**未起租租赁**（表外）。谷歌 2026-12 净现金 $90.7B = 现金 265.1 − 总债务 150.3（含租赁）− 优先股 19.1 − 期后 Waymo 贷款 5.0。
- **backlog 覆盖率测试**（防线性外推）：`backlog × 24 个月内确认比例 ÷ 24` 得月均确认额，对比「当前季度收入 ÷ 3」。谷歌 2026-12：567.7×55%÷24 = $12.9B/月 vs 云 $10.2B/月 → 仅支持 2028 年前 +26%，之后的增速要靠**新签订单**，不能拿 backlog 总额当 5 年成长。

**④ 价格与股本**

- 腾讯 `usMETA` 字段[3] 收盘价、[45] 市值（亿 USD）可用；财报日前后波动大，报告必须写「价格截至」日期。
- 回购使股本逐季下降，股本数用 10-Q 封面/摊薄 EPS 反推，不要用年初数。

### 2.17 大药企季报与价格史补充（BMY 2026-12 实战）

- **腾讯美股 K 线不能做历史序列**：`kline/kline?param=usBMY,day,,,320` 只返回**首行+末行两条**（不是 320 条），无法算 52 周/均线/回撤。价格史一律走 §2.13 的 `https://stockanalysis.com/api/symbol/s/{ticker}/history?range=2Y&period=daily`；Yahoo `v8/chart` 与 stooq CSV 本轮均 403，别在外部源耗轮次。
- **stockanalysis 抓取节奏**：同一脚本连续抓 4-6 页后，`/forecast/` 等页面开始 403。**每抓完一页立刻 `json.dump` 落盘**；顺序=利润表/BS/CF/ratios/概览 → forecast 最后。forecast 免费列只到当前财年（BMY 2026E），2027/28 共识在 Pro 付费墙后——报告不能写“2027 共识”，自建路径须标注“非公司指引”。
- **产品级收入一手源**：10-Q 的 `Product Revenues` 表给 9M 累计 + Q3 单季；FY/Q4 用 Q4 8-K 的 12 个月产品表（BMY FY25：Eliquis $14,443M、Opdivo $10,049M + Qvantig $238M）。聚合站没有产品级明细，别用总营收代替品种收入。
- **SEC 路径**：submissions JSON → 8-K/10-Q accession → **index.json** 取 exhibit 真名（§2.14③）。不要凭 `a2026q3ex991-filing.htm` 之类规律拼文件名；BMY 的 exhibit 索引文件名保留连字符不影响 `index.json`。
- **净债务两口径**：公司口径（短债+长债−现金及证券，BMY $29.9B）vs 统一口径（含融资租赁，$31.85B）。DCF 用统一口径，正文脚注给公司口径，否则读者对不上 EV。

### 2.18 代码迁移 / 双代码 / 减值公司行情口径（FISV 2026-12 实战）

- **同一公司可能有两个代码，且一个实时一个僵尸**：Fiserv 2023–2025 在 NYSE 用 `FI`，2025-11 迁回 Nasdaq 恢复 `FISV`。本轮腾讯 `usFISV` 返回 2026-12-17 16:00 收盘 $48.84、成交量 765 万股、52 周高低 70.41/43.87、总市值 259.85 亿美元；`usFI` 返回 2026-11-30 09:30、成交量 0 的僵尸快照。**规则：双代码时用「价格时间戳 + 成交量 >0 + SEC CIK 对映」三重确认，不以代码字面或搜索首条为准。**
- **SEC `company_tickers.json` 是 ticker→CIK 的唯一权威**；代码会变，CIK 不变。抓财报永远从 CIK 出发（`data.sec.gov/submissions/CIK{cik}.json`），再用 `companyfacts` 取科目。
- **减值公司的腾讯 PE/EPS 字段会错位**：FISV 字段[39] = −7.39（TTM GAAP EPS，负），字段[38] 的 1.44 不是可用 PE；只信 [3] 价格、[45] 总市值（亿 USD）、[44] 流通市值。估值倍数一律自算或取 stockanalysis statistics，不读行情接口的 PE。
- **8-K 财报稿用 `pd.read_html` 定位表格，比正则稳**：一次返回 20–30 张表；先打印每张表首行（含 "Merchant"/"Financial"/"Adjusted" 的即目标表），再核对列序（Q3'26 | Q3'25 | 九个月…）。合并单元格/嵌套表会让 `<table>` 正则错位，pandas 能正确展开。分部调整收入/调整营业利润/EPS 桥三张表都可这样取。

### 2.19 8-K 展品直链 404 时的「整包 .txt」兜底 + statistics 页解析（LEN 2026-12 实战）

**① 展品 URL 猜不中时，直接抓整包提交 txt（一次成功，省 3-4 轮）**

```
https://www.sec.gov/Archives/edgar/data/{cik}/{acc去横线}/{accession带横线}.txt
```

- LEN 实例：`index.json` 里展品名是 `ex991-20261130x8kq4.htm`，按 `sep991-...` 猜 → 404；按 index 里的真名拼 → 仍 404（该目录展品路径与 index 内 name 不完全一致）。**整包 .txt 一次成功**（595KB，含全部 document 与封面）。
- 解析：`raw.split('<DOCUMENT>')` → 取 header 含 `ex991` / `ex-99` 的那段（不要猜 `sep`/`a2026...` 前缀）→ 取 `</DOCUMENT>` 之前内容 → **先 `re.sub(r'<!--.*?-->','',t)` 再去标签**。
- 收益：一次拿全季报三表 + 分部 + 指引 + 回购/股息 + 管理层原话。展品为文本排版时同样无 `<table>`，按行读并先确认列序。

**② stockanalysis `/statistics/` 的标签被 HTML 注释包住，正则必须先去注释**

- 实测结构：`<span>PB Ratio<!----></span>`，标签与值之间还夹空 span → `label + \s*\|\s*value` 只能命中 Market Cap，其余全空（本轮 peer 表第一版就是这个症状）。
- 正确解析：先把 `<[^>]+>` 替成 `|`，**同时 `re.sub(r'<!--.*?-->','',html_text)`**，再用 `re.escape(label) + r'\s*(?:\|\s*){1,3}([\-\d\.,%x]+)'`。
- 分工：`/statistics/` 取**当前**倍数与质量指标（PE/FwdPE/PB/P-TBV/ROE/D-E/股息率/Beta/52 周）；`/financials/ratios/` 取**历史年度** PB/PE 序列（判断估值区间与六年最低），首列 "Current" 不能当当前倍数用。

**③ 财报发布 72 小时内的口径纪律**

- 聚合站 TTM 列通常已更新，但 **forward PE / 分析师共识仍是财报前值**（LEN：FwdPE 18.1x 对应 FY27E $3.53，而 Q4 后 Barclays 目标价已降至 $50）。报告写"共识为财报前值/未更新"，或自建 FY+1E 并标注"非共识"。
- 财报日在分析日前 1–4 天时：先落地 8-K 单季数字，再决定是否需要 web_search 找市场反应——避免把上一季的旧新闻当成本轮反应（LEN 本轮即遇到 Benzinga"营收超预期"实为一年前 Q4 FY25 的稿）。

### 2.20 UA 完整串、电话会转述污染、订阅制前瞻指标取数（ADSK 2026-12 实战）

- **UA 必须给完整 Chrome 串**：`{"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"}`。本轮用截断版 `Mozilla/5.0` / `Mozilla/5.0 (Windows NT 10.0; Win64; x64)` 抓 stockanalysis `/financials/` 直接 **403**，补齐后同一 URL 200。低配 UA 会被静默判定为爬虫——报 403 时先换完整 UA，别立刻换数据源。
- **fool.com 电话会正文会混入别家公司内容**：本轮抓 ADSK Q3'27 transcript，正文里出现了另一家公司（含其 RPO "up 3%"/"CRPO up 10%" 数据）的段落，与 10-Q 实值（RPO −9% / CRPO −3%）完全相反。**规则：transcript 里的任何具体数字都必须在 10-Q / 8-K 新闻稿里复核；冲突时一手披露优先，并在数据包里注明"电话会转述与 10-Q 冲突，已弃用"。** 管理层定性原话（"AI 正在改变软件交付与消费方式"这类）可用 transcript，数字不可。
- **订阅制前瞻指标的 10-Q 定位法**：`re.finditer(r'[Rr]emaining performance obligation', text)` 取 ±900 字符，一次拿到 RPO / CRPO / 递延收入三个同比 + 公司的归因句（ADSK：RPO $7.59B **−9%**、CRPO $5.30B −3%、递延收入 $4.23B −10%，归因"多年期合同改年度计费"）。同一段还会给 NR3（净收入留存）区间。**这类指标不在 stockanalysis 四页里，只能回 10-Q 正文 grep。**
- **10-Q 里"一次性税收收益"的定位法**：grep `effective tax rate` / `tax benefit` + 看季度页的 `Provision for Income Taxes` 是否为负（ADSK 9M 税前 $1,715M、所得税 −$169M）。税率与法定税率（21%）大幅背离时，直接回新闻稿指引段找 `includes a tax benefit of $XX million` 的全年金额。
- **分季 FCF 反推全年**：`FY 指引 FCF − 9M 实际 = 隐含 Q4`（ADSK：2,738 − 1,942 = 796），用于检验指引是否要求 Q4 出现异常跃升（本轮 796 vs 去年同期 772 属正常）。比单看全年增速更快发现"指引靠最后一季硬凑"。

## 3. 兜底路径

- 指引/事件/分部细节：web_search（如 `"Netflix" guidance revenue operating margin 2026`、`"NFLX" stock drop reason 日期`）
- 实时行情：腾讯 API us 前缀（字段表见 `hk-stock-data-sources.md` 第 5 节）
- akshare `stock_financial_hk_analysis_indicator_em` 只覆盖港股，美股不适用
