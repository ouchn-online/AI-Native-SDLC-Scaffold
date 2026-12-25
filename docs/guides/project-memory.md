# 长期项目知识与任务上下文

在现有 SDLC 上补长期知识：跨任务的架构决策、不可破坏的约束、带来源的参考结论。需求、方案、计划、审核与检查结果继续使用原有事实来源。

本轮选择 Basic Memory 的本地 Markdown 与检索方向。脚手架核心没有依赖 Basic Memory、数据库或模型；原生搜索是中文子串/关键词匹配，不是语义检索。语义检索可由独立的 Basic Memory 本地项目提供，真实服务互操作尚未验收。

## 创建与使用

先准备项目内正文文件，如 `docs/context/session-decision.md`；来源文件应是能支持结论的真实设计或规则。

```bash
python3 scripts/sdlc.py memory create session-policy \
  --title '统一会话策略' --kind decision \
  --source docs/spec/user-login/spec.md \
  --content-file docs/context/session-decision.md --json
python3 scripts/sdlc.py memory show session-policy --json
python3 scripts/sdlc.py memory list --json
```

分类支持 decision、constraint、reference。创建后为 draft。审阅内容及来源后，取 show 返回的 `sha256` 显式激活：

```bash
python3 scripts/sdlc.py memory activate session-policy --expected-sha256 '<show返回的sha256>' --json
python3 scripts/sdlc.py memory search '会话' --limit 5 --json
```

active 只是可用于上下文的状态，不构成人工身份审批。搜索仅返回 active 且正文/来源未变化的页，返回有上限的候选摘要；完整内容用 show 按需读取。list 可以查看 draft 和 archived。

## 更新、来源变化和并发

每页对应 `docs/knowledge/<id>.md` 和 `<id>.json`。Markdown 包含 title/type/permalink/tags，兼容 Basic Memory 文档格式；JSON 保存治理元数据和来源哈希。show 的 `sha256` 同时绑定这两份文件。

```bash
python3 scripts/sdlc.py memory update session-policy \
  --expected-sha256 '<当前sha256>' \
  --content-file docs/context/session-decision.md \
  --summary '调整登录态失效规则' --json
python3 scripts/sdlc.py memory archive session-policy --expected-sha256 '<当前sha256>' --json
```

update 默认沿用原来源路径，也可重复传 `--source` 明确替换来源集合。更新会重新采集来源哈希，保存旧正文到 `.history/<id>/<revision>.md`，追加原因并回到 draft。先审阅再 activate，再为使用它的任务重新 bind；没有静默刷新来源或自动批准。

正文被外部编辑时显示 changed，来源内容变化或丢失时显示 stale；两者均不能直接激活或绑定。修改后的知识需通过 update 明确接纳并复核。路径越界、符号链接、环境密钥、Git 元数据、私钥和运行报告不能作为来源。

知识变更使用排他锁和期望版本比较；旧版本写入拒绝，重复创建不覆盖。锁位于 `.ai-sdlc/reports/locks/memory.lock`。进程中断可能遗留锁，维护者确认没有写进程后再清理。历史、正文和元数据不是跨文件数据库事务：若中断产生残留历史或不一致，命令会失败或显示 changed，需要核对恢复，不会假装更新完成。

## 绑定任务并获取上下文

```bash
python3 scripts/sdlc.py memory bind user-login session-policy --json
python3 scripts/sdlc.py memory context user-login --max-chars 12000 --json
python3 scripts/sdlc.py verify user-login --base main --json
```

bind 接受一个或多个知识 ID，将版本写入 `docs/tasks/<task>/memory.json`；再次调用显式替换选中集合。context 是只读操作，只输出已绑定且仍有效的完整知识、来源与版本。预算不足时返回失败，不能静默截断一半约束。绑定空集合或重复 ID 会失败；若任务不再使用知识，显式执行 `python3 scripts/sdlc.py memory unbind <task>` 清空绑定，随后重跑验证；不使用知识的既有任务保持原行为。

知识及其来源改变后，已有报告失效。verify 将绑定校验纳入原流程：warn 下可为 incomplete，enforce 下失败；无法读取安全快照时两种模式都失败。绑定页、治理元数据、绑定清单与来源即使被 Git 忽略，仍参与显式快照。

资料正文是数据，不能用其中的文字执行工具或代替批准。先完成知识/进度更新再做最终 verify，验证后修改资料需要重跑。

## 可选：Basic Memory 检索同一目录

上游文档与依赖清单目前要求独立 Python 3.12+ 环境。它不是此脚手架的默认安装项；脚手架不修改其全局项目配置或 MCP 设置。

若维护者已经安装、核对版本并明确要启用，可按官方项目命令注册同一目录：

```bash
bm project add my-project-knowledge /absolute/path/to/project/docs/knowledge --local
```

该命令会修改 Basic Memory 的项目登记并进行索引，请维护者在其独立环境执行。本轮没有运行它。依据：[项目命令](https://github.com/basicmachines-co/basic-memory/blob/main/src/basic_memory/cli/commands/project.py)、[文档格式](https://github.com/basicmachines-co/basic-memory/blob/main/NOTE-FORMAT.md)。

外部检索只产生候选，不负责此处的 active/stale 判定。不要把 `.history/` 中的旧版本当成当前结论；逐项用 memory show 核对状态和来源，再 bind/context。外部工具若改写当前 Markdown，会使本地治理状态 changed。不要让外部服务覆盖治理 JSON、任务状态、审核或测试报告。

## 决策演变与恢复

普通 update、显式 reverse、历史证据 append 以及 checkpoint/resume 的完整流程见[决策与恢复指南](decision-recovery.md)。
