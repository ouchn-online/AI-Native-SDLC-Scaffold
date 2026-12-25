"""Decision/evidence/reversal history over the existing knowledge store."""
from .common import load_config
from .evidence import atomic_json, now
from .memory_store import check_metadata_size, paths, read_note, source_hashes, writer

FIELDS = ('schema_version', 'id', 'title', 'kind', 'status', 'revision', 'document_sha256', 'sources', 'history')


def timeline(root, name):
    load_config(root)
    note = read_note(root, name)
    events = []
    for index, original in enumerate(note['history'], 1):
        if not isinstance(original, dict) or any(not isinstance(original.get(key), str) or not original[key].strip() for key in ('time', 'action', 'summary')):
            raise ValueError('知识历史记录无效，不能跳过损坏事件')
        kind = original.get('kind', 'decision' if original['action'] in ('create', 'update') else 'note')
        if kind not in ('decision', 'evidence', 'reversal', 'note'):
            raise ValueError('知识事件类型无效')
        events.append(dict(original, kind=kind, revision=original.get('revision', index), sources=original.get('sources', [])))
    return {'id': name, 'current': {k: note[k] for k in ('path', 'sha256', 'document_sha256', 'status', 'freshness', 'revision')}, 'events': events,
            'notice': '正文是当前结论，事件是历史来源；历史条目不能代替当前事实或可信审批'}


def append(root, name, kind, summary, expected, sources=None):
    load_config(root)
    if kind not in ('evidence', 'note') or not isinstance(summary, str) or not summary.strip():
        raise ValueError('追加事件须为 evidence/note，并明确说明摘要')
    if kind == 'evidence' and not sources:
        raise ValueError('evidence 事件必须提供实际来源')
    with writer(root):
        note = read_note(root, name)
        if note['sha256'] != expected:
            raise ValueError('知识版本冲突，请重新读取后审阅')
        if note['freshness'] == 'changed':
            raise ValueError('正文被外部修改，先通过 update 明确接纳')
        records = source_hashes(root, sources, name) if sources else []
        value = {k: note[k] for k in FIELDS}
        value['revision'] += 1
        value['history'].append({'time': now(), 'action': 'append', 'kind': kind, 'summary': summary.strip(), 'revision': value['revision'], 'sources': records, 'document_sha256': note['document_sha256']})
        check_metadata_size(value)
        _, meta = paths(root, name)
        atomic_json(root, str(meta.relative_to(root)), value)
        return read_note(root, name)
