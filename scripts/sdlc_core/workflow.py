"""Compose artifact contracts, change boundaries, real checks and evidence."""
import subprocess

from .artifacts import digest, inspect
from .memory_context import validate_binding
from .checks import execute_checks, guard_paths, selected_checks
from .common import git, load_config, safe_path, slug
from .evidence import atomic_json, change_paths, latest, now, report_path, resolve_base, snapshot, start_run


def verify(root, task, base, head=None):
    slug(task)
    report = start_run(root, task)
    try:
        resolved = resolve_base(root, base)
        # Bracket validation itself, not only test execution. Every consumed
        # config/artifact must belong to the same stable input interval.
        report['snapshot_before'] = snapshot(root, resolved, task)
        config = load_config(root)
        report['expected_checks'] = selected_checks(config)
        report['config_sha256'] = digest(safe_path(root, '.ai-sdlc/config.json').read_bytes())
        contract = inspect(root, task)
        if head and head.startswith('-'):
            raise ValueError('无效 Git head')
        source_head = git(root, 'rev-parse', '--verify', head + '^{commit}') if head else None
        report.update(base=resolved, base_ref=base, source_head=source_head, source_head_ref=head, artifact_hashes=contract['artifact_hashes'])
        report['issues'].extend(contract['issues'])
        report['issues'].extend(validate_binding(root, task))
        paths = change_paths(root, resolved, source_head)
        report['changed_paths'] = paths
        scope = (contract['metadata'] or {}).get('change_scope', [])
        outside = [p for p in paths if not any(p.startswith(s) if s.endswith('/') else p == s for s in scope)]
        if outside:
            report['issues'].append({'code': 'scope', 'message': '计划范围外改动：' + ', '.join(outside)})
        # Frozen paths remain hard failures in both warn and enforce modes.
        guard_paths(root, paths)
        partial = subprocess.run(['git', '-C', str(root), 'diff', '--name-only', '-z'], capture_output=True, check=True).stdout
        staged = subprocess.run(['git', '-C', str(root), 'diff', '--cached', '--name-only', '-z'], capture_output=True, check=True).stdout
        if set(partial.split(b'\0')) & set(staged.split(b'\0')) - {b''}:
            report['warnings'].append('存在部分暂存；本次验证工作树，提交内容由 CI 重跑')
        report['warnings'].append('除显式配置、规则与任务产物外，快照不包含其他 Git 忽略文件、环境变量和外部服务状态')
        atomic_json(root, report_path(task, report['run_id']), report)
        if report['issues'] and config['workflow']['mode'] == 'enforce':
            report['status'] = 'failed'
        else:
            report['checks'] = execute_checks(root, 'all', config)
            report['snapshot_after'] = snapshot(root, resolved, task)
            if any(x['status'] != 'passed' for x in report['checks']):
                report['status'] = 'failed'
            elif report['snapshot_before']['fingerprint'] != report['snapshot_after']['fingerprint']:
                report['status'] = 'invalidated'
                report['issues'].append({'code': 'input-changed', 'message': '检查期间输入变化，请重新验证'})
            else:
                report['status'] = 'incomplete' if report['issues'] else 'verified'
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        report['status'] = 'failed'
        report['issues'].append({'code': 'execution', 'message': str(error)})
    report['finished_at'] = now()
    atomic_json(root, report_path(task, report['run_id']), report)
    return report


def task_status(root, task):
    slug(task)
    known = [f'docs/{s}/{task}/{s}.md' for s in ('intent', 'spec', 'plan')] + [f'docs/tasks/{task}/task.json']
    if not any(safe_path(root, p).is_file() for p in known):
        raise ValueError('未找到该任务')
    result = inspect(root, task)
    memory_issues = validate_binding(root, task)
    result['issues'].extend(memory_issues)
    if memory_issues:
        result['status'] = 'stale'
    report = latest(root, task)
    result['last_run'] = report
    if report:
        state = report.get('status', 'failed')
        if state == 'verified':
            try:
                current = snapshot(root, report['base'], task)
                if current['fingerprint'] != report['snapshot_after']['fingerprint']:
                    state = 'stale'
            except (OSError, ValueError, KeyError, TypeError):
                state = 'stale'
        if result['status'] == 'ready':
            result['status'] = 'failed' if state == 'running' else state
        elif state == 'verified':
            result['status'] = 'stale'
    result['next_step'] = {'verified': '审阅交付；合并前由 CI 验证实际提交', 'stale': '输入已变化，重新审阅或验证', 'ready': '实现计划并运行 verify', 'review-required': '取得实际人工审核并记录来源'}.get(result['status'], '处理阻塞后重新验证')
    return result


def show_status(root, task, verbose=False):
    result = task_status(root, task)
    print(f"任务 {task}：{result['status']}；{result['next_step']}")
    last = result.get('last_run')
    if last:
        print(f"最近验证：{last.get('run_id', '无有效编号')}；{last.get('status', 'failed')}")
        for item in last.get('checks', []):
            print(f"  {item['check']}: {item['status']}")
    issues = result['issues'] + [issue for issue in (last or {}).get('issues', []) if issue not in result['issues']]
    for issue in issues:
        print(f"- {issue['code']}: {issue['message']}")
    progress = safe_path(root, f'docs/tasks/{task}/progress.md')
    if progress.is_file():
        print(progress.read_text(encoding='utf-8'))
    if verbose:
        for stage in ('intent', 'spec', 'plan'):
            path = safe_path(root, f'docs/{stage}/{task}/{stage}.md')
            if path.is_file():
                print(path.read_text(encoding='utf-8'))
    return result
