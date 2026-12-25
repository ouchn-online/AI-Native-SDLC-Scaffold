"""Living capability specs: archive a verified task's spec delta into docs/capabilities."""
from datetime import datetime, timezone
import json
import re

from .artifacts import digest
from .memory_store import atomic_text
from .common import load_config, safe_path, slug
from .evidence import atomic_json

SECTION = re.compile(r'^## 规格增量\s*$(.*?)(?=^## |\Z)', re.S | re.M)
KINDS = {'新增': 'added', '修改': 'modified', '移除': 'removed'}
ITEM = re.compile(r'^- (REQ-[0-9]{3,})[:：]\s*(\S.*)$')
LIVE = re.compile(r'^- (REQ-[0-9]{3,})[:：]\s*(.+)$')


def parse_delta(text):
    match = SECTION.search(text)
    if not match or not match.group(1).strip() or match.group(1).strip() in ('无', '无。'):
        raise ValueError('spec 缺少“## 规格增量”或内容为“无”，没有可归档的行为变化')
    delta, current = {'added': {}, 'modified': {}, 'removed': {}}, None
    for line in match.group(1).splitlines():
        heading = re.match(r'^### (新增|修改|移除)\s*$', line)
        if heading:
            current = KINDS[heading.group(1)]
            continue
        item = ITEM.match(line.strip())
        if item and current:
            if item.group(1) in delta[current]:
                raise ValueError(f'规格增量中 {item.group(1)} 重复')
            delta[current][item.group(1)] = item.group(2).strip()
        elif line.strip() and not line.lstrip().startswith(('能力', '#')):
            raise ValueError(f'无法识别的规格增量行：{line.strip()}')
    ids = [i for kind in delta.values() for i in kind]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError('规格增量须至少一项，且同一 REQ 只能出现在一个分类')
    return delta


def load_live(root, capability):
    path = safe_path(root, f'docs/capabilities/{capability}/spec.md')
    requirements, log = {}, []
    if path.is_file():
        part = None
        for line in path.read_text(encoding='utf-8').splitlines():
            if line.startswith('## '):
                part = line[3:].strip()
            elif part == '当前需求' and line.strip():
                item = LIVE.fullmatch(line)
                if not item or item[1] in requirements:
                    raise ValueError('活规格中有无效或重复的需求，已停止归档')
                requirements[item[1]] = item[2]
            elif part == '变更记录':
                log.append(line)
        if part != '变更记录':
            raise ValueError('活规格缺少变更记录，已停止归档')
    return path, requirements, log


def merge(requirements, delta):
    result = dict(requirements)
    for req in delta['added']:
        if req in result:
            raise ValueError(f'{req} 已存在，新增冲突；请改为修改')
    for kind in ('modified', 'removed'):
        for req in delta[kind]:
            if req not in result:
                raise ValueError(f'{req} 不存在，无法{"修改" if kind == "modified" else "移除"}')
    result.update(delta['added'])
    result.update(delta['modified'])
    for req in delta['removed']:
        del result[req]
    return result


def archive(root, task, capability, dry_run=False):
    from .workflow import task_status
    load_config(root)
    slug(task)
    slug(capability)
    marker = f'docs/tasks/{task}/archived.json'
    if safe_path(root, marker).exists():
        raise ValueError('该任务已归档；如需再次归档，请人工审阅后处理，不自动覆盖')
    pending = f'.ai-sdlc/reports/archive-{task}.json'
    journal = safe_path(root, pending)
    spec_path = safe_path(root, f'docs/spec/{task}/spec.md')
    if journal.exists():
        record = json.loads(journal.read_text(encoding='utf-8'))
        live = safe_path(root, f'docs/capabilities/{capability}/spec.md')
        if record['capability'] != capability or record['task_id'] != task:
            raise ValueError('存在未完成归档，请核对原任务与能力')
        current = digest(live.read_bytes()) if live.exists() else None
        if current == record['live_sha256']:
            if digest(spec_path.read_bytes()) != record['spec_sha256']:
                raise ValueError('中断后任务规格已变更，请人工核对')
            if not dry_run:
                atomic_json(root, marker, record)
                journal.unlink()
            return {'task_id': task, 'capability': capability, 'dry_run': dry_run, 'recovered': True}
        if current != record['previous_sha256']:
            raise ValueError('中断后活规格已变更，请人工核对')
    state = task_status(root, task)['status']
    if state != 'verified':
        raise ValueError(f'仅 verified 的任务可归档，当前状态：{state}')
    spec = spec_path.read_bytes()
    delta = parse_delta(spec.decode())
    path, requirements, log = load_live(root, capability)
    merged = merge(requirements, delta)
    today = datetime.now(timezone.utc).date().isoformat()
    touched = {r for kind in ('added', 'modified') for r in delta[kind]}
    lines = [f'# 能力规格：{capability}', '', '系统当前行为的活文档，由已验证任务的规格增量合并而成；不要绕过 `archive` 手工改写历史。', '', '## 当前需求']
    for req in sorted(merged):
        suffix = f'（来源：{task}，{today}）' if req in touched else ''
        lines.append(f'- {req}：{merged[req]}{suffix}')
    summary = '；'.join(f'{label} {", ".join(delta[key])}' for key, label in (('added', '新增'), ('modified', '修改'), ('removed', '移除')) if delta[key])
    removed = ''.join(f'\n  - {r} 移除原因：{why}' for r, why in delta['removed'].items())
    lines += ['', '## 变更记录'] + log + [f'- {today} {task}：{summary}{removed}']
    result = {'task_id': task, 'capability': capability, 'path': str(path.relative_to(root)), 'delta': delta,
              'requirements': len(merged), 'dry_run': dry_run}
    if dry_run:
        return result
    content = '\n'.join(lines) + '\n'
    record = {'task_id': task, 'capability': capability, 'archived_at': datetime.now(timezone.utc).isoformat(),
              'delta_sha256': digest(json.dumps(delta, sort_keys=True, ensure_ascii=False).encode()),
              'previous_sha256': digest(path.read_bytes()) if path.exists() else None,
              'spec_sha256': digest(spec), 'live_sha256': digest(content.encode())}
    atomic_json(root, pending, record)
    atomic_text(root, result['path'], content)
    atomic_json(root, marker, record)
    journal.unlink()
    result['notice'] = '活规格已更新；变更范围须包含 docs/capabilities/ 与归档记录，提交前重新 verify。'
    return result
