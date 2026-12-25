# AI 开发脚手架（AI-Native SDLC Scaffold）

**简体中文** | [English](README.en.md)

一个面向 AI 智能体的软件开发脚手架：把需求、方案、计划、实现、验证与交付收敛为可校验的统一流程，内置真实检查、证据快照与漂移检测，让 AI 产出的每一份交付都有可核对的依据。

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg) ![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)

核心仅依赖 **Git、Bash 与 Python 3.10+**；创建模板、安装与确定性检查不需要模型账号。可选 AI 评审目前提供 Claude CLI 适配。

## 为什么需要它

AI 编程能快速生成代码，但“完成”常常只是口头声明：测试没真跑、改了范围外的文件、审阅没留痕、新会话接不上上下文。本脚手架把这些环节变成命令可强制、可回查的契约：

- **任务契约**：每个任务有 intent → spec → plan 三段产物和 `task.json` 元数据（验收项、变更范围、检查映射），产物必须互相链接、范围与检查必须在计划中声明，缺一不可。
- **真实验证而非口头通过**：`verify` 运行你配置的真实检查命令，用内容快照绑定证据；输入变化后旧成功自动变为 `stale`，检查期间被改写输入则 `invalidated`，失败不会“复活”旧成功。
- **边界可控**：变更范围、冻结区域、敏感文件、人工审核（绑定正文哈希）均可配置与检查；安装永不覆盖已有文件，不自动提交、推送或部署。
- **老项目可考证**：置信度标签与证据行号校验、迁移清单门禁、新旧行为对照（golden）、漂移分析与活规格归档。
- **跨会话不断线**：长期知识库（带来源、版本与绑定过期检测）+ 决策时间线 + checkpoint/resume 交接恢复。
- **一套规则多工具**：Claude Code、Codex、DeepSeek Harness 共用同一份共享规则和同一个 CLI，只是入口不同。

## 快速开始

### 前置依赖

Git、Bash、Python 3.10+。请用 `bash` 执行脚本（不要用 `sh`，如 dash 不支持 `pipefail` 与数组语法）。

### 方式一：脚本接入

在脚手架目录执行，目标路径可包含空格：

```bash
# 新项目：创建目标目录并初始化 Git；已有文件保留
bash scripts/init-new.sh /path/to/new-project --dry-run   # 先预览
bash scripts/init-new.sh /path/to/new-project

# 老项目：目标必须是已有 Git 仓库根目录（支持 worktree）
bash scripts/init-legacy.sh /path/to/existing-project --dry-run
bash scripts/init-legacy.sh /path/to/existing-project
```

安装前显示新增与保留清单；`--dry-run` 不写文件、不修改 Git；重复安装只补齐缺失文件，不覆盖项目配置。已有 AGENTS.md、CLAUDE.md、Makefile、README、Git hooks 与同名 CI 文件一律保留，安装输出会提醒手动合并。

### 方式二：通过智能体对话快速集成

快速集成 AI 开发脚手架的方法：**可以通过智能体对话，把项目用本脚手架的目录初始化**。在你的智能体（Claude Code、Codex 等）中打开目标项目后，直接发送类似下面的指令：

```text
请用 /path/to/ai-native-sdlc-scaffold/scripts/init-new.sh 初始化当前项目：
先运行 --dry-run 预览新增文件清单，确认后再正式接入；
已有文件不要覆盖，不要自动提交、推送或创建 PR。
接入后帮我核对 .ai-sdlc/config.json 并填写测试命令。
```

老项目把 `init-new.sh` 换成 `init-legacy.sh`（目标须为已有 Git 仓库根目录）。智能体应先预览、再接入、最后提示你配置检查命令——执行过程与脚本方式完全一致。

### 配置真实检查并验证

接入后编辑目标项目 `.ai-sdlc/config.json`，把 `commands.test` 等换成项目实际命令（如 `npm test`、`go test ./...`）。安装默认留空业务命令，未配置必需检查会失败。

```bash
cd /path/to/project
python3 scripts/sdlc.py doctor       # 检查配置，不执行业务命令
python3 scripts/sdlc.py check all    # 执行真实检查
```

### 完成第一个任务

