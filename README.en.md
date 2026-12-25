# AI-Native SDLC Scaffold

[简体中文](README.md) | **English**

An AI-native software development scaffold: it converges requirements, specs, plans, implementation, verification and delivery into one verifiable workflow, with real checks, content-snapshot evidence and drift detection — so every AI-produced delivery carries checkable proof.

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg) ![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)

The core depends only on **Git, Bash and Python 3.10+**; creating templates, installing and running deterministic checks needs no model account. An optional AI review ships with a Claude CLI adapter.

## Why it exists

AI coding tools generate code fast, but "done" often means just a claim: tests never really ran, files outside the agreed scope changed, reviews left no trace, and a new session cannot pick up context. This scaffold turns those steps into contracts that commands can enforce and audit:

- **Task contracts**: each task has intent → spec → plan artifacts plus a `task.json` (acceptance IDs, change scope, verification map). Artifacts must link to each other within the same task, and scope/checks must be declared in the plan.
- **Real verification, not claims**: `verify` runs your configured real check commands and binds evidence to content snapshots; after inputs change, old successes become `stale`, inputs rewritten during checks become `invalidated`, and failures never resurrect an old success.
- **Controllable boundaries**: change scope, frozen zones, sensitive files and human review (bound to artifact hashes) are all configurable and checkable. Installation never overwrites existing files, and nothing is committed, pushed or deployed automatically.
- **Auditable legacy work**: confidence tags with verifiable evidence lines, a migration-inventory gate, golden-master behavior comparison, drift analysis and living-spec archiving.
- **Continuity across sessions**: a long-term knowledge base (sources, versions, binding-staleness detection) plus decision timelines and checkpoint/resume handoffs.
- **One rule set, many tools**: Claude Code, Codex and DeepSeek Harness share the same rules and the same CLI; only the entry points differ.

## Quick start

### Prerequisites

Git, Bash and Python 3.10+. Run shell scripts with `bash` (not `sh` — e.g. dash lacks `pipefail` and array syntax).

### Option 1: script-based setup

Run from the scaffold directory; target paths may contain spaces:

```bash
# New project: creates the target directory and initializes Git; existing files are kept
bash scripts/init-new.sh /path/to/new-project --dry-run   # preview first
bash scripts/init-new.sh /path/to/new-project

# Legacy project: target must be an existing Git repository root (worktrees supported)
bash scripts/init-legacy.sh /path/to/existing-project --dry-run
bash scripts/init-legacy.sh /path/to/existing-project
```

Setup prints an add/keep manifest first; `--dry-run` writes nothing and does not touch Git; re-running only fills in missing files and never overwrites project configuration. Existing AGENTS.md, CLAUDE.md, Makefile, README, Git hooks and same-name CI files are always preserved, and the installer reminds you to merge references manually.

### Option 2: quick integration through an agent conversation

The fastest way to integrate this AI development scaffold: **talk to your agent and have it initialize the project from this scaffold directory**. In your agent (Claude Code, Codex, etc.) opened on the target project, send an instruction like:

```text
Please initialize the current project with /path/to/ai-native-sdlc-scaffold/scripts/init-new.sh:
run --dry-run first to preview the file manifest, confirm, then install;
never overwrite existing files, and do not commit, push or create PRs automatically.
After setup, review .ai-sdlc/config.json with me and fill in the test command.
```

For a legacy project, replace `init-new.sh` with `init-legacy.sh` (the target must be an existing Git repository root). Preview → install → configure checks: identical to the script route, just driven by the agent.

### Configure real checks and verify

Edit `.ai-sdlc/config.json` in the target project and set `commands.test` (etc.) to your project's real commands (`npm test`, `go test ./...`, …). Business commands are blank by default, and missing required checks fail.

```bash
cd /path/to/project
python3 scripts/sdlc.py doctor       # validate config; does not run business commands
python3 scripts/sdlc.py check all    # run the real checks
```

### Complete your first task

```bash
python3 scripts/sdlc.py intent user-login   # write and review the intent
python3 scripts/sdlc.py spec user-login     # write and review the spec
python3 scripts/sdlc.py plan user-login     # write the plan (scope + checks)
# implement per the plan, then:
python3 scripts/sdlc.py check all
python3 scripts/sdlc.py verify user-login --base main
python3 scripts/sdlc.py status user-login
```

