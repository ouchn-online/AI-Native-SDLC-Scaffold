from datetime import datetime, timezone
import fnmatch
import json
import subprocess

from .common import load_config, run_process, safe_path


def selected_checks(config, name='all'):
    return list(dict.fromkeys(config['required_checks'] + [key for key, value in config['commands'].items() if value.strip()])) if name == 'all' else [name]


def execute_checks(root, name, config, skip_unconfigured=False):
    commands = config['commands']
    names = selected_checks(config, name)
    results = []
    for key in names:
        command = commands.get(key, '').strip()
        if not command:
            if skip_unconfigured:
                print(f'跳过未配置的检查：{key}')
                continue
            results.append({'check': key, 'status': 'missing'})
            kind = '必需检查' if key in config['required_checks'] else '检查'
            print(f'未配置{kind}：{key}；请填写 .ai-sdlc/config.json 的 commands.{key}')
            continue
        print(f'执行检查：{key}', flush=True)
        try:
            result = run_process(command, shell=True, cwd=root, timeout=config['timeout_seconds'])
            print(result.stdout, end='')
            # Failure output can contain project secrets; keep it local, never upload.
            print(result.stderr, end='')
            results.append({'check': key, 'status': 'passed' if result.returncode == 0 else 'failed', 'exit_code': result.returncode})
        except subprocess.TimeoutExpired:
            print(f'检查超时：{key}')
            results.append({'check': key, 'status': 'timeout'})
    return results


def check(root, name, skip_unconfigured=False):
    results = execute_checks(root, name, load_config(root), skip_unconfigured)
    path = safe_path(root, '.ai-sdlc/reports/checks.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'timestamp': datetime.now(timezone.utc).isoformat(), 'checks': results}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if any(result['status'] != 'passed' for result in results):
        raise ValueError('检查未通过；详见 .ai-sdlc/reports/checks.json')
    print('所有指定检查通过。')


def changed_paths(root, base=None, head=None, working=False):
    args = ['git', '-C', str(root), 'diff', '--name-only', '--no-renames', '-z']
    if working:
        args += [base or 'HEAD']
    elif base:
        args += [base, head or 'HEAD']
    else:
        args += ['--cached']
    result = subprocess.run(args + ['--'], capture_output=True)
    if result.returncode:
        raise ValueError('无法读取改动范围；请确认 Git 基准引用存在')
    return [path for path in result.stdout.decode('utf-8', errors='surrogateescape').split('\0') if path]


def guard(root, base=None, head=None, working=False):
    paths = changed_paths(root, base, head, working)
    guard_paths(root, paths)


def guard_paths(root, paths):
    config = safe_path(root, '.claude/frozen-zones.txt')
    if not config.is_file():
        raise ValueError('缺少冻结区域配置，请重新接入或恢复 .claude/frozen-zones.txt')
    patterns = [line.strip() for line in config.read_text(encoding='utf-8').splitlines() if line.strip() and not line.lstrip().startswith('#')]
    blocked = []
    for path in paths:
        if any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns):
            blocked.append(path)
        if any(fnmatch.fnmatchcase(path, pattern) or fnmatch.fnmatchcase(path.rsplit('/', 1)[-1], pattern) for pattern in ('.env', '.env.*', '*.pem', '*.key', 'credentials.json', 'secrets.yaml')) and path.rsplit('/', 1)[-1] not in ('.env.example', '.env.sample'):
            blocked.append(path)
    if blocked:
        raise ValueError('改动触及冻结区域或敏感文件：' + ', '.join(dict.fromkeys(blocked)))
    print(f'改动范围检查通过（{len(paths)} 个路径）。')


def doctor(root):
    config = load_config(root)
    print(f"场景：{config['scene']}；协作配置：{json.dumps(config.get('collaboration', {}), ensure_ascii=False)}")
    missing = [name for name in config['required_checks'] if not config['commands'].get(name, '').strip()]
    print('命令配置：' + json.dumps(config['commands'], ensure_ascii=False))
    if missing:
        raise ValueError('待配置必需检查：' + ', '.join(missing))
    print('工作流策略：' + config['workflow']['mode'])
    print('快照限制：其他 Git 忽略文件、环境变量与外部服务状态不在通用指纹内。')
    if config['scene'] == 'legacy':
        print('代码索引：' + ('已发现 .codegraph/，可用 codegraph explore；注意索引是否对应当前提交。' if (root / '.codegraph').is_dir() else '未建立 .codegraph/（可选，见 docs/guides/code-intelligence.md）。'))
    if config['scene'] == 'legacy':
        from .context import audit
        summary = audit(root)
        if summary['files']:
            print(f"上下文置信度：已确认 {summary['counts']['已确认']}、推断 {summary['counts']['推断']}、缺口 {summary['counts']['缺口']}；运行 context 校验证据。")
    print('配置就绪；doctor 不执行命令，实际验证请运行 check all 或任务 verify。')