```bash
python3 scripts/sdlc.py intent user-login   # 填写需求并审阅
python3 scripts/sdlc.py spec user-login     # 填写方案并审阅
python3 scripts/sdlc.py plan user-login     # 填写计划（列明范围与检查）
# 按计划实现，然后：
python3 scripts/sdlc.py check all
python3 scripts/sdlc.py verify user-login --base main
python3 scripts/sdlc.py status user-login
```

最小上手路径：接入 → 配置 `commands.test` → `doctor` 与 `check all` → `intent → spec → plan → 实现 → verify`。

## 两个接入场景

| | 新项目（new） | 老项目（legacy） |
|---|---|---|
| 入口 | `init-new.sh` | `init-legacy.sh` |
| 前置条件 | 无（自动建目录并 `git init`） | 已有 Git 仓库根目录 |
| 接入后先做 | 建立开发与测试命令 | 整理 `docs/context/project-context.md`，确认测试基线、模块边界与冻结区域 |
| 专属能力 | — | 置信度证据校验、切换门禁、golden 行为对照（见下文） |

详细步骤见[新项目指南](docs/guides/new-project.md)与[老项目指南](docs/guides/legacy-project.md)；单人/团队差异仅通过配置（`collaboration`）调整，共用同一套脚本与流程。

## 任务工作流与验证证据

新任务自动建立 `docs/tasks/<task>/task.json`。填写验收 ID（AC-*）、变更范围与检查映射，并在三个正文中对应记录（spec 链接 intent、plan 链接 spec，且同属当前任务）。

```bash
python3 scripts/sdlc.py artifacts user-login --json
python3 scripts/sdlc.py verify user-login --base main --json
python3 scripts/sdlc.py status user-login --json
```

- `verified`：当前工作树通过任务契约与真实检查；输入变化后旧成功变为 `stale`。
- `invalidated`：检查执行期间输入被改写；`failed`/`running` 报告永不冒充成功。
- 默认 `workflow.mode=warn` 兼容旧配置：warn 下 `incomplete` 不能当作 verified；准备好后显式切为 `enforce` 强制产物、范围与配置要求的审核。
- JSON 模式 stdout 只有结构化结果，业务命令输出留在 stderr。
- 人工审核记录绑定正文与上游哈希；本地姓名不提供身份认证。

完整操作、CI 接入、部分暂存与快照边界见[任务验证指南](docs/guides/task-verification.md)。`task-init --dry-run` 可预览并为旧任务补元数据。

## 命令一览

```text
接入与检查
  init {new|legacy} [--dry-run] [--install-hooks]   接入项目
  doctor                                           检查配置（不执行业务命令）
  check {all|test|lint|security|build}             执行真实检查

任务产物与验证
  intent|spec|plan <task>                          创建阶段草稿（已有则拒绝覆盖）
  task-init <task> [--dry-run]                     初始化/预览任务元数据
  artifacts <task> --json                          校验契约完整性
  verify <task> --base <ref> [--head <ref>]        运行检查并留存证据
  status <task> [--verbose]                        查看状态与进度
  record-review <task> <stage> --reviewer ...      记录人工审核（绑定哈希）
  analyze <task> [--base <ref>] [--strict] [--write]  漂移检测与追溯矩阵
  archive <task> --capability <名> [--dry-run]     规格增量合并入活规格

老项目（legacy）
  context [--gate cutover]                         置信度/证据校验；cutover 为切换门禁
  golden record|compare --base-url <url>           录制旧系统批次基线 / 对照新系统
  golden diff <旧.json> <新.json>                  导出 JSON 差异比较

长期知识与恢复
  memory search|create|show|list|update|activate|archive|bind|unbind|context
  memory timeline|append|reverse                  决策演变与历史追加
  checkpoint <task> ... / resume <task>            交接与跨会话恢复

本地扩展
  eval                                             离线入口契约评测
  alert <title> <description>                      告警创建本地需求草稿
  alert-import <file> / review-import <task> <file> 导入告警/评审报告
  guard [--staged|--base <ref>]                    冻结区域与范围守卫
```

## 安装后的目录结构

