"""Task contracts and declared human review evidence; no identity authentication."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import PurePosixPath
import re

from .common import load_config, safe_path, slug, write_new

STAGES = ('intent', 'spec', 'plan')


def digest(value):
    return hashlib.sha256(value).hexdigest()


def metadata_path(root, task):
    return safe_path(root, f'docs/tasks/{slug(task)}/task.json')


def skeleton(task):
    slug(task)
    return {'schema_version': 1, 'task_id': task,
            'artifacts': {s: f'docs/{s}/{task}/{s}.md' for s in STAGES},
            'acceptance_ids': [], 'change_scope': [], 'verification_map': {}, 'reviews': []}


def task_init(root, task, dry_run=False):
    load_config(root)
    path = metadata_path(root, task)
    value = skeleton(task)
    if dry_run:
        return {'task_id': task, 'path': str(path.relative_to(root)), 'exists': path.exists(), 'preview': value}
    if not write_new(root, str(path.relative_to(root)), json.dumps(value, ensure_ascii=False, indent=2) + '\n'):
        raise ValueError('任务元数据已存在，保留原文')
    return {'task_id': task, 'path': str(path.relative_to(root)), 'status': 'draft'}


def relative(value):
    if not isinstance(value, str) or not value or '\\' in value:
        return False
    p = PurePosixPath(value)
    return not p.is_absolute() and all(x not in ('', '.', '..') for x in value.rstrip('/').split('/')) and not any(c in value for c in '*?[]')


def validate_metadata(value, task, draft=False):
    keys = set(skeleton(task))
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError('task.json 字段不符合任务契约')
    if type(value['schema_version']) is not int or value['schema_version'] != 1 or value['task_id'] != task:
        raise ValueError('task.json schema_version/task_id 无效')
    if value['artifacts'] != skeleton(task)['artifacts']:
        raise ValueError('artifacts 必须使用当前任务的固定路径')
    ids = value['acceptance_ids']
    if not isinstance(ids, list) or (not ids and not draft) or any(not isinstance(x, str) or not re.fullmatch(r'AC-[0-9]{3,}', x) for x in ids) or len(set(ids)) != len(ids):
        raise ValueError('acceptance_ids 须为非空、唯一的 AC-001 格式数组')
    scope = value['change_scope']
    if not isinstance(scope, list) or (not scope and not draft) or any(not relative(x) or x.startswith('.git/') or x == '.git' for x in scope):
        raise ValueError('change_scope 须为项目内文件或以 / 结尾的目录数组')
    mapping = value['verification_map']
    if not isinstance(mapping, dict) or set(mapping) != set(ids):
        raise ValueError('verification_map 须覆盖全部验收项')
    if not isinstance(value['reviews'], list):
        raise ValueError('reviews 须为数组')
    for review in value['reviews']:
        required = {'stage', 'decision', 'actor_type', 'reviewer', 'timestamp', 'evidence', 'hashes'}
        if not isinstance(review, dict) or set(review) != required or review['stage'] not in STAGES or review['decision'] not in ('approve', 'request-changes') or review['actor_type'] != 'human':
            raise ValueError('审核记录字段无效')
        if any(not isinstance(review[x], str) or not review[x].strip() for x in ('reviewer', 'evidence', 'timestamp')):
            raise ValueError('审核记录缺少姓名、时间或来源')
        try:
            stamp = datetime.fromisoformat(review['timestamp'].replace('Z', '+00:00'))
            if stamp.tzinfo is None:
                raise ValueError('审核时间必须包含时区')
        except (ValueError, TypeError):
            raise ValueError('审核时间无效') from None
        if not isinstance(review['hashes'], dict) or any(k not in STAGES or not isinstance(v, str) or not re.fullmatch('[a-f0-9]{64}', v) for k, v in review['hashes'].items()):
            raise ValueError('审核哈希无效')
    return value


def inspect(root, task):
    config = load_config(root)
    slug(task)
    issues, texts, hashes = [], {}, {}
    metadata = None
    for stage, relative_path in skeleton(task)['artifacts'].items():
        try:
            path = safe_path(root, relative_path)
            raw = path.read_bytes()
            text = raw.decode('utf-8')
            hashes[stage] = digest(raw)
            texts[stage] = text
            if not text.strip() or re.search(r'\{\{[^}]+\}\}|\[YYYY-MM-DD\]|待填写|描述观察到的结果和验证方法|每一步注明改动位置与验收方式', text):
                issues.append({'code': 'draft', 'message': f'{stage} 尚有模板占位或空正文'})
        except (OSError, ValueError, UnicodeError) as error:
            issues.append({'code': 'artifact', 'message': f'{stage}: {error}'})
    try:
        metadata = validate_metadata(json.loads(metadata_path(root, task).read_text(encoding='utf-8')), task)
    except (OSError, ValueError, TypeError) as error:
        issues.append({'code': 'metadata', 'message': str(error)})
    for stage, previous in (('spec', 'intent'), ('plan', 'spec')):
        if stage in texts:
            expected = safe_path(root, skeleton(task)['artifacts'][previous])
            parent = safe_path(root, skeleton(task)['artifacts'][stage]).parent
            links = re.findall(r'\[[^\]]*\]\(([^)]+)\)', texts[stage])
            valid = any(not re.match(r'^[a-zA-Z]+:', link) and (parent / link).resolve() == expected.resolve() for link in links)
            if not valid:
                issues.append({'code': 'link', 'message': f'{stage} 未准确关联当前任务的 {previous}'})
    if metadata:
        for ac in metadata['acceptance_ids']:
            if any(not re.search(r'(?<![A-Z0-9-])' + re.escape(ac) + r'(?![A-Z0-9-])', texts.get(s, '')) for s in STAGES):
                issues.append({'code': 'acceptance', 'message': f'{ac} 未在全部产物中对应'})
            checks = metadata['verification_map'][ac]
            if not isinstance(checks, list) or not checks or any(not isinstance(x, str) or x not in config['commands'] or not config['commands'][x].strip() for x in checks):
                issues.append({'code': 'mapping', 'message': f'{ac} 未映射到已配置检查'})
    if metadata:
        plan = texts.get('plan', '')
        for path in metadata['change_scope']:
            if path not in plan:
                issues.append({'code': 'plan-contract', 'message': f'plan 未列出范围：{path}'})
        for names in metadata['verification_map'].values():
            if isinstance(names, list):
                for name in names:
                    if isinstance(name, str) and not re.search(r'(?<![A-Za-z0-9_-])' + re.escape(name) + r'(?![A-Za-z0-9_-])', plan):
                        issues.append({'code': 'plan-contract', 'message': f'plan 未列出检查：{name}'})
    structural = bool(issues)
    stale = False
    if metadata and config['collaboration']['require_human_review']:
        reviewers = config['collaboration']['reviewers']
        for index, stage in enumerate(STAGES):
            records = [r for r in metadata['reviews'] if r['stage'] == stage]
            current = records[-1] if records else None
            expected_hashes = {s: hashes.get(s) for s in STAGES[:index + 1]}
            if current and current['hashes'] != expected_hashes:
                stale = True
                issues.append({'code': 'review-stale', 'message': f'{stage} 审核依赖已变化'})
            elif not current or current['decision'] != 'approve' or (reviewers and current['reviewer'] not in reviewers):
                issues.append({'code': 'review-required', 'message': f'{stage} 缺少当前内容的人工审核记录'})
    state = 'draft' if structural else ('stale' if stale else ('review-required' if issues else 'ready'))
    return {'task_id': task, 'status': state, 'issues': issues, 'artifact_hashes': hashes, 'metadata': metadata}


def record_review(root, task, stage, reviewer, decision, evidence):
    reviewer, evidence = reviewer.strip(), evidence.strip()
    if stage not in STAGES or decision not in ('approve', 'request-changes') or not reviewer or not evidence:
        raise ValueError('审核阶段、结论、姓名与来源均须有效')
    config = load_config(root)
    allowed = config['collaboration']['reviewers']
    if allowed and reviewer not in allowed:
        raise ValueError('审核人不在配置名单内')
    value = validate_metadata(json.loads(metadata_path(root, task).read_text(encoding='utf-8')), task, draft=True)
    hashes = {}
    for current in STAGES[:STAGES.index(stage) + 1]:
        path = safe_path(root, skeleton(task)['artifacts'][current])
        raw = path.read_bytes()
        text = raw.decode('utf-8')
        if not text.strip() or re.search(r'\{\{[^}]+\}\}|待填写|\[YYYY-MM-DD\]', text):
            raise ValueError(f'{current} 尚有模板占位或空正文')
        if current != 'intent':
            previous = STAGES[STAGES.index(current) - 1]
            expected = safe_path(root, skeleton(task)['artifacts'][previous])
            links = re.findall(r'\[[^\]]*\]\(([^)]+)\)', text)
            if not any(not re.match(r'^[a-zA-Z]+:', link) and (path.parent / link).resolve() == expected.resolve() for link in links):
                raise ValueError(f'{current} 未准确关联当前任务的 {previous}')
        hashes[current] = digest(raw)
    record = {'stage': stage, 'decision': decision, 'actor_type': 'human', 'reviewer': reviewer,
              'timestamp': datetime.now(timezone.utc).isoformat(), 'evidence': evidence, 'hashes': hashes}
    value['reviews'].append(record)
    from .evidence import atomic_json
    atomic_json(root, str(metadata_path(root, task).relative_to(root)), value)
    return {'task_id': task, 'record': record, 'notice': '仅记录已发生的人工审核，不认证身份或验证外部来源'}
