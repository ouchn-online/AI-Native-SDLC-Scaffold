"""Cross-artifact consistency, drift detection and AC traceability."""
import re

from .artifacts import STAGES, skeleton
from .workflow import task_status
from .common import load_config, safe_path, slug
from .evidence import change_paths, git_paths, resolve_base

AC = re.compile(r'(?<![A-Z0-9-])AC-[0-9]{3,}(?![A-Z0-9-])')
PATHLIKE = re.compile(r'`((?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\.[A-Za-z0-9]+)`')
MAX_FILE = 1_000_000
SCAFFOLD = ('docs/', '.ai-sdlc/', '.github/', '.claude/', '.agents/', 'scripts/sdlc_core/')
SCAFFOLD_FILES = {'scripts/sdlc.py', 'scripts/demo.py'}


def in_scope(path, scope):
    return any(path.startswith(s) if s.endswith('/') else path == s for s in scope)


def trace(root, ids):
    """Map each AC to non-document files that mention it (tests, code comments)."""
    matrix = {ac: [] for ac in ids}
    if not ids:
        return matrix
    for relative in git_paths(root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard'):
        if relative.startswith(SCAFFOLD) or relative.endswith('.md') or relative in SCAFFOLD_FILES:
            continue
        path = root / relative
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_FILE:
                continue
            text = path.read_text(encoding='utf-8')
        except (OSError, UnicodeError):
            continue
        for ac in set(AC.findall(text)) & set(ids):
            matrix[ac].append(relative)
    return matrix


def analyze(root, task, base=None, strict=False, write=False):
    load_config(root)
    slug(task)
    contract = task_status(root, task)
    metadata = contract['metadata']
    issues = [i for i in contract['issues'] if i['code'] in ('artifact', 'metadata', 'link', 'acceptance', 'mapping', 'plan-contract')]
    warnings = []
    if not metadata:
        return {'task_id': task, 'status': 'drift', 'issues': issues, 'warnings': warnings, 'matrix': {}}
    declared = set(metadata['acceptance_ids'])
    for stage in STAGES:
        try:
            text = safe_path(root, skeleton(task)['artifacts'][stage]).read_text(encoding='utf-8')
        except OSError:
            continue
        for ac in sorted(set(AC.findall(text)) - declared):
            issues.append({'code': 'orphan-ac', 'message': f'{stage} 出现未在 task.json 声明的 {ac}'})
        if stage in ('spec', 'plan'):
            for reference in sorted(set(PATHLIKE.findall(text))):
                if not (root / reference).exists() and not in_scope(reference, metadata['change_scope']):
                    issues.append({'code': 'dangling-reference', 'message': f'{stage} 引用的文件不存在且不在变更范围内：{reference}'})
    matrix = trace(root, sorted(declared))
    checks = (contract['last_run'] or {}).get('checks', []) if contract['status'] == 'verified' else []
    passed = {check['check'] for check in checks if check['status'] == 'passed'}
    evidence = {}
    for ac, files in matrix.items():
        tests = [f for f in files if re.search(r'(^|/)(tests?/|__tests__/|test_[^/]+$)|\.(test|spec)\.|Test(s)?\.\w+$', f)]
        mapped = metadata['verification_map'][ac]
        evidence[ac] = {'test_files': tests, 'passed_checks': sorted(passed.intersection(mapped)) if passed else []}
        if not files:
            warnings.append({'code': 'untraced-ac', 'message': f'{ac} 没有任何代码或测试文件引用（在测试名或注释中写 {ac}）'})
        elif not tests:
            warnings.append({'code': 'no-test-reference', 'message': f'{ac} 仅在非测试文件中出现'})
    if base:
        paths = change_paths(root, resolve_base(root, base), None)
        for entry in metadata['change_scope']:
            if not any(p.startswith(entry) if entry.endswith('/') else p == entry for p in paths):
                warnings.append({'code': 'dead-scope', 'message': f'变更范围未被实际改动使用：{entry}'})
    if strict:
        issues, warnings = issues + warnings, []
    result = {'task_id': task, 'status': 'drift' if issues else 'consistent', 'issues': issues, 'warnings': warnings, 'matrix': matrix, 'evidence': evidence}
    if write:
        lines = [f'# 追溯矩阵：{task}', '', '| 验收项 | 所有引用 | 测试文件引用 | 当前通过的映射检查 |', '|---|---|---|---|']
        for ac, files in matrix.items():
            columns = [files, evidence[ac]['test_files'], evidence[ac]['passed_checks']]
            lines.append(f'| {ac} | ' + ' | '.join(', '.join(items) or '无' for items in columns) + ' |')
        lines += ['', '文件引用与检查结果分开记录。检查通过无法证明某条测试已执行。写入矩阵后需重新验证。']
        target = f'docs/tasks/{task}/traceability.md'
        path = safe_path(root, target)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        result['written'] = target
    return result
