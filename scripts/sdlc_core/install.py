import json
import shlex
import shutil
from pathlib import Path
import subprocess

from .common import git, load_config, safe_path, write_new


SOURCE = Path(__file__).resolve().parents[2]
SKIP_DIRS = {'node_modules', 'target', 'build', 'dist', '.git', '.idea', '.gradle'}


def detect_commands(root):
    """Infer test/lint/build commands for Maven/Gradle and npm/pnpm/yarn projects (root and one level down)."""
    found = []
    if not root.is_dir():
        return {}, []
    dirs = [root] + sorted(d for d in root.iterdir() if d.is_dir() and not d.name.startswith('.') and d.name not in SKIP_DIRS)
    for folder in dirs:
        prefix = '' if folder == root else f'cd {shlex.quote(folder.name)} && '
        wrap = (lambda c: c) if folder == root else (lambda c: f'({c})')
        label = '.' if folder == root else folder.name
        if (folder / 'pom.xml').is_file():
            mvn = './mvnw' if (folder / 'mvnw').is_file() else 'mvn'
            found.append((label, 'maven', {'test': wrap(f'{prefix}{mvn} -q test'), 'build': wrap(f'{prefix}{mvn} -q package -DskipTests')}))
        elif any((folder / n).is_file() for n in ('build.gradle', 'build.gradle.kts')):
            gradle = './gradlew' if (folder / 'gradlew').is_file() else 'gradle'
            found.append((label, 'gradle', {'test': wrap(f'{prefix}{gradle} test'), 'build': wrap(f'{prefix}{gradle} build -x test')}))
        if (folder / 'package.json').is_file():
            try:
                scripts = json.loads((folder / 'package.json').read_text(encoding='utf-8')).get('scripts', {})
            except (OSError, ValueError):
                scripts = {}
            if not isinstance(scripts, dict):
                scripts = {}
            manager = 'pnpm' if (folder / 'pnpm-lock.yaml').is_file() else 'yarn' if (folder / 'yarn.lock').is_file() else 'npm'
            commands = {}
            for name in ('test', 'lint', 'build'):
                if name in scripts:
                    commands[name] = wrap(f'{prefix}{manager} run {name}' if name != 'test' or manager != 'npm' else f'{prefix}npm test')
            if commands:
                found.append((label, 'node', commands))
    merged = {}
    for _, _, commands in found:
        for name, command in commands.items():
            merged[name] = f'{merged[name]} && {command}' if name in merged else command
    return merged, [f'{label}（{kind}）' for label, kind, _ in found]


