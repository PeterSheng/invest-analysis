# 归档与提交操作细则（Archive & Commit Hygiene）

配合 SKILL.md「归档铁律」使用。规则是"必须落盘当月、绝不改历史"；本文是**怎么执行**，含已踩过的坑。

## > ⚠️ **05 必须最先落盘**：索引链接指向 `05-综合裁决`，05 缺失 = 该公司在 `reports/公司研究索引.md` 里根本不出现。六件套同轮内先写 00 + 05，再精修 01/02/03/04（胜宏 2026-12 首轮停在 04，索引与 push 未完成＝未入库）。

§0 公司研究索引（reports 最外层总目录，每轮必更新）

`reports/公司研究索引.md` —— reports 根目录的「时间 | 公司 | 链接」三列表，**按时间倒序**（最新在最上方）。每完成一轮公司分析（报告落盘后）必须新增一行，与 commit/push 同一轮完成。

| 列 | 口径 |
|---|---|
| 时间 | 该轮**分析日期**，统一 `YYYY-MM-DD`（2026-12-25 起细化到日）。脚本解析主报告正文「分析日期/分析日/重析日」→ 前 6 行日期 → H1 标题 → 文末行 → 月内多轮目录名 YYYYMMDD → git 首次入库日（`git log --follow --diff-filter=A`）。所以报告正文必须写「分析日期：YYYY-MM-DD」（§1.3 的分析日规则同时是索引口径） |
| 公司 | 公司目录名；重析轮加 `（重析）`，事件轮加 `（事件名）` |
| 链接 | 该轮主报告相对 reports/ 的路径：优先 `05-综合裁决.md` → `06-综合裁决.md` → 含「综合」→ 含「裁决」→「最终报告」→ 体积最大的 md |

**维护方式（推荐，勿手改）**：`cd /home/admin/workspace/invest-analysis && python3 tools/build_company_index.py` —— 脚本从目录树幂等重建全表（新增报告后重跑即自动补行，含行数/最后更新日期/全部链接存在性）。覆盖 202607 起公司优先形态；202606 及更早旧形态不入表。
- 幂等校验：重跑后 `git diff --stat reports/公司研究索引.md` 只应出现本轮新增行（若出现大量删行说明目录形态被破坏，先查再提交）。
- ⚠️ 脚本会**抹掉**此前手加的 `（重析）`/`（事件名）` 后缀（它只看目录名，202612 这种未命名的同月重析目录会被写回裸公司名）。重跑后 `git diff` 必查此类删行，用 `（重析）` 回补已存在的历史行再提交（2026-12-28 东方财富本轮即踩：凌霄泵业（重析）→凌霄泵业）。
- 索引**必须与报告同轮提交**：本轮回补/新增没做就 push = 该轮在索引里查不到（2026-12-28 东方财富就漏了一轮，用户追问后才补，commit b37bd82）。
- 该文件随报告一起 `git add reports/公司研究索引.md`，不得单独漏推。

## §1 写盘前（3 步）
1. `os.path.exists("/home/admin/workspace/invest-analysis/reports/{公司名}/{YYYYMM}")` — 公司目录常已存在（该公司此前月份报告），**不要**假设公司目录要新建；当月子目录不存在就新建，但绝不复用/覆盖旧月份子目录。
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

**目录形态铁律（2026-12 起）**：
- 新建唯一形态：`reports/{公司}/{YYYYMM}/`。同一公司多时点共用公司目录，各月独立子目录（如 Adobe：`reports/Adobe/202607/` 与 `reports/Adobe/202611/`）。
- 历史分界：**202606 及更早**保留旧的月优先形态 `reports/{YYYYMM}/{公司}/`，只读不改、不移动、不改名；**202607 及以后**已统一迁入公司优先形态。
- 专题/跨公司研究放 `reports/_专题研究/{YYYYMM}/`；制度与口径放 `reports/_制度与口径/{YYYYMM}/`。
- reports 根目录的历史平铺文件（如 `reports/EQIX_202610`、`reports/全量DCF估值排名.md`）仍为只读历史，不要移动。
- 公司目录名一旦定下不再改；不得造 `-重析`/`-v2` 公司目录。同月重析用 `{YYYYMM}-重析` 月份子目录；事件更新用 `{YYYYMM}/{事件}更新评估/`。

