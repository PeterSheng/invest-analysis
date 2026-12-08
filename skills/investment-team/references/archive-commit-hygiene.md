# 归档与提交操作细则（Archive & Commit Hygiene）

配合 SKILL.md「归档铁律」使用。规则是"必须落盘当月、绝不改历史"；本文是**怎么执行**，含已踩过的坑。

## §1 写盘前（3 步）
1. `os.path.exists("/home/admin/hermes-agent-invest/reports/{公司名}/{YYYYMM}")` — 公司目录常已存在（该公司此前月份报告），**不要**假设公司目录要新建；当月子目录不存在就新建，但绝不复用/覆盖旧月份子目录。
2. 台账查重：读 `references/analyzed-companies-ledger.md`，确认该公司在本月/历史是否有记录。公司目录名一旦定下就不再改（如 `Adobe`、`腾讯控股`）；不同时点只新建 `{YYYYMM}` 子目录，不再造 `-重析`/`-v2` 公司目录。同月内二次分析才用 `{YYYYMM}-重析` 子目录。绝不覆盖。
3. 分析日 = 运行当天日期，不是财报期末、不是价格日。价格日只在数据包 §一 标注"价格截至"。

## §2 文件与目录固定结构
```
reports/{TICKER}/{YYYYMM}/
  00-数据包.md            ← 唯一数据源，先落盘；四份子报告必须 read_file 它
  01-商业模式-段永平视角.md
  02-财务估值-巴菲特视角.md
  03-风险分析-芒格视角.md
  04-长期趋势-李录视角.md
  05-综合裁决.md
```
子报告（delegate_task 派发）一律要求：先读 00-数据包全文、引用其 §五 估值，不自行重算 EPS/IV —— 同一家公司在四份报告里不能有四个 EPS。子报告最后一行为四维等权评分（1–5 分，精确到 0.25），05 用四条子报告分做等权平均，必须能在最后一行精确复算（如 14.10/4 = 3.525 → 3.53）。

**目录形态铁律**：只允许 `reports/{TICKER}/{YYYYMM}/`。reports 根目录存在历史平铺形态（如 `reports/EQIX_202610`、`reports/全量DCF估值排名.md`）——属历史留档，**只读不改、不移动、不改名**；新建一律按当月月份分层，不要跟着平铺。

## §3 提交（scoped add，禁止 git add -A）
仓库 `~/hermes-agent-invest`，remote `git@github.com:PeterSheng/invest-analysis.git`。
```
git add reports/{公司名}/{YYYYMM} skills/investment-team/references/analyzed-companies-ledger.md
git status --porcelain      # 确认只有本轮文件；有无关脏文件就停下排查
```
禁止 `git add -A` / `-a`：仓库里常有 skill 镜像同步产生的文件与其他未完成改动，全量 add 会把别人的轮次混进本次 commit，破坏"一个 commit 只含本轮新增"的可审计性。

## §4 commit message 含 `$` 价格 —— 必须用 -F 文件
**已踩坑（TJX 首轮，commit 需 amend 修复）**：
```python
subprocess.run("git commit -m 'TJX ... 收盘 $131.09，IV $91.9，击球区 $95-110'", shell=True, ...)
# 实际 message 变成：31.09 / 1.9 / 5-110
```
原因：shell=True + 命令字符串在构造时若经过双引号/模板插值，`$131.09` 被当作变量 `$1` + "31.09" 展开，`$95` 被当作位置变量。单引号只有在**字符串真的被 shell 原样解析**时才安全，构造路径一多就不可靠。

正确做法：
```python
msg = "TJX 四大师首轮分析（2026-11-17，收盘 $131.09）：综合 3.53，基准 IV $91.9（-30%），击球区 $95-110"
open("/tmp/commitmsg.txt","w").write(msg)
subprocess.run(["git","commit","-F","/tmp/commitmsg.txt"], cwd=repo)   # 不用 shell，用 list
```
要点：**参数列表 + shell=False + -F 文件**，价格符号零风险。

## §5 提交后验证与补救
```
git log --oneline -1          # 逐字核对标题里的 $ 数字是否还在
git show --stat --oneline HEAD | head -15   # 确认只包含本轮文件
git push origin main
```
若 message 已失真：`git commit --amend -F /tmp/commitmsg.txt` → `git push --force-with-lease origin main`。单用户仓库可 amend，**永远不用裸 `--force`**；amend 只改标题，绝不顺带 `git add` 新文件（那会把内容混入同一 commit）。

## §6 台账登记
在 `references/analyzed-companies-ledger.md` 的**当月小节**末尾追加（不新建章节）：四大师分、综合分、价格与价格日、距 52 周高/低、YTD、本轮口径审计要点、一次性项、证伪线、报告路径。同一月份只保留一个小节，避免台账分裂。

## §7 事件驱动重估
报告内若标注了"下一次财报日期"，该日期触发时必须**新建 `reports/{公司名}/{YYYYMM}/{事件}更新评估/` 目录**（同月重析用 `{YYYYMM}-重析`）重跑，并在新数据包 §一 写"价格截至"重拉价 —— 禁止回写本轮文件、禁止沿用旧价（DVA 教训：$239.88 旧价 vs 实际 $188.69）。

## §8 完成信号：两条消息，不许以技术日志收尾

归档 + `git push` 成功后，**再单独发一条**消息，内容是"工作完毕"信号 + 投资总结；不要在提交信息、`git log` 输出或工具调用摘要里结束会话。

格式（简短，几句话，不贴文件清单）：
```
工作完毕。{公司} {日期} 分析已归档并推送。
结论：{一行裁决}
评分：{综合分}（{四维分}）
估值：基准 IV {X}（现价 {Y}，{±Z%}），击球区 {区间}
关键风险：{1–2 条最致命的，带证伪线}
```

理由：用户要的是可决策的结论，不是审计流水；技术性收尾会让人以为任务没做完。

## §9 长报告的调用预算：先交付链路，后润色

四大师一轮要在单会话内完成「研究 → 六份文件 → 台账 → commit → push → 总结」，研究阶段最容易把调用预算吃光，停在「00–04 写完但未推送」的半成品。硬规则：

1. **数据包先落盘**：00-数据包一旦成型立即 `write_file`，后续子报告/估值全部引用它，不要等研究全做完再一次性写六份。
2. **先跑通最小交付链路**：00 + 05 骨架 + 台账 + commit + push 先完成一版，再回头补 01–04 的论证与润色。允许同一轮追加 commit，**不允许归档停在工作区**。
3. **研究预算上限约 60%**：同业抓取、电话会、长周期价格史属于可裁剪项；六份文件与推送不可裁剪。剩余调用 <10 时停止新增研究，先落盘并推送。
4. **不要以「等审计完再提交」拖延**：审计问题可以第二轮 patch + 追加 commit；未推送的完整报告比已推送的 90% 报告更危险（会话中断即全部丢失）。
5. 推送后补写/改数走**新 commit**，不要 amend 已推送的 commit，避免 force push。
