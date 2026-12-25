# 任务产物与验证证据

任务的正文继续使用 `docs/intent/<task>/intent.md`、`docs/spec/<task>/spec.md`、`docs/plan/<task>/plan.md`。新增 `docs/tasks/<task>/task.json` 保存机器元数据。CLI 只创建草稿，不会替你填写批准人或测试结果。

## 从任务到验证

先填写 `.ai-sdlc/config.json` 中的真实检查命令，再创建任务：

```bash
python3 scripts/sdlc.py intent user-login
python3 scripts/sdlc.py spec user-login
python3 scripts/sdlc.py plan user-login
```

在三个正文中使用同一组验收项 ID，例如 `AC-001`。spec 必须链接当前任务的 intent，plan 必须链接当前任务的 spec。保留生成的相对链接即可。计划正文要列出下面元数据声明的变更路径和检查名。

编辑自动生成的 `docs/tasks/user-login/task.json`：

```json
{
  "schema_version": 1,
  "task_id": "user-login",
  "artifacts": {
    "intent": "docs/intent/user-login/intent.md",
    "spec": "docs/spec/user-login/spec.md",
    "plan": "docs/plan/user-login/plan.md"
  },
  "acceptance_ids": ["AC-001"],
  "change_scope": ["src/auth/", "tests/auth/", "docs/"],
  "verification_map": {"AC-001": ["test"]},
  "reviews": []
}
```

`change_scope` 中，以 `/` 结尾表示整个目录，其他条目表示精确文件，不支持 glob。应列出当前任务相对基准的全部变化，包括产物和新增文件。`verification_map` 必须映射到项目已配置的非空命令。结构映射只能证明验证计划有记录，不能证明测试充分。

```bash
python3 scripts/sdlc.py artifacts user-login --json
python3 scripts/sdlc.py verify user-login --base main --json
python3 scripts/sdlc.py status user-login
python3 scripts/sdlc.py status user-login --verbose
make -f sdlc.mk sdlc-verify TASK=user-login BASE=main
```

基准选择该任务开始前的提交或分支；基准必须真实存在，不会静默回退。新仓库尚无提交时，可显式用 `--base empty-tree`，全部当前文件均按新增处理，需要在范围中列出脚手架文件。

`status --json` 提供状态、阻塞、最近执行报告和下一步。状态是推导结果，没有任意设置 completed 的入口。`check all` 仍可以独立执行，不要求任务参数，也不会自动标记任务完成。

## 审核记录

配置 `collaboration.require_human_review=true` 时，需要对 intent、spec、plan 分别记录实际发生的人工审核。若 reviewers 非空，审核人还必须在名单内：

```bash
python3 scripts/sdlc.py record-review user-login intent \
  --reviewer alice --decision approve --evidence 'meeting:2026-10-21'
# spec、plan 按实际审阅结果分别记录；要求修改时使用 request-changes。
```

命令返回本次记录的产物哈希；上游或当前正文发生变化后，对应审核失效。不要把示例姓名和会议引用作为真实批准。姓名与来源是本地声明，脚手架不认证身份或查询会议、工单和远端审批；需要可信身份时使用远端受保护的评审流程。

## warn、enforce 与退出码

`.ai-sdlc/config.json` 可增加：

```json
"workflow": {"mode": "enforce"}
```

默认 `warn`，旧配置缺少 workflow 时也按 warn 解释。产物或范围有问题时，显式 verify 可以运行真实检查，全部检查成功则输出 `incomplete` 并返回 0，但不能显示 verified。`artifacts` 对不合规产物始终非零退出。

`enforce` 中，产物、范围或审核问题直接使验证失败。两种模式中，冻结区、敏感路径、无效基准、真实检查失败/缺失/超时、快照变化和报告写入失败均不能放行。

## 证据边界

每次执行的报告位于 `.ai-sdlc/reports/tasks/<task>/<run-id>.json`，启动即建立 running 记录，结束后原子写入结果。新失败或未结束的运行不会回退使用旧成功；损坏报告阻止恢复为 verified，需人工移走损坏文件后重跑。