Minimal path: install → configure `commands.test` → `doctor` and `check all` → `intent → spec → plan → implement → verify`.

## The two onboarding scenarios

| | New project (`new`) | Legacy project (`legacy`) |
|---|---|---|
| Entry point | `init-new.sh` | `init-legacy.sh` |
| Prerequisites | None (creates the directory and runs `git init`) | Existing Git repository root |
| First steps after setup | Define dev/test commands | Fill `docs/context/project-context.md`; confirm the test baseline, module boundaries and frozen zones |
| Extra capabilities | — | Confidence/evidence checks, cutover gate, golden behavior comparison (below) |

See the [new-project guide](docs/guides/new-project.md) and [legacy-project guide](docs/guides/legacy-project.md). Solo vs. team differs only through configuration (`collaboration`); scripts and workflow are shared.

## Task workflow and verification evidence

Each new task gets `docs/tasks/<task>/task.json`. Fill in acceptance IDs (AC-*), change scope and the verification map, and reference them consistently in all three artifacts (spec links intent, plan links spec, always within the same task).

```bash
python3 scripts/sdlc.py artifacts user-login --json
python3 scripts/sdlc.py verify user-login --base main --json
python3 scripts/sdlc.py status user-login --json
```

- `verified`: the current worktree passes the task contract and the real checks; changed inputs turn old successes `stale`.
- `invalidated`: inputs were rewritten while checks ran; `failed`/`running` reports never masquerade as success.
- Default `workflow.mode=warn` keeps old configs compatible: under `warn`, `incomplete` must not be read as verified; switch explicitly to `enforce` to require artifacts, scope and configured reviews.
- In JSON mode, stdout carries only the structured result; business command output stays on stderr.
- Human reviews are bound to artifact and upstream hashes; local names provide no identity authentication.

See the [task verification guide](docs/guides/task-verification.md) for the full flow, CI wiring, partial staging and snapshot boundaries. `task-init --dry-run` previews and backfills metadata for old tasks.

## Command reference

```text
Setup and checks
  init {new|legacy} [--dry-run] [--install-hooks]   onboard a project
  doctor                                           validate config (no business commands)
  check {all|test|lint|security|build}             run the real checks

Task artifacts and verification
  intent|spec|plan <task>                          create stage drafts (refuses overwrites)
  task-init <task> [--dry-run]                     init/preview task metadata
  artifacts <task> --json                          validate contract completeness
  verify <task> --base <ref> [--head <ref>]        run checks, store evidence
  status <task> [--verbose]                        show status and progress
  record-review <task> <stage> --reviewer ...      record a hash-bound human review
  analyze <task> [--base <ref>] [--strict] [--write]  drift detection and traceability matrix
  archive <task> --capability <name> [--dry-run]   merge a spec delta into the living spec

Legacy projects
  context [--gate cutover]                         confidence/evidence audit; cutover is the go-live gate
  golden record|compare --base-url <url>           record a redacted baseline batch / compare
  golden diff <old.json> <new.json>                compare exported JSON

Long-term knowledge and recovery
  memory search|create|show|list|update|activate|archive|bind|unbind|context
  memory timeline|append|reverse                  decision history
  checkpoint <task> ... / resume <task>            handoff and cross-session recovery

Local extensions
  eval                                             offline entry-contract evaluation
  alert <title> <description>                      turn an alert into a local intent draft
  alert-import <file> / review-import <task> <file>  import alert/review reports
  guard [--staged|--base <ref>]                    frozen-zone and scope guard
```

## Directory layout after installation

