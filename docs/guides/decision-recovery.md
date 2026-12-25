# 决策演变与跨会话恢复

借鉴 brain.md 的“当前理解＋演变记录”思路，沿用现有 Markdown、来源哈希和任务验证核心。没有安装另一套 brain CLI、外部记忆服务或启动 hooks。

## 当前结论与历史

`memory show <id>` 读取当前正文及有效性，`memory timeline <id>` 读取决策、证据、推翻和备注。历史说明曾经为什么这样做，不能代替当前有效知识。

```bash
python3 scripts/sdlc.py memory timeline session-policy --json
python3 scripts/sdlc.py memory append session-policy \
  --kind evidence --summary '评审确认跨端统一会话入口' \
  --source docs/reviews/user-login/review.md \
  --expected-sha256 '<show返回的当前版本>' --json
```

append 支持 evidence/note。evidence 必须带至少一个真实项目来源；普通备注可以没有来源。它追加历史事件并更新版本，不修改当前正文。事件来源是当时的证据，不自动变成当前结论的持续依赖；知识当前有效性仍由 create/update/reverse 的来源集合决定。

普通正文更新仍使用 memory update，记录为 decision 事件。推翻结论使用 reverse：

```bash
python3 scripts/sdlc.py memory reverse session-policy \
  --content-file docs/context/revised-session-policy.md \
  --summary '跨端约束改变，撤销原长会话策略' \
  --source docs/spec/user-login/spec.md \
  --expected-sha256 '<当前版本>' --json
```

新正文应写清当前决定、为什么改变、考虑过的替代方案及影响范围。reverse 保存旧正文、原因和来源，新增 reversal 事件并回到 draft；重新审阅后 activate，再为相关任务 bind。不能通过 append 修改旧历史或自动批准新决定。

事件、激活、归档都会改变元数据版本，已有绑定可能过期。旧知识页的历史可只读归一化展示，读取不会迁移或重写它们；旧条目若未记录详细来源哈希，不会编造缺失信息。新建页会保存原始正文与来源哈希，后续更换来源也保留旧依据。手工修改后显式接纳的新版本，会区分实际归档正文哈希和此前元数据中的记录哈希。历史不是签名审计；磁盘文件仍可能被人工修改，发现异常要核对 Git 和原始依据。

## 结束会话前保存交接

先更新实际进度，在项目内准备简明交接文件，然后显式保存：

```bash
python3 scripts/sdlc.py checkpoint user-login \
  --summary-file docs/context/user-login-handoff.md \
  --next-step '补齐登录态过期的边界测试' \
  --blocker '等待接口维护者确认失效语义' --json
python3 scripts/sdlc.py verify user-login --base main --json
```

交接只记录实际完成、已确定的决定、尚未解决的事和下一步。不要保存完整聊天、凭据或猜测的测试结论。记录追加到 `docs/tasks/<task>/checkpoints/<id>.json`，不覆盖旧交接，不自动改 progress、不运行检查、不设置完成。

建议顺序是“更新知识与进度 → 保存交接 → 最终 verify”。交接本身是项目文件，普通 verify 会将其视为输入；验证后再写交接可能使旧报告 stale。

## 新会话恢复

```bash
python3 scripts/sdlc.py resume user-login --json
# 产物较长时明确增加预算，不要截断关键约束：
python3 scripts/sdlc.py resume user-login --max-chars 48000 --json
```

恢复入口只读：

- 上次摘要、下一步、阻塞：标明是历史记录，需重新核对。
- 当前 intent/spec/plan/progress：重读磁盘正文，不能用旧摘要覆盖当前计划。
- 当前知识：只装载已绑定、active 且来源有效的版本；有问题则给出诊断，不回放失效正文。
- 当前验证状态与变化：重新推导 task_status，比较工作区、分支、产物、进度和知识绑定。

恢复资料不自动执行下一步，也不能作为批准或测试证明。没有交接记录的既有任务仍可恢复当前产物；未知任务报错。最新记录损坏时明确失败，不静默用更早记录冒充最新状态。预算限制针对整个 JSON 恢复输出，超限失败，不能静默删除一半约束。

checkpoint 的状态指纹只排除该任务 checkpoints/ 输出，避免记录自失效；普通 verify 不使用这个排除规则。进度和显式摘要即使被 Git 忽略也参与采集指纹；验证报告单独比较，恢复结束前也会重新核对最新交接记录。采集或恢复期间输入改变，会拒绝返回不一致的混合资料。未装载的外部服务、环境变量和忽略文件仍遵循现有快照边界，恢复并不重建完整运行环境。