快照包含已跟踪文件、未忽略的未跟踪文件，以及显式配置、共享规则、当前任务元数据与产物，即使这些明确输入被忽略也会纳入。记录文件类型、执行位、内容哈希、HEAD 和基准。报告目录排除在指纹外；不要把报告目录内的文件当作业务代码或配置。

其他 Git 忽略文件、环境变量、外部服务与工具版本不在通用快照内；子模块/特殊文件暂不支持完整快照，会失败提示。先完成最终进度更新再验证；验证后再编辑 progress.md 也属于输入改变，需要重跑。关键输入改变后，旧成功显示 stale；检查期间输入变化显示 invalidated，需要重跑。

本地测试针对实际工作树，部分暂存会提示，不能证明暂存区中的不同版本通过测试。CI 需要对实际提交重新执行。哈希识别变化，不提供签名或防篡改保证。

## 老任务与已安装项目

```bash
python3 scripts/sdlc.py task-init existing-task --dry-run
python3 scripts/sdlc.py task-init existing-task
```

task-init 只补缺失的元数据骨架，不猜测审核结论；已有文件拒绝覆盖。旧产物保持原位置，需要补验收 ID、实际链接、计划范围与检查映射。

安装器仍然保留旧脚本、配置、工具入口与 CI。因此重新安装并不自动升级已有核心。先比较并备份，再由维护者明确替换需升级文件；用 `python3 scripts/sdlc.py --help` 确认新命令存在，再运行验证。

业务 CI 模板调用 `scripts/ci_verify.py`：warn 运行旧 check all；enforce 要求显式传入 `SDLC_TASK`。模板从仓库变量读取，项目也可在已有工作流按分支显式设置。第一期每次验证一个任务。PR 使用共同祖先范围；合并预览报告分别保存源提交和实际测试提交，目标分支的独立变更不会误归当前任务。

## 一致性分析与追溯（analyze）

`verify` 证明检查通过且证据新鲜；`analyze` 检查产物之间、产物与代码之间是否一致：

```bash
python3 scripts/sdlc.py analyze user-login --base main --write
```

- `orphan-ac`：intent、spec、plan 里出现了 task.json 没声明的验收项。
- `dangling-reference`：spec 或 plan 用反引号引用的文件既不存在，也不在变更范围内（典型的规格与代码漂移）。
- `untraced-ac`（警告）：没有任何代码或测试文件提到该验收项。约定在测试名或注释里写 `AC-001`；`--write` 输出追溯矩阵 `docs/tasks/<task>/traceability.md`。
- `dead-scope`（警告）：声明了变更范围但相对基准没有改动（需 `--base`）。
- `--strict` 把警告也当作失败。

只有非测试文件提及验收项时会产生 `no-test-reference` 警告。矩阵按常见测试目录和文件名识别测试引用，另列与当前快照一致的 verified 报告中通过的映射检查。引用和整条命令通过都不能证明某条测试实际执行。写入矩阵改变工作树后请重新验证。

## 活规格与归档（archive）

任务的 spec 只描述这次变更；系统当前行为需要长期累积。在 spec 的“规格增量”写新增、修改、移除的需求（`- REQ-001：……`），任务 verified 后合并进 `docs/capabilities/<能力>/spec.md`：

```bash
python3 scripts/sdlc.py archive user-login --capability account --dry-run
python3 scripts/sdlc.py archive user-login --capability account
```

新增的编号不能已存在，修改与移除的编号必须已存在；移除要写原因，变更记录自动追加。每个任务只能归档一次。写入中断时保留 `.ai-sdlc/reports/archive-<task>.json`，重跑原命令即可核对摘要并补齐标记。若内容冲突，请先人工核对。归档会新增文件，任务的变更范围需包含 `docs/capabilities/` 与 `docs/tasks/`，归档后重新 verify。老项目接入后，把理解到的现状按能力沉淀进活规格，后续任务只写增量。