```text
project/
├── AGENTS.md                      # rule entry for AI tools
├── CLAUDE.md                      # Claude Code entry, includes shared rules
├── CODEX.md                       # Codex entry (Codex also reads AGENTS.md)
├── DSH.md                         # DeepSeek Harness entry
├── .ai-sdlc/
│   ├── AGENTS.md                  # shared development rules
│   ├── config.json                # scene, check commands, collaboration
│   └── reports/                   # local check and AI review results
├── .claude/
│   ├── commands/*.md              # Claude Code slash commands (/grill-me, ...)
│   ├── skills/*.sh                # script entries, not slash commands
│   └── hooks/*.sh                 # optional Git check entries
├── .agents/
│   ├── skills/*/SKILL.md          # skills
│   └── agents/*.md                # subagent roles (DSH)
├── docs/
│   ├── intent/<task>/intent.md
│   ├── spec/<task>/spec.md
│   ├── plan/<task>/plan.md
│   ├── tasks/<task>/progress.md
│   └── context/project-context.md # legacy onboarding checklist
├── scripts/sdlc.py                # shared workflow entry point
└── sdlc.mk                        # coexists with an existing Makefile
```

## AI tool adapters

All three tools share one rule file (`.ai-sdlc/AGENTS.md`) and one CLI (`scripts/sdlc.py`); only the entry points differ:

| Tool | Entry | Workflow entry |
|---|---|---|
| Claude Code | `CLAUDE.md` | Slash commands: `/new-intent`, `/grill-me`, `/spec-architect`, `/plan-architect`, `/verify`, `/review-pr` |
| Codex | `AGENTS.md` + `CODEX.md` | Run `scripts/sdlc.py` commands directly; steps in `.agents/skills/` |
| DeepSeek Harness | `DSH.md` + `AGENTS.md` | `.agents/skills/` skills and `.agents/agents/` subagents |

The optional AI review (`review.sh`) currently has a Claude CLI adapter only; Codex and DSH use `check all` for deterministic checks. Before any interruption, update `progress.md` (current stage, completed work, key decisions, evidence, next step); a new session reloads artifacts and progress via `resume`/`status` and re-checks the actual worktree.

## Legacy-project capabilities

- **Confidence and evidence (`context`)**: each conclusion line carries `[已确认]` (must cite `证据：file:line`, verifiable), `[推断]`, `[缺口]`, or `[已决策]` (must name the decision source).
- **Cutover gate (`context --gate cutover`)**: line-by-line audit of the migration inventory — unique IDs, valid columns/dispositions, completed status, a same-ID confirmed evidence line per item; `修正`/`废弃` additionally require a reason and a decision record. A missing inventory or any open gap/pending decision fails the gate.
- **Behavior comparison (`golden`)**: record old-system responses as a redacted baseline batch (atomically replaced only when every case succeeds; whole-batch digest bound to the cases config), then compare against the new system. Diffs report paths only; registered reasons in `accepted.json` can accept them. The recordings directory is git-ignored by default — never record secret-bearing responses. See the [evidence and behavior-parity guide](docs/guides/legacy-evidence.md).
- **Drift and traceability (`analyze`)**: detects orphan acceptance IDs, dangling file references and undeclared scope, and reports evidence in layers (all references / test references / checks passed by the current verified report); `--write` emits the traceability matrix.
- **Living specs (`archive`)**: merge a verified task's spec delta into `docs/capabilities/`; an interrupted run resumes via its digest journal.

For whole-system rewrites see the [legacy rewrite guide](docs/guides/legacy-rewrite.md); with an existing code index, the [code-intelligence guide](docs/guides/code-intelligence.md) helps gather evidence (the scaffold never creates an index itself).

## Long-term knowledge and cross-session recovery

Maintain sourced decisions, constraints and references above the task chain; source or body changes expire bindings, and `verify` keeps the existing warn/enforce semantics:

```bash
python3 scripts/sdlc.py memory search '认证' --json
python3 scripts/sdlc.py memory bind user-login session-policy --json
python3 scripts/sdlc.py memory context user-login --json
python3 scripts/sdlc.py memory timeline session-policy --json
python3 scripts/sdlc.py checkpoint user-login --summary-file docs/context/user-login-handoff.md --next-step '补边界测试' --json
python3 scripts/sdlc.py resume user-login --json
```

See the [project memory guide](docs/guides/project-memory.md) and [decision recovery guide](docs/guides/decision-recovery.md). The core is stdlib + Markdown; `resume` reloads current facts read-only — it never executes the next step automatically and never substitutes history for verification.

## Collaboration, frozen zones and Git hooks

