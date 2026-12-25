#!/usr/bin/env python3
"""Keep legacy checks in warn mode; enforce explicit task verification in CI."""
import argparse
import os
from pathlib import Path
import sys

from sdlc_core.checks import check
from sdlc_core.common import git, load_config, slug
from sdlc_core.workflow import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='.')
    parser.add_argument('--event', choices=('pull_request', 'push'), required=True)
    parser.add_argument('--base', required=True)
    parser.add_argument('--head', required=True)
    parser.add_argument('--task', default=os.environ.get('SDLC_TASK', ''))
    args = parser.parse_args()
    root = Path(args.root).resolve()
    try:
        config = load_config(root)
        if config['workflow']['mode'] == 'warn':
            print('workflow.mode=warn：运行既有业务检查；启用 enforce 后要求 SDLC_TASK')
            check(root, 'all')
            return 0
        if not args.task:
            raise ValueError('enforce 模式必须显式配置 SDLC_TASK')
        slug(args.task)
        base = args.base
        if not base or set(base) == {'0'}:
            base = 'empty-tree'
        elif args.event == 'pull_request':
            base = git(root, 'merge-base', base, args.head)
        report = verify(root, args.task, base, args.head)
        print(f"任务 {args.task}: {report['status']}")
        for issue in report['issues']:
            print(issue['message'], file=sys.stderr)
        return int(report['status'] != 'verified')
    except (OSError, ValueError, KeyError) as error:
        print(f'CI 验证失败：{error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