## §3 提交（scoped add，禁止 git add -A）
仓库 `/home/admin/workspace/invest-analysis`，remote `git@github.com:PeterSheng/invest-analysis.git`。
```
git add reports/{公司名}/{YYYYMM} skills/investment-team/references/analyzed-companies-ledger.md
git status --porcelain      # 确认只有本轮文件；有无关脏文件就停下排查
```
禁止 `git add -A` / `-a`：仓库里常有 skill 镜像同步产生的文件与其他未完成改动，全量 add 会把别人的轮次混进本次 commit，破坏"一个 commit 只含本轮新增"的可审计性。

**唯一例外：用户明确要求的大规模目录迁移**。先用 `scripts/verify_report_move_integrity.py` 做 blob 级零丢失校验（见 §10），确认 missing=0、extra=0 后，才 `git add -A`；提交信息写明"目录重组，仅路径变更，无内容变更"。普通单公司报告提交仍严格 scoped add。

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

**台账是双份文件，两份都要写**：生效副本在 `~/.hermes/profiles/fa_assiatant/skills/research/investment-team/references/analyzed-companies-ledger.md`，仓库镜像在 `/home/admin/workspace/invest-analysis/skills/investment-team/references/analyzed-companies-ledger.md`。追加前先 `diff -q` 确认两份一致（正常应 SAME）；追加后两份都写同样内容（用同一个字符串变量写两次），只写一份会导致下次 diff 分歧、且 repo 镜像与索引对不上。repo 那份随本轮报告一起 scoped add。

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
6. **推送是"工作完毕"的前置条件**：`git push origin main` 后用 `git log origin/main -1`（或 `git ls-remote origin main`）核对远端 HEAD == 本地 HEAD，确认一致才允许发完成信号。禁止只凭 `git log -1`（那是本地）或工具无报错就宣称"已推送"。
7. **预算耗尽时的降级动作**：若剩余调用不足以完成 push，先 `git commit`（本地提交是会话中断的唯一安全网，工作区文件不算交付），交付消息如实写"已 commit 未 push，下轮补推"。宁可诚实降级，不可写假完成信号；下轮开局先查 `git log origin/main..HEAD` 补推。
8. **写完六件套立即 commit，再润色**：任何一轮 `write_file`（00–05）落盘后的下一个动作就是 scoped add + commit，论证打磨、表格美化、错字修正全部走后续 commit，不得占用交付链路预算。

## §10 大规模目录迁移：blob 级零丢失校验

迁移后 `git status` 只会显示旧路径 D + 新目录未跟踪（rename detection 要 staged 后才出现），**不能据此判断有没有丢文件**。先跑：

```bash
python ~/.hermes/profiles/fa_assiatant/skills/research/investment-team/scripts/verify_report_move_integrity.py \
  --repo /home/admin/workspace/invest-analysis --baseline HEAD \
  --old-months 202607,202608,202609,202610,202611,202612 \
  --scan-root reports --exclude-prefix reports/202606,reports/202512
```

期望 `missing=0 extra=0`，退出码 0，再 commit。脚本按**内容哈希多重集**比对，不依赖路径或文件名。

关键坑：git blob SHA1 是 `sha1(b"blob <size>\0" + 文件内容)`，不是文件内容的裸 SHA1。第一次校验若用裸 SHA1，会把全部文件误报成 missing/extra。`git ls-tree` 里的 40 位 hash 就是带 header 的 blob 值，直接与正确算法结果比对。
