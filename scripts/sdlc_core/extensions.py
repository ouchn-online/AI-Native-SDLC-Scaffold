"""Opt-in offline contracts and local observation/review ingestion."""
import contextlib
from datetime import datetime
import hashlib
import io
import json
import re
import shlex
import uuid

from .artifacts import metadata_path
from .checks import guard
from .common import git, load_config, safe_path, slug
from .evidence import atomic_json, now
from .review_protocol import validate


def read_object(root, relative):
    path = safe_path(root, relative)
    if path.stat().st_size > 1024 * 1024:
        raise ValueError('输入 JSON 超过 1 MiB，请提供精简的本地报告')
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError('输入必须为 JSON 对象')
    return value


def evaluate_tools(root, parser):
    load_config(root)
    issues, checked = [], 0
    files = set()
    for folder, pattern in (('.agents/skills', '*/SKILL.md'), ('.agents/agents', '*.md'), ('.claude/commands', '*.md')):
        files.update((root / folder).glob(pattern))
    for name in ('AGENTS.md', 'CLAUDE.md', 'CODEX.md', 'DSH.md'):
        path = root / name
        fallback = root / 'templates/tools' / name
        if path.is_file():
            files.add(path)
        elif fallback.is_file():
            files.add(fallback)
        elif not (root / 'templates/AGENTS.md').is_file():
            issues.append({'file': name, 'message': '缺少 AI 工具规则入口'})
    for required in ('intent-capture', 'spec-architect', 'plan-architect', 'secure-api-design', 'adversarial-review', 'verifier-loop'):
        path = root / f'.agents/skills/{required}/SKILL.md'
        if not path.is_file():
            issues.append({'file': str(path.relative_to(root)), 'message': '缺少技能入口'})
    for path in sorted(files):
        relative = str(path.relative_to(root))
        try:
            text = safe_path(root, relative).read_text(encoding='utf-8')
        except (OSError, ValueError) as error:
            issues.append({'file': relative, 'message': str(error)})
            continue
        checked += 1
        if path.name == 'SKILL.md' or '.claude/commands/' in relative:
            front = text.split('---', 2)
            if not text.startswith('---\n') or len(front) < 3 or not re.search(r'^description:\s*\S', front[1], re.M):
                issues.append({'file': relative, 'message': '缺少技能/命令 description 元数据'})
        for match in re.finditer(r'python3\s+scripts/sdlc\.py\s+([^\n`]+)', text):
            example = re.sub(r'<[^>]+>|\$ARGUMENTS', 'example', match.group(1)).strip()
            try:
                tokens = shlex.split(example)
                variants = tokens[0].split('|')
                for command in variants:
                    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                        parser.parse_args([command] + tokens[1:])
            except (ValueError, IndexError, SystemExit):
                issues.append({'file': relative, 'message': '无效 CLI 示例：' + example})
        for target in re.findall(r'`((?:docs/templates|scripts|\.ai-sdlc)/[A-Za-z0-9_./-]+\.[a-z]+)`', text):
            if not safe_path(root, target).is_file():
                issues.append({'file': relative, 'message': '引用文件不存在：' + target})
    return {'status': 'failed' if issues else 'passed', 'kind': 'offline-contracts', 'files_checked': checked, 'issues': issues,
            'notice': '验证入口、参数和文件契约；未调用模型，也不代表模型语义质量评测'}


def import_incident(root, relative):
    load_config(root)
    event = read_object(root, relative)
    fields = {'source', 'event_id', 'observed_at', 'title', 'description'}
    if set(event) != fields or any(not isinstance(event[x], str) or not event[x].strip() for x in fields):
        raise ValueError('告警须包含 source/event_id/observed_at/title/description 五个非空字符串')
    try:
        observed = datetime.fromisoformat(event['observed_at'].replace('Z', '+00:00'))
        if observed.tzinfo is None:
            raise ValueError('时间无时区')
    except ValueError:
        raise ValueError('observed_at 须为带时区的 ISO 8601 时间') from None
    identity = json.dumps([event['source'], event['event_id']], ensure_ascii=True).encode()
    task = 'incident-' + hashlib.sha256(identity).hexdigest()[:24]
    record_path = f'docs/tasks/{task}/incident.json'
    record = safe_path(root, record_path)
    if record.exists():
        if read_object(root, record_path) != event:
            raise ValueError('同来源与事件 ID 的内容冲突，请人工核对')
        if not safe_path(root, f'docs/intent/{task}/intent.md').is_file():
            raise ValueError('事件记录存在但需求缺失，请人工恢复')
        return {'task_id': task, 'status': 'existing', 'event_id': event['event_id']}
    from .tasks import create
    create(root, 'intent', task)
    intent = safe_path(root, f'docs/intent/{task}/intent.md')
    with intent.open('a', encoding='utf-8') as stream:
        stream.write('\n## 告警观察记录\n\n' + '\n'.join(f'{key}: {event[key]}' for key in ('source', 'event_id', 'observed_at', 'title', 'description')) + '\n\n只记录观察，不推断根因；等待人工分诊。\n')
    atomic_json(root, record_path, event)
    return {'task_id': task, 'status': 'created', 'event_id': event['event_id'], 'notice': '仅生成本地草稿，未发送外部消息'}


def import_review(root, task, relative):
    load_config(root)
    slug(task)
    if not metadata_path(root, task).is_file():
        raise ValueError('请先建立任务元数据')
    value = read_object(root, relative)
    core = validate({key: value.get(key) for key in ('verdict', 'findings')})
    ancestor, expected = value.get('ancestor'), value.get('diff_sha256')
    if not isinstance(ancestor, str) or not re.fullmatch(r'[a-f0-9]{40}|[a-f0-9]{64}', ancestor):
        raise ValueError('评审报告缺少有效 ancestor')
    guard(root, ancestor, working=True)
    diff = git(root, 'diff', ancestor, '--')
    if not diff or not isinstance(expected, str) or expected != hashlib.sha256(diff.encode()).hexdigest():
        raise ValueError('评审内容已过期或未绑定当前已跟踪 diff')
    result = dict(core, task_id=task, imported_at=now(), ancestor=ancestor, diff_sha256=expected,
                  input_kind='tracked-diff', model_context_verified=False,
                  notice='仅核对已跟踪 diff；不证明模型读取了当前任务，不替代真实测试或人工身份审核')
    result['status'] = 'review-pass' if core['verdict'] == 'pass' and not any(x['severity'] in ('critical', 'important') for x in core['findings']) else 'review-fail'
    path = f'.ai-sdlc/reports/tasks/{task}/reviews/{uuid.uuid4().hex}.json'
    atomic_json(root, path, result)
    result['report'] = path
    return result
