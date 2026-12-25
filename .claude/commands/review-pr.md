---
description: 在提交或发起 PR 前，检查改动是否碰到冻结区域或敏感文件，并按需做 AI 评审
argument-hint: [基准分支，默认 main]
---

基准分支：$ARGUMENTS（为空则用 main）

1. 运行 `python3 scripts/sdlc.py guard --base <基准分支>`，检查已提交改动是否触碰冻结区域或敏感文件；有阻止项时原样报告。
2. 运行 `python3 scripts/sdlc.py check all`，报告真实结果。
3. 按 `adversarial-review` 技能对 diff 做评审，发现按“严重 / 重要 / 细节”归类，每条带文件和行号。
4. 若本机已安装并登录 Claude CLI，可再运行 `bash .claude/skills/review.sh <基准分支>` 做独立 AI 评审；未安装则跳过并说明。
5. AI 评审只是补充证据，不能替代第 2 步的真实检查。
