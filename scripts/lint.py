#!/usr/bin/env python3
"""Validate Python/Bash syntax and flag unused imports without dependencies or bytecode."""
import ast
from pathlib import Path
import subprocess
import sys


def unused_imports(tree):
    imported = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported[(alias.asname or alias.name).split('.')[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                imported[alias.asname or alias.name] = node.lineno
    used = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    return sorted((line, name) for name, line in imported.items() if name not in used)


def main():
    root = Path(__file__).resolve().parents[1]
    files = [path for folder in ('scripts', 'tests', '.claude') for path in (root / folder).rglob('*') if path.suffix in ('.py', '.sh')]
    problems = []
    for path in files:
        if path.suffix == '.py':
            tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
            if path.name != '__init__.py':
                problems += [f'{path.relative_to(root)}:{line} 未使用的导入：{name}' for line, name in unused_imports(tree)]
        else:
            subprocess.run(['bash', '-n', str(path)], check=True)
    if problems:
        print('\n'.join(problems), file=sys.stderr)
        return 1
    print(f'语法检查通过：{len(files)} 个 Python/Bash 文件。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
