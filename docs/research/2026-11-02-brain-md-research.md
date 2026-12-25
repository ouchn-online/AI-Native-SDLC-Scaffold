# brain.md 调研与脚手架适配判断

调研日期：2026-11-02（Asia/Shanghai）。对象：[mindmuxai/brain.md](https://github.com/mindmuxai/brain.md)。

结论：值得借鉴为现有脚手架的可选长期知识层。任务生命周期、审核记录和验证证据继续由现有 SDLC 核心维护；Brain 保存跨任务仍有价值的决策、约束和背景。当前阶段建议先做隔离试点，不默认安装、不替换现有产物链。

## 1. 研究范围与限制

读取了仓库首页、package.json、CLI、共享库、BRAIN.md 协议、setup/bootstrap/ingest 技能与 CI 配置，并核对本地脚手架的 artifacts、workflow、evidence 实现。

访问到的 main 分支 package.json 标为 0.3.0，Node >=18、Apache-2.0，核心未声明 npm 依赖。网页缓存时间不同，未取得可锁定的完整提交快照，因此这些信息代表读取到的源码，不保证是 npm 最新发布状态。[包元数据](https://github.com/mindmuxai/brain.md/blob/main/package.json)

临时克隆因本机代理 127.0.0.1:7890 无法连接而失败。此次未运行上游测试、安装器、真实代理 hooks 或多代理并发测试；没有更改当前项目的工具配置、hooks 或业务代码。源码结论与推断在下文分开说明。

## 2. 它解决的问题

brain.md 将长期项目知识放在仓库里的 Markdown 中，让下一次会话和另一种代理可以重新读取。它的筛选原则是：几个月后仍重要、且难从代码直接还原的知识才值得沉淀。这个范围适合“为什么选这种架构”“哪些约束不能突破”，不适合逐次测试日志和临时执行清单。[项目说明](https://github.com/mindmuxai/brain.md#readme)

## 3. 实现结构

| 部分 | 实际职责 |
| --- | --- |
| BRAIN.md | 项目根目录的读写协议，通过代理规则入口引用 |
| brain/*.md | 六种固定根页槽位：background、architecture、flow、mindmap、stack、roadmap；有内容时写入 |
| brain/pages/*.md | 专题知识页，包含分类、状态、当前结论和时间线 |
| brain/index.md | CLI 根据专题页生成的索引 |
| brain CLI | 初始化、规则接线、页面读写、归档、索引重建与链接检查 |
| 四种技能 | setup 管初始化，bootstrap 从项目资料或访谈填充，page 管操作，ingest 消化新知识 |

数据默认在项目 brain/；`.mindmux/preferences.json` 可通过 brainRoot 指向相对或绝对外部目录。分类包含 project、concept、decision、person、reference；页状态是 active、draft、archived。[共享库](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-page/lib/brain.mjs)

专题页的 compiled_truth 是当前理解，timeline 保存决策、证据、推翻和备注。update-truth 将新结论与一条时间线记录一起写入同一个页面，再重建索引。根页 update-root 则整体重写，不维护同样的页内时间线。[CLI 实现](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-page/bin/brain.mjs)

核心读取方式是列出页面、按 ID 读取、读取根页。相关知识由代理选择；这些能力本身不保证自动找到所有相关历史结论。[页面协议](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-setup/assets/BRAIN.md)

## 4. 值得借鉴的设计

1. **当前结论与演变过程分开。** 新代理先读当前结论，必要时再查为什么变更，避免整段聊天重放。
2. **初始化与内容沉淀分开。** 先创建协议和结构，再从真实证据填充，避免生成一套看似完整的虚构项目历史。
3. **老项目读代码、文档和 Git 历史，新项目通过访谈补信息。** bootstrap 明确要求不能从证据得出的背景或路线图需低置信标记或用户确认。[bootstrap 技能](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-bootstrap/SKILL.md)
4. **按主题更新而非不断新增碎片。** ingest 先寻找既有页，再决定创建或更新，可减少同一结论多处漂移。[ingest 技能](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-ingest/SKILL.md)
5. **规则入口采用标记块更新。** wire 默认操作 AGENTS.md 和 CLAUDE.md，在标记区域更新或追加内容，保留区域外规则。这个行为与我们“整个已有文件保持不动”的安装策略不同，接入必须显式选择。[接线实现](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-page/bin/brain.mjs)

## 5. 需要补足的工程边界

### 5.1 结构正确不代表知识正确

协议要求所有读写经过 CLI，并承认文件层无法阻止手工修改。CLI 能组织格式和记录轨迹，但不能证明内容真实、审核人身份可信或代理没有漏掉重要知识；不能把这个机制作为强制审批门禁。[协议的约束说明](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-setup/assets/BRAIN.md)

### 5.2 原子文件替换不等于并发事务

共享库的 writeFileAtomic 使用临时文件后 rename；CLI 的更新流程先读旧页，再写新页，并另行更新索引。已检查路径未见锁或预期版本比较。静态推断：两个进程同时更新同一页可能后写覆盖先写；页面与索引也不是一个跨文件事务。多代理场景应增加单写者队列、文件锁或旧内容哈希比较。此项未做运行复现。[写入实现](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-page/lib/brain.mjs)

### 5.3 配置损坏时静默切换位置

resolveBrainDir 捕获配置解析/读取错误后返回默认 ./brain。静态推断：原项目使用外部 brainRoot 时，坏 JSON 可能使后续初始化或写入转向另一份本地目录。对我们的脚手架，建议配置存在但无效时明确失败，不静默改变知识源。[目录解析实现](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-page/lib/brain.mjs)

### 5.4 路径和运行环境边界需要实测

create-page 检查 ID 格式；其他若干读写命令仅提取必需 ID，再交给 pagePath 拼接。共享 pagePath 本身没有统一的路径约束。接入前应统一测试 ID 越界、符号链接及外部目录授权，而不能仅依赖正常代理输入。此项为静态边界检查，未作为已复现漏洞报告。[CLI](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-page/bin/brain.mjs)、[路径函数](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-page/lib/brain.mjs)

### 5.5 自动恢复是辅助机制

项目提供可选 SessionStart hook，注入页面索引供代理按需阅读。文档明确其为提示层约束，失败时可无上下文继续；部分实验场景和桌面行为需另验。不能据此认为代理每次都已加载所需正文。[setup 技能](https://github.com/mindmuxai/brain.md/blob/main/skills/brain-setup/SKILL.md)

### 5.6 有测试配置，未完成本轮运行验收

CI 配置运行 npm test，矩阵为 Node 18/20/22。它说明项目具有自动化测试入口，不能替代此次本机验收或证明实际代理可靠使用记忆。[CI 配置](https://github.com/mindmuxai/brain.md/blob/main/.github/workflows/ci.yml)

## 6. 与现有脚手架的分工

以下为结合本地实现后的适配建议，不是 brain.md 已有能力。

| 信息 | 建议事实来源 | Brain 的作用 |
| --- | --- | --- |
| 需求、方案、实施计划 | docs/intent、docs/spec、docs/plan | 引用原文路径，避免复制出第二份权威正文 |
| 当前任务进度 | docs/tasks/<task>/progress.md | 只沉淀跨任务仍有意义的结论 |
| 审核与产物哈希 | task.json | 链接已经发生的审核，不能代替审核记录 |
| 测试、范围与快照结果 | SDLC verify 的 reports | 引用报告，不能写“测试通过”来改变 verified 状态 |
| 长期架构决策及约束理由 | Brain 专题页 | 当前结论、替代方案、证据来源、取代关系 |
| 项目概览 | Brain 根页或已有项目概览 | 选定一个维护来源，避免两份概览长期分叉 |

建议工作节奏：任务开始读取相关知识 → 完成原有产物链 → 在讨论中记录已确定的长期结论 → 更新进度与知识后再做最终 verify → 交付时引用证据。Brain 若在仓库内，页面更新应列入任务范围，并会影响现有工作树指纹；外部 sidecar 则不会自动被我们的 Git 文件快照覆盖，需显式输入清单或独立内容指纹。

## 7. 接入建议

推荐先选一个项目做可选试点，保留现有 Python 标准库核心。使用独立适配层调用锁定版本的 brain CLI；只有启用该扩展的项目才要求 Node 运行时。四项试点验收：

1. 新会话能找回一条真实架构决策及其原始证据，而不是复述无来源摘要。
2. 决策被推翻后，读取结果给出当前结论，同时保留旧结论的演变链。
3. 多代理写入、配置损坏、目录移动和已有 hooks 均有明确行为，不损坏原项目。
4. Brain 的变化能使相关任务证据过期；缺失 Brain 不得绕过原 SDLC 必需检查。

建议选择“借鉴数据模型、可选适配后试点”。直接默认安装会引入运行时与全局技能接线；完全重写一套则增加长期维护成本。正式接入前，再针对具体版本取得提交快照、运行测试并单独确认安装和 hook 行为。