```text
项目/
├── AGENTS.md                      # AI 工具的项目规则入口
├── CLAUDE.md                      # Claude Code 入口，引用共享规则
├── CODEX.md                       # Codex 入口（Codex 同时读取 AGENTS.md）
├── DSH.md                         # DeepSeek Harness 入口
├── .ai-sdlc/
│   ├── AGENTS.md                  # 共享开发规则
│   ├── config.json                # 场景、检查命令、协作要求
│   └── reports/                   # 本地检查与 AI 评审结果
├── .claude/
│   ├── commands/*.md              # Claude Code 斜杠命令（/grill-me 等）
│   ├── skills/*.sh                # 脚本入口，不是斜杠命令
│   └── hooks/*.sh                 # 可选 Git 检查入口
├── .agents/
│   ├── skills/*/SKILL.md          # 技能
│   └── agents/*.md                # 子代理角色（DSH）
├── docs/
│   ├── intent/<task>/intent.md
│   ├── spec/<task>/spec.md
│   ├── plan/<task>/plan.md
│   ├── tasks/<task>/progress.md
│   └── context/project-context.md # 老项目接入清单
├── scripts/sdlc.py                # 共享工作流入口
└── sdlc.mk                        # 与现有 Makefile 并存
```

## 三个 AI 工具的适配

三个工具共用同一套规则 `.ai-sdlc/AGENTS.md` 和同一个 CLI `scripts/sdlc.py`，只是入口不同：

| 工具 | 入口 | 工作流入口 |
|---|---|---|
| Claude Code | `CLAUDE.md` | 斜杠命令：`/new-intent`、`/grill-me`、`/spec-architect`、`/plan-architect`、`/verify`、`/review-pr` |
| Codex | `AGENTS.md` + `CODEX.md` | 直接执行 `scripts/sdlc.py` 命令，步骤见 `.agents/skills/` |
| DeepSeek Harness | `DSH.md` + `AGENTS.md` | `.agents/skills/` 技能与 `.agents/agents/` 子代理 |

AI 评审（`review.sh`）目前只有 Claude CLI 适配；Codex 与 DSH 通过 `check all` 做确定性检查。每次中断前更新 `progress.md` 的当前阶段、已完成工作、关键决策、验证证据和下一步；新会话通过 `resume`/`status` 读取产物和进度，再核对实际工作区。

## 老项目专属能力

- **置信度与证据（`context`）**：结论行标注 `[已确认]`（必须附 `证据：文件:行号` 且可校验）、`[推断]`、`[缺口]`、`[已决策]`（须写决策来源）。
- **切换门禁（`context --gate cutover`）**：逐行核对迁移清单——编号唯一、列数与处置合法、完成状态、每项有同编号确认证据；`修正`/`废弃` 还需理由与决策记录，清单缺失或存在 `[缺口]`/`待决策` 即失败。
- **行为对照（`golden`）**：录制旧系统响应为脱敏批次基线（整批成功后原子替换、整批摘要与用例配置绑定），再对照新系统；差异只报告路径，登记 `accepted.json` 理由后可放行。录制目录默认被忽略，勿录制含密钥的响应。详见[置信度与行为对照指南](docs/guides/legacy-evidence.md)。
- **漂移与追溯（`analyze`）**：检测孤立验收项、悬空文件引用与未声明范围，并按“全部引用 / 测试引用 / 当前 verified 通过的检查”分层输出证据（`--write` 写出追溯矩阵）。
- **活规格（`archive`）**：把已验证任务的规格增量合并进 `docs/capabilities/`，中断可凭摘要日志重跑恢复。

整体重写流程见[老项目整体重写指南](docs/guides/legacy-rewrite.md)，已有代码索引时可结合[代码理解指南](docs/guides/code-intelligence.md)取证（脚手架不自动建索引）。

## 长期知识与跨会话恢复

在任务链之上维护带来源的决策、约束与参考知识，正文或来源变化即作废绑定，`verify` 沿用现有 warn/enforce 判定：

```bash
python3 scripts/sdlc.py memory search '认证' --json
python3 scripts/sdlc.py memory bind user-login session-policy --json
python3 scripts/sdlc.py memory context user-login --json
python3 scripts/sdlc.py memory timeline session-policy --json
python3 scripts/sdlc.py checkpoint user-login --summary-file docs/context/user-login-handoff.md --next-step '补边界测试' --json
python3 scripts/sdlc.py resume user-login --json
```

见[项目知识指南](docs/guides/project-memory.md)与[决策与恢复指南](docs/guides/decision-recovery.md)。核心为标准库与 Markdown；`resume` 只读重载当前事实，不自动执行下一步，也不以历史摘要代替验证。

## 协作、冻结区域与 Git hooks

