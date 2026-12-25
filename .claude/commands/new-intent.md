---
description: 为一个任务创建需求草稿和进度记录。任务名只能用小写字母、数字和单个连字符，例如 user-login
argument-hint: <任务名>
---

任务名：$ARGUMENTS

1. 运行 `python3 scripts/sdlc.py intent $ARGUMENTS` 创建 `docs/intent/$ARGUMENTS/intent.md` 与 `docs/tasks/$ARGUMENTS/progress.md`。
2. 命令失败（任务名不合法或草稿已存在）时，原样告知用户，不要覆盖已有文件。
3. 创建成功后，提示用户用 `/grill-me $ARGUMENTS` 继续梳理需求。