def repository(root):
    if not root.is_dir():
        return False
    result = subprocess.run(['git', '-C', str(root), 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    return result.returncode == 0 and Path(result.stdout.strip()).resolve() == root.resolve()


def payload(scene):
    files = {}
    for directory, patterns in [
        ('scripts', ('*.py', '*.sh')),
        ('scripts/sdlc_core', ('*.py',)),
        ('.claude/skills', ('*.sh',)),
        ('.claude/hooks', ('*.sh',)),
        ('.claude/agents', ('*.md',)),
        ('.claude/commands', ('*.md',)),
        ('.agents/agents', ('*.md',)),
        ('docs/templates', ('*.md',)),
        ('templates', ('*.md', '*.mk', '*.yml', '*.gitignore')),
        ('templates/tools', ('*.md',)),
    ]:
        for pattern in patterns:
            for path in sorted((SOURCE / directory).glob(pattern)):
                files[str(path.relative_to(SOURCE))] = path.read_text(encoding='utf-8')
    for path in sorted((SOURCE / '.agents/skills').glob('*/SKILL.md')):
        files[str(path.relative_to(SOURCE))] = path.read_text(encoding='utf-8')
    for name in ('CODEX.md', 'DSH.md'):
        files[name] = (SOURCE / 'templates/tools' / name).read_text(encoding='utf-8')
    files['.ai-sdlc/AGENTS.md'] = (SOURCE / 'templates/AGENTS.md').read_text(encoding='utf-8')
    files['.claude/AGENTS.md'] = '# 共享规则\n\n请读取根目录 AGENTS.md 与 .ai-sdlc/AGENTS.md。\n'
    files['AGENTS.md'] = '# 项目开发规范\n\n开始任务前请读取 `.ai-sdlc/AGENTS.md` 和 `.ai-sdlc/config.json`。\n'
    files['CLAUDE.md'] = '# 项目规范\n\n@AGENTS.md\n@.ai-sdlc/AGENTS.md\n'
    files['.ai-sdlc/config.json'] = json.dumps({
        'version': 1, 'scene': scene,
        'commands': {'test': '', 'lint': '', 'security': '', 'build': ''},
        'required_checks': ['test'], 'timeout_seconds': 300,
        'workflow': {'mode': 'warn'},
        'collaboration': {'require_human_review': False, 'reviewers': []},
    }, ensure_ascii=False, indent=2) + '\n'
    files['.claude/frozen-zones.txt'] = '# 每行一个相对项目根目录的 glob；两个场景都可使用。\n# src/auth/*\n# Spring Boot 常见：*/db/migration/* （已发布的迁移脚本）、*/application-prod.yml\n# Vue 常见：*/src/api/generated/* （自动生成的接口代码）\n'
    files['sdlc.mk'] = (SOURCE / 'templates/sdlc.mk').read_text(encoding='utf-8')
    files['.gitignore'] = (SOURCE / 'templates/project.gitignore').read_text(encoding='utf-8')
    files['Makefile'] = 'include sdlc.mk\n\n.PHONY: test lint build\ntest: sdlc-test\nlint: sdlc-lint\nbuild: sdlc-build\n'
    files['README.md'] = '# 项目开发\n\n已接入 AI SDLC。参阅 docs/guides/' + scene + '-project.md。\n\n先配置 .ai-sdlc/config.json 中的测试命令，再执行 `python3 scripts/sdlc.py check all`。\n'
    files['.github/workflows/sdlc-check.yml'] = (SOURCE / 'templates/project-ci.yml').read_text(encoding='utf-8')
    for name in ('new-project.md', 'legacy-project.md', 'task-verification.md', 'legacy-evidence.md', 'local-extensions.md', 'project-memory.md', 'decision-recovery.md', 'legacy-rewrite.md', 'code-intelligence.md'):
        files['docs/guides/' + name] = (SOURCE / 'docs/guides' / name).read_text(encoding='utf-8')
    return files


def install(root, scene, dry_run=False, install_hooks=False):
    if scene == 'legacy' and not repository(root):
        raise ValueError('老项目入口要求目标目录为已有 Git 仓库根目录（支持 worktree）')
    if (root / '.ai-sdlc/config.json').exists():
        if load_config(root).get('scene') != scene:
            raise ValueError('该项目已接入另一场景；请明确审阅配置后手动变更 scene')
    files = payload(scene)
    detected, stacks = detect_commands(root)
    if detected and not (root / '.ai-sdlc/config.json').exists():
        config = json.loads(files['.ai-sdlc/config.json'])
        config['commands'].update(detected)
        files['.ai-sdlc/config.json'] = json.dumps(config, ensure_ascii=False, indent=2) + '\n'
        print('识别到技术栈：' + '、'.join(stacks) + '；已预填 commands（请核对，必要时修改）：')
        for name, command in detected.items():
            print(f'  {name}: {command}')
    if scene == 'legacy':
        manifests = [name for name in ('package.json', 'pyproject.toml', 'requirements.txt', 'go.mod', 'Cargo.toml', 'Makefile') if (root / name).is_file()]
        files['docs/context/project-context.md'] = (
            '# 现有项目上下文\n\n仅列举文件，未执行项目代码或读取密钥。\n\n'
            '发现的构建描述文件：' + (', '.join(manifests) or '无') + '\n\n'
            '## 置信度标记\n每条结论一行，标记 `[已确认]`（必须附 证据：`文件:行号`）、`[推断]`、`[缺口]`（待人确认）、`[已决策]`（须写 决策：决策人/来源）。运行 `python3 scripts/sdlc.py context` 校验；详见 docs/guides/legacy-evidence.md。\n\n## 接入清单\n- [ ] 记录模块边界与关键调用路径\n- [ ] 确认现有测试命令及基线结果\n'
            '- [ ] 对将修改的区域补充行为测试\n- [ ] 整理现有约束与冻结区域\n'
        )
    for relative in files:
        path = safe_path(root, relative)
        if path.exists() and not path.is_file():
            raise ValueError(f'目标路径已存在且不是文件：{relative}')
    print(f'场景：{scene}；目标：{root}')
    for relative in files:
        print(('保留 ' if (root / relative).exists() else '新增 ') + relative)
    if dry_run:
        print('预览完成，未写入任何文件或修改 Git。')
        return
    root.mkdir(parents=True, exist_ok=True)
    if not repository(root):
        git(root, 'init')
    for relative, content in files.items():
        write_new(root, relative, content)
    if install_hooks:
        hooks_path = subprocess.run(['git', '-C', str(root), 'config', '--get', 'core.hooksPath'], capture_output=True, text=True)
        if hooks_path.returncode == 0:
            print('保留现有 core.hooksPath；请在已有 hooks 中调用 .claude/hooks 下的检查。')
        else:
            path = Path(git(root, 'rev-parse', '--git-path', 'hooks'))
            hooks = path if path.is_absolute() else root / path
            hooks.mkdir(parents=True, exist_ok=True)
            for name in ('pre-commit', 'pre-push'):
                target = hooks / name
                if target.exists() or target.is_symlink():
                    print(f'保留现有 hook：{name}；请手动接入 .claude/hooks/{name}.sh')
                    continue
                target.write_text('#!/usr/bin/env bash\nset -euo pipefail\nroot="$(git rev-parse --show-toplevel)"\nif [ ! -f "$root/.ai-sdlc/config.json" ]; then\n    echo "当前工作树未接入 AI SDLC，保留原有行为。" >&2\n    exit 0\nfi\nexec bash "$root/.claude/hooks/' + name + '.sh" ${@+"$@"}\n', encoding='utf-8')
                target.chmod(0o755)
    for name in ('AGENTS.md', 'CLAUDE.md', 'CODEX.md', 'DSH.md'):
        if (root / name).read_text(encoding='utf-8') != files[name]:
            print(f'请在现有 {name} 中添加 .ai-sdlc/AGENTS.md 的引用；已有规则未改动。')
    if (root / '.gitignore').read_text(encoding='utf-8') != files['.gitignore']:
        print('请将 templates/project.gitignore 中的条目合并到已有 .gitignore；原文件未改动。')
    if scene == 'legacy' and not (root / '.codegraph').exists() and shutil.which('codegraph'):
        print('提示：检测到 codegraph 命令但项目没有 .codegraph/ 索引；如需加速理解旧代码，可手动执行 codegraph init（见 docs/guides/code-intelligence.md），脚手架不会自动建立。')
    print('接入完成。先配置 .ai-sdlc/config.json 的 commands，再运行 doctor 和 check all。')
