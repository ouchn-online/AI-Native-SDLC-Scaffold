#!/usr/bin/env python3
"""Validate the actual ref updates passed to Git's pre-push hook."""
from pathlib import Path
import subprocess
import sys

from sdlc_core.checks import guard
from sdlc_core.common import empty_tree, git


def main():
    try:
        root = Path(git(Path.cwd(), 'rev-parse', '--show-toplevel'))
        for line in sys.stdin:
            parts = line.split()
            if len(parts) != 4:
                raise ValueError('无效的 pre-push 引用输入')
            _, local_sha, _, remote_sha = parts
            if set(local_sha) == {'0'}:
                continue  # Deleted refs have no new code to inspect.
            base = remote_sha
            if set(remote_sha) == {'0'}:
                base = empty_tree(root)
            guard(root, base, local_sha)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'推送检查失败：{error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