Teams use the same scripts, configured via `collaboration.require_human_review` and `reviewers` (add required CI checks and branch protection on the remote for hard enforcement). Both scenarios support project-root globs in `.claude/frozen-zones.txt` (e.g. `src/auth/*`):

```bash
bash /path/to/scaffold/scripts/init-legacy.sh /path/to/project --install-hooks
```

Existing hooks or `core.hooksPath` are preserved and wired up manually by maintainers. Local hooks can be bypassed; enforcement belongs to CI and remote protection. The business CI template lives at `templates/project-ci.yml` (installed to `.github/workflows/sdlc-check.yml`) and contains no "ignore failures" setting.

## Local extensions and optional AI review

```bash
python3 scripts/sdlc.py eval --json
python3 scripts/sdlc.py alert-import incident.json --json
python3 scripts/sdlc.py review-import user-login .ai-sdlc/reports/review.json --json
```

Offline evaluation checks skill entries, CLI arguments and path contracts; local extensions never call models, send messages or touch remotes automatically. Formats and trust boundaries: see the [local extensions guide](docs/guides/local-extensions.md).

The optional AI review needs a self-installed, logged-in Claude CLI supporting `--bare` and `--json-schema` (see the [CLI reference](https://code.claude.com/docs/en/cli-reference)):

```bash
bash .claude/skills/review.sh main
bash .claude/skills/verify.sh user-login main
```

Reviews run tool-disabled in a temp directory; frozen zones and sensitive files are blocked before any model call, and **untracked files must be staged** to be reviewed. Critical/important findings in the JSON report always block. AI review never runs tests and cannot replace `check all`. Alerts only create local intent drafts and never overwrite old records; the deploy gate fails closed until a maintainer wires in a real approval script — see [enterprise integration](docs/guides/enterprise-integration.md).

## Documentation index

| Topic | Doc |
|---|---|
| New-project onboarding | [docs/guides/new-project.md](docs/guides/new-project.md) |
| Legacy-project onboarding | [docs/guides/legacy-project.md](docs/guides/legacy-project.md) |
| Task verification and evidence | [docs/guides/task-verification.md](docs/guides/task-verification.md) |
| Confidence, evidence and behavior parity | [docs/guides/legacy-evidence.md](docs/guides/legacy-evidence.md) |
| Whole-system legacy rewrite | [docs/guides/legacy-rewrite.md](docs/guides/legacy-rewrite.md) |
| Code intelligence (optional CodeGraph) | [docs/guides/code-intelligence.md](docs/guides/code-intelligence.md) |
| Long-term project memory | [docs/guides/project-memory.md](docs/guides/project-memory.md) |
| Decision history and session recovery | [docs/guides/decision-recovery.md](docs/guides/decision-recovery.md) |
| Local extensions | [docs/guides/local-extensions.md](docs/guides/local-extensions.md) |
| Enterprise integration | [docs/guides/enterprise-integration.md](docs/guides/enterprise-integration.md) |
| Solo / team entry migration | [docs/guides/solo-new-project.md](docs/guides/solo-new-project.md) · [docs/guides/team-new-project.md](docs/guides/team-new-project.md) · [docs/guides/solo-legacy-project.md](docs/guides/solo-legacy-project.md) · [docs/guides/team-legacy-project.md](docs/guides/team-legacy-project.md) |

Solo entries: `init-solo-new.sh` / `init-solo-legacy.sh`; team entries: `init-team-new.sh` / `init-team-legacy.sh` — the four legacy entry points forward to the unified ones; differences are expressed through configuration.

## Verifying the scaffold itself

Run from the scaffold directory:

```bash
make ci     # lint, then test, then eval
make test   # temp-repo integration tests and stub-CLI tests; no real model (needs loopback HTTP)
make lint   # Python and Bash syntax checks, no external dependencies
make demo   # new/legacy projects through real unittest, verified→stale→re-verify; cleans up after
make eval   # offline skill/tool entry contract evaluation
```

When upgrading already-installed old scripts, compare the scaffold's files and back up first, then replace explicitly; the installer never overwrites automatically.

## License

MIT License — see [LICENSE](LICENSE). Distributions of the original code must include the copyright notice and license text.
