#!/usr/bin/env python3
"""Disposable new/legacy projects: real unittest, task evidence and stale recovery."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def demonstrate(source, project, scene):
    if scene == 'legacy':
        project.mkdir()
        subprocess.run(['git', '-C', str(project), 'init'], check=True, capture_output=True)
        (project / 'README.md').write_text('# Existing project\n')
    subprocess.run(['bash', str(source / f'scripts/init-{scene}.sh'), str(project)], check=True, stdout=subprocess.DEVNULL)
    if scene == 'legacy':
        assert (project / 'README.md').read_text() == '# Existing project\n'
    config_path = project / '.ai-sdlc/config.json'
    config = json.loads(config_path.read_text())
    config['commands']['test'] = 'python3 -m unittest discover -s tests -v'
    config['workflow'] = {'mode': 'enforce'}
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + '\n')
    cli = ['python3', str(project / 'scripts/sdlc.py')]
    for stage in ('intent', 'spec', 'plan'):
        subprocess.run(cli + [stage, 'hello-world'], cwd=project, check=True, stdout=subprocess.DEVNULL)
    (project / 'hello.py').write_text('def greeting(name):\n    return f"Hello, {name}!"\n')
    tests = project / 'tests'
    tests.mkdir()
    (tests / 'test_hello.py').write_text('import unittest\nfrom hello import greeting\n\nclass GreetingTests(unittest.TestCase):\n    def test_personal_greeting(self):\n        self.assertEqual(greeting("World"), "Hello, World!")\n')
    scope = ['scripts/', 'docs/', '.ai-sdlc/', '.agents/', '.claude/', '.github/', 'templates/', 'tests/', 'hello.py', 'AGENTS.md', 'CLAUDE.md', 'CODEX.md', 'DSH.md', 'README.md', 'Makefile', 'sdlc.mk', '.gitignore']
    (project / 'docs/intent/hello-world/intent.md').write_text('# 个性化问候\n\nAC-001：greeting("World") 返回 "Hello, World!"。\n')
    (project / 'docs/spec/hello-world/spec.md').write_text('# 方案\n[intent](../../intent/hello-world/intent.md)\n\nAC-001：hello.py 提供纯函数 greeting(name)，无外部依赖。\n')
    (project / 'docs/plan/hello-world/plan.md').write_text('# 计划\n[spec](../../spec/hello-world/spec.md)\n\nAC-001：实现纯函数，test 运行 unittest 验证精确输出。\n\n范围：' + ' '.join(scope) + '\n回退：删除本次新增函数。\n')
    meta_path = project / 'docs/tasks/hello-world/task.json'
    metadata = json.loads(meta_path.read_text())
    metadata.update(acceptance_ids=['AC-001'], change_scope=scope, verification_map={'AC-001': ['test']})
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + '\n')
    (project / 'docs/tasks/hello-world/progress.md').write_text('# 实现与计划已完成\n\n使用真实 unittest 验证 AC-001；下一步审阅交付。\n')
    body = project / 'docs/context/greeting-decision.md'
    body.parent.mkdir(parents=True, exist_ok=True)
    body.write_text('问候能力使用无外部依赖的纯函数，保持调用结果可重复验证。\n')
    def memory_json(*arguments):
        result = subprocess.run(cli + ['memory', *arguments, '--json'], cwd=project, capture_output=True, text=True, check=True)
        return json.loads(result.stdout)
    memory_json('create', 'pure-greeting', '--title', '纯函数问候策略', '--kind', 'decision', '--source', 'docs/spec/hello-world/spec.md', '--content-file', 'docs/context/greeting-decision.md')
    note = memory_json('show', 'pure-greeting')
    memory_json('activate', 'pure-greeting', '--expected-sha256', note['sha256'])
    memory_json('bind', 'hello-world', 'pure-greeting')
    assert '纯函数' in memory_json('context', 'hello-world')['content']
    subprocess.run(cli + ['doctor'], cwd=project, check=True)
    subprocess.run(cli + ['check', 'all'], cwd=project, check=True)
    result = subprocess.run(cli + ['verify', 'hello-world', '--base', 'empty-tree', '--json'], cwd=project, capture_output=True, text=True, check=True)
    report = json.loads(result.stdout)
    assert report['status'] == 'verified', report
    subprocess.run(cli + ['status', 'hello-world'], cwd=project, check=True)
    # A real input edit must invalidate the previous evidence.
    (project / 'hello.py').write_text((project / 'hello.py').read_text() + '\n')
    result = subprocess.run(cli + ['status', 'hello-world', '--json'], cwd=project, capture_output=True, text=True, check=True)
    assert json.loads(result.stdout)['status'] == 'stale'
    subprocess.run(cli + ['verify', 'hello-world', '--base', 'empty-tree'], cwd=project, check=True, stdout=subprocess.DEVNULL)
    spec = project / 'docs/spec/hello-world/spec.md'
    spec.write_text(spec.read_text() + '\n明确约束：不调用远端服务。\n')
    assert memory_json('show', 'pure-greeting')['freshness'] == 'stale'
    rejected = subprocess.run(cli + ['verify', 'hello-world', '--base', 'empty-tree', '--json'], cwd=project, capture_output=True, text=True)
    assert rejected.returncode != 0 and any(x['code'] == 'memory-stale' for x in json.loads(rejected.stdout)['issues'])
    note = memory_json('show', 'pure-greeting')
    memory_json('update', 'pure-greeting', '--expected-sha256', note['sha256'], '--content-file', 'docs/context/greeting-decision.md', '--summary', '演示者复核纯函数策略与新增约束一致')
    note = memory_json('show', 'pure-greeting')
    memory_json('activate', 'pure-greeting', '--expected-sha256', note['sha256'])
    memory_json('bind', 'hello-world', 'pure-greeting')
    subprocess.run(cli + ['verify', 'hello-world', '--base', 'empty-tree'], cwd=project, check=True, stdout=subprocess.DEVNULL)
    note = memory_json('show', 'pure-greeting')
    memory_json('append', 'pure-greeting', '--kind', 'evidence', '--summary', '演示者已复核当前方案', '--source', 'docs/spec/hello-world/spec.md', '--expected-sha256', note['sha256'])
    assert memory_json('timeline', 'pure-greeting')['events'][-1]['kind'] == 'evidence'
    memory_json('bind', 'hello-world', 'pure-greeting')
    handoff = project / 'docs/context/session-handoff.md'
    handoff.write_text('已实现并运行问候测试，知识来源已复核；最后重跑校验并交付。\n')
    saved = subprocess.run(cli + ['checkpoint', 'hello-world', '--summary-file', 'docs/context/session-handoff.md', '--next-step', '维护者审阅交付', '--json'], cwd=project, capture_output=True, text=True, check=True)
    checkpoint_id = json.loads(saved.stdout)['checkpoint_id']
    subprocess.run(cli + ['verify', 'hello-world', '--base', 'empty-tree'], cwd=project, check=True, stdout=subprocess.DEVNULL)
    restored = subprocess.run(cli + ['resume', 'hello-world', '--json'], cwd=project, capture_output=True, text=True, check=True)
    restored = json.loads(restored.stdout)
    assert restored['checkpoint']['checkpoint_id'] == checkpoint_id
    assert restored['current']['status'] == 'verified'
    assert not restored['changes']['workspace_changed']
    subprocess.run(cli + ['eval'], cwd=project, check=True, stdout=subprocess.DEVNULL)
    print(f'{scene} 演示通过：真实测试 → verified → 修改输入 stale → 重新验证；知识来源变化阻止验证，复核并重新绑定后恢复；追加决策证据、交接与新会话恢复通过；现有文件保留。')


def main():
    source = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix='ai-sdlc-demo-') as temporary:
        for scene in ('new', 'legacy'):
            demonstrate(source, Path(temporary) / scene, scene)
    print('演示完成，临时项目已清理；未调用真实模型或远端系统。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
