# 本地安装说明（本机特定，不属于上游仓库）

- Skill 安装位置：`/home/admin/.hermes/skills/research/investment-team/`（skill_view(name='investment-team') 可直接加载）
- 完整仓库克隆：`/home/admin/workspace/invest-analysis`（含 reports/ 全量归档 1,886 份、tools/、skills/ 镜像）
- 仓库内 `skills/investment-team/` 已同步为本机安装版；SKILL.md / references 中写死的路径 `/home/admin/hermes-agent-invest` 已改写为 `/home/admin/workspace/invest-analysis`

## 依赖情况

- 所有脚本（scripts/*.py、templates/*.py、tools/*.py）仅用 Python 标准库，无需 pip 安装；
  已验证 `python3`（3.14.9）可跑 `financial_rigor.py`、`ashare_data.py`、`dcf_three_scenario.py`、`valuation_calc.py`。
- 唯一外部 CLI 依赖是 poppler 的 `pdftotext`（SKILL.md 里用于解析财报 PDF），本机无该二进制且无 sudo。
  替代方案：`scripts/pdftotext.py`（用已装的 pypdf 实现，调用方式兼容 `pdftotext -layout in.pdf out.txt`，
  已验证可提取文本）。调用时用 `python3 .../scripts/pdftotext.py -layout <pdf> <out.txt>` 替代 `pdftotext`。
- 网络：腾讯行情 / 东财行情接口可直连（`ashare_data.py quote 600519` 实测返回实时价）；
  GitHub `git ls-remote` 在本环境无凭据/易超时，推送报告需用户提供凭据或在本机配置。

## 新增文件说明

- `scripts/pdftotext.py`：pdftotext 替代脚本（非上游文件）
- `scripts/tools/`：上游 `tools/` 的副本（ashare_data.py / financial_rigor.py / unified_param_* 等），
  因为 SKILL.md 中引用 `tools/xxx.py` 相对 repo 根目录，单独放 skill 目录便于查找
## GitHub SSH 凭证（2027-01-02 配置）

- 用户提供的 32 字节 base64 已还原为 ed25519 私钥：
  `/home/admin/workspace/.gh-ssh/id_ed25519`（0600），公钥 `id_ed25519.pub`
- 公钥指纹：`SHA256:rjf+UGHJc/TNAjA1yAsgXaxYwXDUhkNfil4YOCLGkYE`
- 公钥全文：`ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPVB/gpFVE1CL50dzxLAtQzX/HGd5//9syjV5XXhLGtN`
- ⚠️ 该公钥**尚未在 GitHub 侧生效**：`ssh -T git@github.com` 与
  `git@ssh.github.com:443` 均返回 `Permission denied (publickey)`；
  以 token 方式（Basic/Bearer）调 API 也是 401。仓库是公开的，所以
  `git ls-remote` 能成功但只读、匿名，不代表鉴权通过。
- 处理办法：在 GitHub → repo Settings → Deploy keys 添加上面的公钥（勾选
  Allow write access），或把该公钥加到账号 SSH keys，之后推送到此仓库可用：
  `GIT_SSH_COMMAND="ssh -i /home/admin/workspace/.gh-ssh/id_ed25519 -o IdentitiesOnly=yes -o UserKnownHostsFile=/home/admin/workspace/.gh-ssh/known_hosts" git push origin main`
- 本机 `/home/admin` 为 root 所有，无法创建 `/home/admin/.ssh`，故密钥放
  `/home/admin/workspace/.gh-ssh/`；如需全局生效需由所有者写入 ~/.ssh/config。
