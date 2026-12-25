"""Local Markdown knowledge with source fingerprints and optimistic, locked writes."""
from contextlib import contextmanager
import fnmatch
import hashlib
import json
import os
import re
import stat
import tempfile

from .common import load_config, safe_path, slug
from .evidence import atomic_json, now

PREFIX = 'docs/knowledge'
KINDS = ('decision', 'constraint', 'reference')
STATUSES = ('draft', 'active', 'archived')
MAX_BYTES = 1024 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def paths(root, name):
    slug(name)
    return (safe_path(root, f'{PREFIX}/{name}.md'), safe_path(root, f'{PREFIX}/{name}.json'))


def source_path(root, relative):
    if not isinstance(relative, str) or not relative or relative.startswith('/') or '\\' in relative or any(p in ('', '.', '..') for p in relative.split('/')):
        raise ValueError('来源必须是项目内相对文件路径')
    parts = relative.casefold().split('/')
    if any(p in ('.git', '.history', '.ssh', '.aws', '.azure', '.kube', '.gcloud') for p in parts) or relative.casefold().startswith('.ai-sdlc/reports/'):
        raise ValueError('Git 元数据、历史与运行报告不能作为知识来源')
    if any(fnmatch.fnmatchcase(parts[-1], p) for p in ('.env', '.env.*', '*.pem', '*.key', 'credentials.json', 'secrets.yaml', 'secrets.yml', 'id_rsa', 'id_ed25519', '*.p12', '*.pfx', '.netrc', '.npmrc', '.pypirc', 'credentials', 'id_dsa', 'id_ecdsa')):
        raise ValueError('敏感文件不能作为知识来源或正文输入')
    return safe_path(root, relative)



def read_regular(path, limit=MAX_BYTES):
    flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_NOFOLLOW', 0)
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('知识输入必须是普通文件：' + str(path))
        if info.st_size > limit:
            raise ValueError('知识文件超过 1 MiB')
        value = stream.read(limit + 1)
        if len(value) > limit:
            raise ValueError('知识文件超过 1 MiB')
        return value


def hash_regular(path):
    flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_NOFOLLOW', 0)
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('知识来源必须是普通文件')
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
        return digest.hexdigest()


