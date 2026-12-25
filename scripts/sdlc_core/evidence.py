"""Content snapshots and atomic, per-run local evidence."""
from datetime import datetime, timezone
import hashlib
import json
import os
import stat
import subprocess
import tempfile
import uuid

from .common import empty_tree, git, safe_path, slug


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic_json(root, relative, value):
    path = safe_path(root, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, prefix='.write-', delete=False) as stream:
            name = stream.name
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


def git_paths(root, *args):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True)
    if result.returncode:
        raise ValueError('无法读取 Git 文件清单或改动范围')
    return [os.fsdecode(x) for x in result.stdout.split(b'\0') if x]


def input_paths(root, task=None):
    paths = git_paths(root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard')
    paths += ['.ai-sdlc/config.json', '.ai-sdlc/AGENTS.md', '.claude/frozen-zones.txt', 'AGENTS.md']
    paths += [p for p in ('CLAUDE.md', 'CODEX.md', 'DSH.md') if (root / p).exists()]
    if task:
        from .artifacts import skeleton
        from .memory_context import binding_inputs
        paths += binding_inputs(root, task)
        paths += list(skeleton(task)['artifacts'].values()) + [f'docs/tasks/{task}/task.json', f'docs/tasks/{task}/progress.md']
    return sorted(set(p for p in paths if not p.startswith('.ai-sdlc/reports/') and p != '.ai-sdlc/reports'))


def snapshot(root, base, task=None, exclude_prefixes=(), extra_paths=()):
    entries = []
    for relative in sorted(set(input_paths(root, task) + list(extra_paths))):
        if any(relative.startswith(prefix) for prefix in exclude_prefixes):
            continue
        # Git provides project-relative paths. Never follow a symlink to read input.
        path = root / relative
        safe_path(root, str(path.parent.relative_to(root)))
        try:
            info = path.lstat()
        except FileNotFoundError:
            entries.append([relative, 'deleted'])
            continue
        if stat.S_ISLNK(info.st_mode):
            entries.append([relative, 'symlink', os.readlink(path)])
        elif stat.S_ISREG(info.st_mode):
            content = hashlib.sha256(path.read_bytes()).hexdigest()
            entries.append([relative, 'file', bool(info.st_mode & 0o111), content])
        else:
            raise ValueError(f'不支持的快照输入（目录、子模块或特殊文件）：{relative}')
    result = subprocess.run(['git', '-C', str(root), 'rev-parse', '--verify', 'HEAD'], capture_output=True, text=True)
    head = result.stdout.strip() if result.returncode == 0 else 'unborn'
    payload = {'head': head, 'base': base, 'files': entries}
    encoded = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
    return {'head': head, 'base': base, 'fingerprint': hashlib.sha256(encoded).hexdigest(), 'file_count': len(entries), 'kind': 'working-tree'}


def resolve_base(root, base):
    if base == 'empty-tree':
        return empty_tree(root)
    if base.startswith('-'):
        raise ValueError('无效 Git 基准')
    return git(root, 'rev-parse', '--verify', base + '^{commit}')


def change_paths(root, base, head=None):
    if head:
        if head.startswith('-'):
            raise ValueError('无效 Git head')
        head = git(root, 'rev-parse', '--verify', head + '^{commit}')
    paths = git_paths(root, 'diff', '--name-only', '--no-renames', '-z', base, *([head] if head else []), '--')
    # Even when a CI source head is supplied, report extra worktree changes rather
    # than allowing an unrelated checked-out file to escape the task boundary.
    if head:
        tested_head = git(root, 'rev-parse', '--verify', 'HEAD^{commit}')
        if tested_head != head:
            parents = git(root, 'show', '-s', '--format=%P', 'HEAD').split()
            if len(parents) < 2 or head not in parents:
                raise ValueError('测试提交必须是 source head 或包含它为直接父提交的合并预览')
            # Combined diff retains merge-only/conflict-resolution changes,
            # while excluding content merely inherited from the target parent.
            paths += git_paths(root, 'diff-tree', '--cc', '--name-only', '--no-commit-id', '-r', '-z', tested_head, '--')
        paths += git_paths(root, 'diff', '--name-only', '--no-renames', '-z', 'HEAD', '--')
    paths += git_paths(root, 'ls-files', '--others', '--exclude-standard', '-z')
    return sorted(set(p for p in paths if not p.startswith('.ai-sdlc/reports/')))


def report_path(task, run_id):
    return f'.ai-sdlc/reports/tasks/{slug(task)}/{run_id}.json'


def start_run(root, task):
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ-') + uuid.uuid4().hex[:12]
    report = {'schema_version': 1, 'task_id': task, 'run_id': run_id, 'started_at': now(), 'status': 'running', 'issues': [], 'warnings': [], 'checks': []}
    atomic_json(root, report_path(task, run_id), report)
    return report


def latest(root, task):
    folder = safe_path(root, f'.ai-sdlc/reports/tasks/{slug(task)}')
    if not folder.exists():
        return None
    reports = []
    for path in folder.glob('*.json'):
        try:
            safe_path(root, str(path.relative_to(root)))
            value = json.loads(path.read_text(encoding='utf-8'))
            validate_report(value, task, path.stem)
            reports.append(value)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            # A damaged report must never resurrect an older success.
            return {'status': 'failed', 'issues': [{'code': 'report', 'message': '本地报告损坏，请重新验证'}]}
    return max(reports, key=lambda r: (r['started_at'], r.get('run_id', ''))) if reports else None


def validate_report(value, task, run_id):
    if not isinstance(value, dict) or type(value.get('schema_version')) is not int or value.get('schema_version') != 1 or value.get('task_id') != task or value.get('run_id') != run_id:
        raise ValueError('报告身份或版本无效')
    if value.get('status') not in ('running', 'verified', 'incomplete', 'failed', 'invalidated'):
        raise ValueError('报告状态无效')
    for field in ('started_at',) if value['status'] == 'running' else ('started_at', 'finished_at'):
        stamp = datetime.fromisoformat(value[field].replace('Z', '+00:00'))
        if stamp.tzinfo is None:
            raise ValueError('报告时间缺少时区')
    if not isinstance(value.get('issues'), list) or not isinstance(value.get('checks'), list):
        raise ValueError('报告缺少检查结果')
    for check in value['checks']:
        if not isinstance(check, dict) or check.get('check') not in ('test', 'lint', 'security', 'build') or check.get('status') not in ('passed', 'failed', 'missing', 'timeout'):
            raise ValueError('检查结果无效')
        if check['status'] in ('passed', 'failed') and (type(check.get('exit_code')) is not int or (check['exit_code'] == 0) != (check['status'] == 'passed')):
            raise ValueError('检查退出码无效')
    if value['status'] in ('verified', 'incomplete'):
        expected = value.get('expected_checks')
        if not isinstance(expected, list) or not expected or len(set(expected)) != len(expected) or [c['check'] for c in value['checks']] != expected:
            raise ValueError('成功报告未覆盖完整的配置检查集合')
        if not value['checks'] or any(c['status'] != 'passed' for c in value['checks']):
            raise ValueError('成功报告缺少通过的真实检查')
        if value['status'] == 'verified' and value['issues']:
            raise ValueError('成功报告包含阻塞')
        for field in ('snapshot_before', 'snapshot_after'):
            snap = value[field]
            if not isinstance(snap, dict) or snap.get('kind') != 'working-tree' or not isinstance(snap.get('fingerprint'), str) or len(snap['fingerprint']) != 64 or snap.get('base') != value.get('base'):
                raise ValueError('成功报告快照无效')
        if value['snapshot_before']['fingerprint'] != value['snapshot_after']['fingerprint']:
            raise ValueError('成功报告的输入发生变化')
