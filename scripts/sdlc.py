#!/usr/bin/env python3
"""AI SDLC CLI: installation, task contracts, checks and local evidence."""
import argparse
import contextlib
import json
from pathlib import Path
import sys

from sdlc_core.analyze import analyze
from sdlc_core.artifacts import inspect, record_review, task_init
from sdlc_core.capabilities import archive
from sdlc_core.context import audit as audit_context
from sdlc_core.checks import check, doctor, guard
from sdlc_core.install import install
from sdlc_core.tasks import alert, create
from sdlc_core.workflow import show_status, task_status, verify


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='.', help='项目根目录，默认当前目录')
    sub = parser.add_subparsers(dest='command', required=True)
    init = sub.add_parser('init', help='接入项目')
    init.add_argument('scene', choices=('new', 'legacy'))
    init.add_argument('--dry-run', action='store_true')
    init.add_argument('--install-hooks', action='store_true')
    for name in ('intent', 'spec', 'plan', 'status', 'artifacts', 'task-init', 'verify'):
        child = sub.add_parser(name)
        child.add_argument('task')
        if name in ('status', 'artifacts', 'task-init', 'verify'):
            child.add_argument('--json', action='store_true')
        if name == 'task-init':
            child.add_argument('--dry-run', action='store_true')
        if name == 'status':
            child.add_argument('--verbose', action='store_true')
        if name == 'verify':
            child.add_argument('--base', required=True)
            child.add_argument('--head')
    child = sub.add_parser('record-review')
    child.add_argument('task')
    child.add_argument('stage', choices=('intent', 'spec', 'plan'))
    child.add_argument('--reviewer', required=True)
    child.add_argument('--decision', choices=('approve', 'request-changes'), required=True)
    child.add_argument('--evidence', required=True)
    child.add_argument('--json', action='store_true')
    child = sub.add_parser('check')
    child.add_argument('name', choices=('all', 'test', 'lint', 'security', 'build'), default='all', nargs='?')
    child.add_argument('--skip-unconfigured', action='store_true', help='跳过未配置的检查（用于轻量 pre-commit）')
    child = sub.add_parser('guard')
    child.add_argument('--staged', action='store_true')
    child.add_argument('--base')
    child.add_argument('--head', default='HEAD')
    sub.add_parser('doctor')
    child = sub.add_parser('context', help='校验老项目上下文的置信度标签与证据')
    child.add_argument('--gate', choices=('cutover',), help='切换放行：存在未解决缺口或待决策即失败')
    child.add_argument('--json', action='store_true')
    child = sub.add_parser('analyze', help='跨产物一致性、漂移与追溯矩阵')
    child.add_argument('task')
    child.add_argument('--base')
    child.add_argument('--strict', action='store_true')
    child.add_argument('--write', action='store_true', help='写出 docs/tasks/<task>/traceability.md')
    child.add_argument('--json', action='store_true')
    child = sub.add_parser('archive', help='把已验证任务的规格增量合并进活规格')
    child.add_argument('task')
    child.add_argument('--capability', required=True)
    child.add_argument('--dry-run', action='store_true')
    child.add_argument('--json', action='store_true')
    golden = sub.add_parser('golden', help='旧系统录制与新系统行为对照')
    ops = golden.add_subparsers(dest='golden_command', required=True)
    for op in ('record', 'compare'):
        item = ops.add_parser(op)
        item.add_argument('--base-url', required=True)
        item.add_argument('--label', default='old')
        item.add_argument('--json', action='store_true')
    item = ops.add_parser('diff')
    item.add_argument('first')
    item.add_argument('second')
    item.add_argument('--ignore', action='append', default=[])
    item.add_argument('--json', action='store_true')
    child = sub.add_parser('alert')
    child.add_argument('title')
    child.add_argument('description')
    for command in ('eval', 'alert-import', 'review-import'):
        child = sub.add_parser(command)
        child.add_argument('--json', action='store_true')
        if command == 'alert-import':
            child.add_argument('file')
        elif command == 'review-import':
            child.add_argument('task')
            child.add_argument('file')
    memory = sub.add_parser('memory', help='长期知识与任务上下文')
    commands = memory.add_subparsers(dest='memory_command', required=True)
    for operation in ('create', 'show', 'list', 'search', 'update', 'activate', 'archive', 'bind', 'unbind', 'context', 'timeline', 'append', 'reverse'):
        item = commands.add_parser(operation)
        item.add_argument('--json', action='store_true')
        if operation in ('create', 'show', 'update', 'activate', 'archive', 'timeline', 'append', 'reverse'):
            item.add_argument('id')
        if operation == 'create':
            item.add_argument('--title', required=True)
            item.add_argument('--kind', choices=('decision', 'constraint', 'reference'), required=True)
        if operation in ('create', 'update', 'reverse'):
            item.add_argument('--source', action='append', required=operation == 'create')
            item.add_argument('--content-file', required=True)
        if operation in ('update', 'activate', 'archive', 'append', 'reverse'):
            item.add_argument('--expected-sha256', required=True)
        if operation in ('update', 'reverse'):
            item.add_argument('--summary', required=True)
        if operation == 'append':
            item.add_argument('--kind', choices=('evidence', 'note'), required=True)
            item.add_argument('--summary', required=True)
            item.add_argument('--source', action='append')
        if operation == 'search':
            item.add_argument('query')
            item.add_argument('--limit', type=int, default=5)
        if operation in ('bind', 'unbind', 'context'):
            item.add_argument('task')
        if operation == 'bind':
            item.add_argument('ids', nargs='+')
        if operation == 'context':
            item.add_argument('--max-chars', type=int, default=12000)
    for operation in ('checkpoint', 'resume'):
        item = sub.add_parser(operation)
        item.add_argument('task')
        item.add_argument('--json', action='store_true')
        if operation == 'checkpoint':
            item.add_argument('--summary-file', required=True)
            item.add_argument('--next-step', required=True)
            item.add_argument('--blocker', action='append')
        else:
            item.add_argument('--max-chars', type=int, default=24000)
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    root = Path(args.root).expanduser().resolve()
    machine = getattr(args, 'json', False)
    result, exit_code = None, 0
    try:
        # Human command output is sent to stderr in JSON mode, including real
        # check output. stdout always remains a single JSON document.
        with contextlib.redirect_stdout(sys.stderr if machine else sys.stdout):
            if args.command == 'init':
                install(root, args.scene, args.dry_run, args.install_hooks)
            elif args.command in ('intent', 'spec', 'plan'):
                create(root, args.command, args.task)
            elif args.command == 'status':
                result = task_status(root, args.task) if machine else show_status(root, args.task, args.verbose)
            elif args.command == 'artifacts':
                result = inspect(root, args.task)
                exit_code = int(bool(result['issues']))
            elif args.command == 'task-init':
                result = task_init(root, args.task, args.dry_run)
            elif args.command == 'record-review':
                result = record_review(root, args.task, args.stage, args.reviewer, args.decision, args.evidence)
            elif args.command == 'verify':
                result = verify(root, args.task, args.base, args.head)
                exit_code = int(result['status'] not in ('verified', 'incomplete'))
            elif args.command in ('eval', 'alert-import', 'review-import'):
                from sdlc_core.extensions import evaluate_tools, import_incident, import_review
                if args.command == 'eval':
                    result = evaluate_tools(root, build_parser())
                    exit_code = int(result['status'] != 'passed')
                elif args.command == 'alert-import':
                    result = import_incident(root, args.file)
                else:
                    result = import_review(root, args.task, args.file)
                    exit_code = int(result['status'] != 'review-pass')
            elif args.command == 'memory':
                from sdlc_core import memory_store as store, memory_context as memory
                operation = args.memory_command
                if operation == 'create':
                    result = store.create(root, args.id, args.title, args.kind, args.source, args.content_file)
                elif operation == 'show':
                    store.load_config(root)
                    result = store.read_note(root, args.id)
                elif operation == 'list':
                    result = {'notes': memory.list_notes(root)}
                elif operation == 'search':
                    result = memory.search(root, args.query, args.limit)
                elif operation in ('update', 'activate', 'archive', 'reverse'):
                    result = store.mutate(root, args.id, operation, args.expected_sha256, getattr(args, 'content_file', None), getattr(args, 'summary', None), getattr(args, 'source', None))
                elif operation in ('timeline', 'append'):
                    from sdlc_core import memory_events
                    if operation == 'timeline':
                        result = memory_events.timeline(root, args.id)
                    else:
                        result = memory_events.append(root, args.id, args.kind, args.summary, args.expected_sha256, args.source)
                elif operation == 'bind':
                    result = memory.bind(root, args.task, args.ids)
                elif operation == 'unbind':
                    result = memory.unbind(root, args.task)
                else:
                    result = memory.context(root, args.task, args.max_chars)
            elif args.command in ('checkpoint', 'resume'):
                from sdlc_core import recovery
                if args.command == 'checkpoint':
                    result = recovery.checkpoint(root, args.task, args.summary_file, args.next_step, args.blocker)
                else:
                    result = recovery.resume(root, args.task, args.max_chars)
            elif args.command == 'check':
                check(root, args.name, args.skip_unconfigured)
            elif args.command == 'guard':
                if args.staged and args.base:
                    raise ValueError('--staged 与 --base 不能同时使用')
                guard(root, args.base, args.head)
            elif args.command == 'context':
                result = audit_context(root, args.gate == 'cutover')
                exit_code = int(result['status'] != 'ok')
                if not machine:
                    print(f"上下文校验：{result['status']}；已确认 {result['counts']['已确认']}、推断 {result['counts']['推断']}、缺口 {result['counts']['缺口']}、已决策 {result['counts']['已决策']}")
                    for issue in result['issues']:
                        print(f"- {issue['code']}: {issue['message']}")
                    result = None
            elif args.command == 'analyze':
                result = analyze(root, args.task, args.base, args.strict, args.write)
                exit_code = int(result['status'] != 'consistent')
                if not machine:
                    print(f"任务 {args.task}：{result['status']}")
                    for item in result['issues'] + result['warnings']:
                        print(f"- {item['code']}: {item['message']}")
                    result = None
            elif args.command == 'archive':
                result = archive(root, args.task, args.capability, args.dry_run)
            elif args.command == 'golden':
                from sdlc_core import golden as gm
                if args.golden_command == 'record':
                    result = gm.record(root, args.base_url, args.label)
                elif args.golden_command == 'compare':
                    result = gm.compare(root, args.base_url, args.label)
                    exit_code = int(result['status'] != 'passed')
                else:
                    result = gm.diff_files(root, args.first, args.second, args.ignore)
                    exit_code = int(result['status'] != 'match')
            elif args.command == 'alert':
                alert(root, args.title, args.description)
            else:
                doctor(root)
    except (OSError, ValueError, KeyError, TypeError) as error:
        if machine:
            result = {'status': 'failed', 'issues': [{'code': 'error', 'message': str(error)}]}
        else:
            print(f'错误：{error}', file=sys.stderr)
        exit_code = 1
    if machine or (result is not None and args.command != 'status'):
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
