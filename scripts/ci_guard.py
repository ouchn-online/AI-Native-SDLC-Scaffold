#!/usr/bin/env python3
"""Check PR changes since the common ancestor, or actual pushed changes."""
import argparse
from pathlib import Path
import subprocess
import sys

from sdlc_core.checks import guard
from sdlc_core.common import empty_tree, git


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='.')
    parser.add_argument('--event', choices=('pull_request', 'push'), required=True)
    parser.add_argument('--base', required=True)
    parser.add_argument('--head', required=True)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    try:
        base = args.base
        if not base or set(base) == {'0'}:
            base = empty_tree(root)
        elif args.event == 'pull_request':
            base = git(root, 'merge-base', base, args.head)
        guard(root, base, args.head)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'CI 改动检查失败：{error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