团队通过 `collaboration.require_human_review` 与 `reviewers` 配置协作约定（远端请再设置必需 CI 检查与分支保护）。两个场景都可在 `.claude/frozen-zones.txt` 中填写相对根目录的 glob（如 `src/auth/*`）：

```bash
bash /path/to/scaffold/scripts/init-legacy.sh /path/to/project --install-hooks
```

已有 hooks 或 `core.hooksPath` 保留，由维护者手动衔接。本地 hooks 可被绕过，强制控制交给 CI 与远端保护；业务 CI 模板位于 `templates/project-ci.yml`（安装到 `.github/workflows/sdlc-check.yml`），其中没有“忽略失败”的配置。

## 本地扩展与可选 AI 评审

```bash
python3 scripts/sdlc.py eval --json
python3 scripts/sdlc.py alert-import incident.json --json
python3 scripts/sdlc.py review-import user-login .ai-sdlc/reports/review.json --json
```

离线评测检查技能入口、CLI 参数与路径契约；三者均不自动调用模型、发消息或操作远端，格式与可信度边界见[本地扩展指南](docs/guides/local-extensions.md)。

可选 AI 评审需自行安装并登录支持 `--bare`、`--json-schema` 的 Claude CLI（参数依据 [CLI 文档](https://code.claude.com/docs/en/cli-reference)）：

```bash
bash .claude/skills/review.sh main
bash .claude/skills/verify.sh user-login main
```

评审在临时目录禁用工具运行，冻结区域/敏感文件在调用模型前被阻止，**未跟踪文件需先加入暂存区**才能被评审；JSON 报告中 critical/important 问题均阻止通过。AI 评审不执行测试，不能替代 `check all`。告警只创建本地需求草稿，不覆盖旧记录；部署关卡需维护者接入实际审批脚本，未配置时失败，详见[企业集成扩展](docs/guides/enterprise-integration.md)。

## 文档索引

| 主题 | 文档 |
|---|---|
| 新项目接入 | [docs/guides/new-project.md](docs/guides/new-project.md) |
| 老项目接入 | [docs/guides/legacy-project.md](docs/guides/legacy-project.md) |
| 任务验证与证据 | [docs/guides/task-verification.md](docs/guides/task-verification.md) |
| 置信度、证据与行为对照 | [docs/guides/legacy-evidence.md](docs/guides/legacy-evidence.md) |
| 老项目整体重写 | [docs/guides/legacy-rewrite.md](docs/guides/legacy-rewrite.md) |
| 代码理解（可选 CodeGraph） | [docs/guides/code-intelligence.md](docs/guides/code-intelligence.md) |
| 长期项目知识 | [docs/guides/project-memory.md](docs/guides/project-memory.md) |
| 决策演变与跨会话恢复 | [docs/guides/decision-recovery.md](docs/guides/decision-recovery.md) |
| 本地扩展 | [docs/guides/local-extensions.md](docs/guides/local-extensions.md) |
| 企业集成 | [docs/guides/enterprise-integration.md](docs/guides/enterprise-integration.md) |
| 单人 / 团队入口迁移 | [docs/guides/solo-new-project.md](docs/guides/solo-new-project.md) · [docs/guides/team-new-project.md](docs/guides/team-new-project.md) · [docs/guides/solo-legacy-project.md](docs/guides/solo-legacy-project.md) · [docs/guides/team-legacy-project.md](docs/guides/team-legacy-project.md) |

单人入口：`init-solo-new.sh` / `init-solo-legacy.sh`；团队入口：`init-team-new.sh` / `init-team-legacy.sh`——四个旧入口保留转发并指向统一入口，差异由配置表达。

## 脚手架自身验证

在脚手架目录执行：

```bash
make ci     # 依次 lint、test、eval
make test   # 临时仓库集成测试与替身 CLI 测试，不调用真实模型（需允许本地回环 HTTP）
make lint   # Python 与 Bash 语法检查，无外部依赖
make demo   # 新/老项目走通真实 unittest、verified→stale→重跑，结束后清理
make eval   # 离线技能与工具入口契约评测
```

升级已安装的旧脚本时，先比较脚手架对应文件并备份，再明确替换；安装器不自动覆盖。

## 许可证

MIT License，见 [LICENSE](LICENSE)。分发包含原版代码的副本时，应随附版权声明与许可全文。
