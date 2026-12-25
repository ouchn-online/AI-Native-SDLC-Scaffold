from datetime import datetime, timezone
import json
import re
import uuid

from .common import load_config, safe_path, slug, write_new


STAGES = ('intent', 'spec', 'plan')


def artifact(root, stage, name):
    return safe_path(root, f'docs/{stage}/{name}/{stage}.md')


def create(root, stage, name):
    load_config(root)
    slug(name)
    target = artifact(root, stage, name)
    if target.exists():
        raise ValueError(f'产物已存在，保留原文：{target}')
    previous = STAGES[STAGES.index(stage) - 1] if stage != 'intent' else None
    if previous and not artifact(root, previous, name).is_file():
        raise ValueError(f'请先创建并审阅 {previous}.md')
    title = name.replace('-', ' ').title()
    content = safe_path(root, f'docs/templates/{stage}-template.md').read_text(encoding='utf-8')
    content = content.replace('{{TASK_TITLE}}', title)
    content = re.sub(r'\[功能[^\]]*名称\]', title, content)
    content = content.replace('[YYYY-MM-DD]', datetime.now(timezone.utc).date().isoformat())
    if previous:
        content = content.replace(f'[链接到对应的 {previous}.md]', f'../../{previous}/{name}/{previous}.md')
    write_new(root, str(target.relative_to(root)), content)
    from .artifacts import skeleton
    write_new(root, f'docs/tasks/{name}/task.json', json.dumps(skeleton(name), ensure_ascii=False, indent=2) + '\n')
    write_new(root, f'docs/tasks/{name}/progress.md',
              f'# {title} 任务进度\n\n## 当前阶段\n需求草稿\n\n## 已完成\n- 创建任务记录\n\n## 关键决策\n\n## 验证证据\n\n## 下一步\n填写并审阅 intent.md。\n')
    print(f'已创建草稿：{target}；文件存在不代表已批准，请更新任务进度。')


def status(root, name):
    from .workflow import show_status
    return show_status(root, name)


def alert(root, title, description):
    name = re.sub(r'[^a-z0-9]+', '-', title.lower())[:50].strip('-') or 'incident'
    if artifact(root, 'intent', name).exists():
        name += '-' + uuid.uuid4().hex[:8]
    create(root, 'intent', name)
    path = artifact(root, 'intent', name)
    with path.open('a', encoding='utf-8') as stream:
        stream.write(f'\n## 告警观察记录\n\n标题：{title}\n\n现象：{description}\n\n只记录观察，不推断根因；等待人工审阅。\n')
    print('仅生成本地 Draft；未调用模型、提交、推送或创建 PR。')