def check_metadata_size(value):
    if len((json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()) > MAX_BYTES:
        raise ValueError('知识元数据超过 1 MiB，未修改正文或历史；请先整理历史记录')


def source_hashes(root, sources, own=None):
    if not sources or len(set(sources)) != len(sources):
        raise ValueError('至少提供一个不重复的来源')
    result = []
    for relative in sources:
        path = source_path(root, relative)
        if own and path in paths(root, own):
            raise ValueError('知识不能依赖自己的正文或元数据')
        if not path.is_file():
            raise ValueError('知识来源缺失：' + relative)
        result.append({'path': relative, 'sha256': hash_regular(path)})
    return result


def content_from(root, relative):
    path = source_path(root, relative)
    text = read_regular(path).decode('utf-8').strip()
    if not text:
        raise ValueError('正文不能为空')
    return text


@contextmanager
def writer(root):
    path = safe_path(root, '.ai-sdlc/reports/locks/memory.lock')
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError('知识写入被占用；若进程已中断，请维护者确认后清理 memory.lock') from None
    try:
        os.write(fd, f'pid={os.getpid()}\n'.encode())
        yield
    finally:
        os.close(fd)
        path.unlink()


def atomic_text(root, relative, text):
    path = safe_path(root, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, prefix='.write-', delete=False) as stream:
            temporary = stream.name
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def render(name, title, kind, body):
    return ('---\ntitle: ' + json.dumps(title, ensure_ascii=False) + '\ntype: note\npermalink: ' + name + '\ntags: [sdlc, ' + kind + ']\n---\n\n' + body.strip() + '\n')


def read_note(root, name):
    md, meta = paths(root, name)
    raw, meta_raw = read_regular(md), read_regular(meta)
    value = json.loads(meta_raw)
    required = {'schema_version', 'id', 'title', 'kind', 'status', 'revision', 'document_sha256', 'sources', 'history'}
    if not isinstance(value, dict) or set(value) != required or type(value['schema_version']) is not int or value['schema_version'] != 1 or value['id'] != name or value['kind'] not in KINDS or value['status'] not in STATUSES:
        raise ValueError('知识元数据契约无效：' + name)
    if not isinstance(value['title'], str) or not value['title'].strip() or type(value['revision']) is not int or value['revision'] < 1 or not isinstance(value['history'], list):
        raise ValueError('知识标题、版本或历史无效')
    if not isinstance(value['document_sha256'], str) or not re.fullmatch('[a-f0-9]{64}', value['document_sha256']) or not isinstance(value['sources'], list) or not value['sources']:
        raise ValueError('知识文档哈希或来源无效')
    problems = []
    seen = set()
    for source in value['sources']:
        if not isinstance(source, dict) or set(source) != {'path', 'sha256'} or not isinstance(source['sha256'], str) or not re.fullmatch('[a-f0-9]{64}', source['sha256']):
            raise ValueError('知识来源条目无效')
        path = source_path(root, source['path'])
        if source['path'] in seen or path in (md, meta):
            raise ValueError('知识来源重复或自引用')
        seen.add(source['path'])
        if not path.is_file() or hash_regular(path) != source['sha256']:
            problems.append(source['path'])
    freshness = 'changed' if sha(raw) != value['document_sha256'] else ('stale' if problems else 'fresh')
    return dict(value, path=str(md.relative_to(root)), metadata_path=str(meta.relative_to(root)),
                content=raw.decode('utf-8'), sha256=sha(raw + b'\0' + meta_raw), freshness=freshness, stale_sources=problems)


def create(root, name, title, kind, sources, content_file):
    load_config(root)
    if kind not in KINDS or not title.strip() or '\n' in title:
        raise ValueError('知识分类或标题无效')
    with writer(root):
        md, meta = paths(root, name)
        if md.exists() or meta.exists():
            raise ValueError('知识已存在，拒绝覆盖')
        records = source_hashes(root, sources, name)
        text = render(name, title, kind, content_from(root, content_file))
        if len(text.encode()) > MAX_BYTES:
            raise ValueError('知识正文超过 1 MiB')
        value = {'schema_version': 1, 'id': name, 'title': title, 'kind': kind, 'status': 'draft', 'revision': 1,
                 'document_sha256': sha(text.encode()), 'sources': records,
                 'history': [{'time': now(), 'action': 'create', 'kind': 'decision', 'summary': '显式创建知识草稿', 'revision': 1, 'sources': records, 'document_sha256': sha(text.encode())}]}
        check_metadata_size(value)
        atomic_text(root, str(md.relative_to(root)), text)
        atomic_json(root, str(meta.relative_to(root)), value)
        return read_note(root, name)


def mutate(root, name, action, expected, content_file=None, summary=None, sources=None):
    load_config(root)
    with writer(root):
        current = read_note(root, name)
        if expected != current['sha256']:
            raise ValueError('知识版本冲突，请重新读取后审阅')
        md, meta = paths(root, name)
        value = {k: current[k] for k in ('schema_version', 'id', 'title', 'kind', 'status', 'revision', 'document_sha256', 'sources', 'history')}
        if action in ('update', 'reverse'):
            if not summary or not summary.strip():
                raise ValueError('知识更新必须说明原因')
            records = source_hashes(root, sources or [s['path'] for s in value['sources']], name)
            text = render(name, value['title'], value['kind'], content_from(root, content_file))
            if len(text.encode()) > MAX_BYTES:
                raise ValueError('知识正文超过 1 MiB')
            historical = f'{PREFIX}/.history/{name}/{current["revision"]}.md'
            if safe_path(root, historical).exists():
                raise ValueError('历史版本已存在，先检查上次中断的写入；未覆盖历史')
            value.update(status='draft', document_sha256=sha(text.encode()), sources=records)
        elif action == 'activate':
            if current['freshness'] != 'fresh':
                raise ValueError('知识正文或来源已变化，先更新并审阅')
            value['status'] = 'active'
        elif action == 'archive':
            value['status'] = 'archived'
        else:
            raise ValueError('未知知识变更操作')
        value['revision'] += 1
        value['history'].append({'time': now(), 'action': action, 'summary': summary or action, 'kind': 'reversal' if action == 'reverse' else ('decision' if action == 'update' else 'note'), 'revision': value['revision'], 'before_document_sha256': sha(current['content'].encode()), 'before_recorded_sha256': current['document_sha256'], 'before_freshness': current['freshness'], 'before_sources': current['sources'], 'document_sha256': value['document_sha256'], 'sources': value['sources']})
        check_metadata_size(value)
        if action in ('update', 'reverse'):
            atomic_text(root, historical, current['content'])
            atomic_text(root, str(md.relative_to(root)), text)
        atomic_json(root, str(meta.relative_to(root)), value)
        return read_note(root, name)
