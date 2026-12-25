"""Context evidence, golden-master comparison, drift analysis and living specs."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE / 'scripts'))
from sdlc_core import capabilities, golden


class Base(unittest.TestCase):
    scene = 'legacy'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project with spaces'
        self.root.mkdir()
        subprocess.run(['git', '-C', str(self.root), 'init'], check=True, capture_output=True)
        result = subprocess.run(['python3', str(SOURCE / 'scripts/sdlc.py'), '--root', str(self.root), 'init', self.scene], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.cli = self.root / 'scripts/sdlc.py'
        self.config(commands={'test': 'true'})

    def run_cli(self, *args, ok=True):
        r = subprocess.run(['python3', str(self.cli), '--root', str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r

    def data(self, *args, ok=True):
        return json.loads(self.run_cli(*args, '--json', ok=ok).stdout)

    def config(self, **changes):
        p = self.root / '.ai-sdlc/config.json'
        value = json.loads(p.read_text())
        value.update(changes)
        p.write_text(json.dumps(value))

    def git(self, *args):
        r = subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def commit(self):
        self.git('add', '--', '.')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'fixture')
        return self.git('rev-parse', 'HEAD')

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')


class ContextTests(Base):
    def test_installed_context_template_is_valid(self):
        result = self.data('context')
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['counts']['已确认'], 0)

    def test_confirmed_requires_existing_evidence(self):
        self.write('src/Order.java', 'a\nb\nc\n')
        self.write('docs/context/notes.md', '- [已确认] 取消后回补库存。证据：`src/Order.java:2`\n- [推断] 可能四舍五入\n')
        self.assertEqual(self.data('context')['counts'], {'已确认': 1, '推断': 1, '缺口': 0, '已决策': 0})
        for bad in ('- [已确认] 没有证据\n', '- [已确认] 假路径。证据：`src/Nope.java:1`\n',
                    '- [已确认] 行号越界。证据：`src/Order.java:99`\n', '- [已确认] 越界。证据：`../outside.txt`\n'):
            self.write('docs/context/notes.md', bad)
            self.assertEqual(self.data('context', ok=False)['status'], 'invalid', bad)

    def test_external_evidence_and_decisions_need_sources(self):
        self.write('docs/context/notes.md', '- [已确认] 外部仓库。证据：`外部:old-repo@abc123:Svc.java`\n- [已决策] 保持旧行为。决策：张三\n')
        self.assertEqual(self.data('context')['status'], 'ok')
        self.write('docs/context/notes.md', '- [已决策] 没有决策人\n')
        self.assertEqual(self.data('context', ok=False)['status'], 'invalid')

    def test_cutover_gate_fails_on_open_gaps_and_pending_decisions(self):
        self.write('docs/context/notes.md', '- [缺口] 对账任务触发条件不明\n')
        self.assertEqual(self.data('context')['status'], 'ok')
        result = self.data('context', '--gate', 'cutover', ok=False)
        self.assertEqual(result['unresolved'][0]['kind'], '缺口')
        self.write('docs/context/notes.md', '| API-001 | a | b | 待决策 | | | 未开始 |\n')
        self.assertEqual(self.data('context', '--gate', 'cutover', ok=False)['unresolved'][0]['kind'], '待决策')
        self.write('docs/context/notes.md', '- [已决策] 关闭。决策：李四\n')
        self.assertEqual(self.data('context', '--gate', 'cutover', ok=False)['status'], 'invalid')

    def test_cutover_requires_completed_inventory_with_evidence(self):
        gate = ('context', '--gate', 'cutover')
        self.data(*gate, ok=False)
        row = '| API-001 | old | new | 保留 | | 行为对照 | 已验证 |\n'
        inventory = 'docs/context/migration-inventory.md'
        self.write(inventory, row)
        self.data(*gate, ok=False)
        self.write('docs/context/notes.md', '- [已确认] API-001 通过。证据：`README.md:1`\n')
        for bad in ('未开始', '进行中', ''):
            self.write(inventory, row.replace('已验证', bad))
            self.data(*gate, ok=False)
        self.write(inventory, row + row.replace('001', '002'))
        self.data(*gate, ok=False)
        self.write(inventory, row)
        self.assertEqual(self.data('context', '--gate', 'cutover')['status'], 'ok')
        self.write(inventory, row.replace('保留 | |', '修正 | 修复错误 |'))
        self.data(*gate, ok=False)
        self.write('docs/context/decision.md', '- [已决策] API-001 修复。决策：评审会\n')
        self.data(*gate)


class Handler(BaseHTTPRequestHandler):
    payload = {}

    def do_GET(self):
        body = json.dumps(self.payload.get(self.path, {'missing': True})).encode()
        self.send_response(200 if self.path in self.payload else 404)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def serve(payload):
    handler = type('H', (Handler,), {'payload': payload})
    server = HTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f'http://127.0.0.1:{server.server_port}'


class GoldenTests(Base):
    def cases(self, **extra):
        self.write('docs/context/golden/cases.json', json.dumps({'cases': [{'id': 'API-1', 'path': '/u/1'}, {'id': 'API-2', 'path': '/u/2'}],
                                                                 'ignore': ['$.data.updatedAt'], **extra}))

    def servers(self, new_name='Ann'):
        old, old_url = serve({'/u/1': {'data': {'name': 'Ann', 'updatedAt': 1}}, '/u/2': {'data': {'n': 1}}})
        new, new_url = serve({'/u/1': {'data': {'name': new_name, 'updatedAt': 999}}, '/u/2': {'data': {'n': 1}}})
        for server in (old, new):
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
        return old_url, new_url

    def test_record_compare_ignores_noise_and_detects_difference(self):
        self.cases()
        old, new = self.servers()
        recorded = self.data('golden', 'record', '--base-url', old)
        self.assertEqual(recorded['count'], 2)
        self.assertEqual(self.data('golden', 'compare', '--base-url', new)['status'], 'passed')
        old2, new2 = self.servers('Bob')
        result = self.data('golden', 'compare', '--base-url', new2, ok=False)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['results'][0]['diffs'][0]['path'], '$.body.data.name')
        self.assertTrue((self.root / result['report']).is_file())
        for value in ('Ann', 'Bob'):
            self.assertNotIn(value, json.dumps(result))
            self.assertNotIn(value, (self.root / result['report']).read_text())

    def test_accepted_differences_need_a_reason(self):
        self.cases()
        old, _ = self.servers()
        self.data('golden', 'record', '--base-url', old)
        _, new = self.servers('Bob')
        self.write('docs/context/golden/accepted.json', json.dumps({'API-1': {'$.body.data.name': ''}}))
        self.assertEqual(self.data('golden', 'compare', '--base-url', new, ok=False)['status'], 'failed')
        self.write('docs/context/golden/accepted.json', json.dumps({'API-1': {'$.body.data.name': '清单 API-001 修正'}}))
        result = self.data('golden', 'compare', '--base-url', new)
        self.assertEqual(result['results'][0]['status'], 'accepted')

    def test_unsafe_methods_credentials_and_missing_baseline_are_rejected(self):
        self.write('docs/context/golden/cases.json', json.dumps({'cases': [{'id': 'W', 'method': 'POST', 'path': '/x'}]}))
        self.assertIn('safe', self.run_cli('golden', 'record', '--base-url', 'http://127.0.0.1:9', ok=False).stderr)
        self.write('docs/context/golden/cases.json', json.dumps({'cases': [{'id': 'A', 'path': '/u/1', 'headers': {'Authorization': 'Bearer ${ENV:SDLC_MISSING_TOKEN}'}}]}))
        old, _ = self.servers()
        self.assertIn('环境变量未设置', self.run_cli('golden', 'record', '--base-url', old, ok=False).stderr)
        self.cases()
        self.assertIn('缺少旧系统录制', self.run_cli('golden', 'compare', '--base-url', old, ok=False).stderr)

    def test_diff_files_compares_exported_json(self):
        self.write('a.json', json.dumps([{'id': 1, 'at': 'x'}]))
        self.write('b.json', json.dumps([{'id': 1, 'at': 'y'}]))
        self.assertEqual(self.data('golden', 'diff', 'a.json', 'b.json', '--ignore', '$[*].at')['status'], 'match')
        result = self.data('golden', 'diff', 'a.json', 'b.json', ok=False)
        self.assertEqual(result['diffs'], [{'path': '$.body[0].at'}])

    def test_redaction_before_storage_and_comparison(self):
        self.cases(redact=['$.users[*].home'])
        def response(name):
            return {'status': 200, 'headers': {'set-cookie': 'private-cookie'},
                    'body': {'users': [{'home': name, 'mobilePhone': name, 'access_token': name, 'idCard': name}],
                             'data': {'updatedAt': 'private-time', 'n': 5, '手机号': name, '密码': name, 'bankCardNo': name}}}
        with patch.object(golden, 'fetch', return_value=response('private-user')):
            result = golden.record(self.root, 'https://example.invalid')
        for file in result['files']:
            raw = (self.root / file).read_text()
            self.assertNotIn('private-', raw)
            self.assertNotIn('updatedAt', raw)
            self.assertIn('"n": 5', raw)
            self.assertIn('"home"', raw)
            self.git('check-ignore', file)
        with patch.object(golden, 'fetch', return_value=response('changed')):
            self.assertEqual(golden.compare(self.root, 'https://example.invalid')['status'], 'passed')

    def test_baseline_is_atomic_and_bound_to_cases(self):
        self.cases()
        url = 'https://example.invalid'
        ok = {'status': 200, 'headers': {}, 'body': {'v': 1}}
        with patch.object(golden, 'fetch', return_value=ok):
            result = golden.record(self.root, url)
        path = self.root / result['files'][0]
        before = path.read_bytes()
        with patch.object(golden, 'fetch', side_effect=[dict(ok, body={'v': 2}), {'error': 'offline'}]):
            with self.assertRaises(ValueError):
                golden.record(self.root, url)
        self.assertEqual(before, path.read_bytes())
        with patch.object(golden, 'fetch', return_value=ok) as fetch:
            self.cases(redact=['$.v'])
            with self.assertRaises(ValueError):
                golden.compare(self.root, url)
            self.cases()
            path.write_bytes(before.replace(b'"v": 1', b'"v": 2'))
            with self.assertRaises(ValueError):
                golden.compare(self.root, url)
            fetch.assert_not_called()

    def test_unsafe_recording_inputs_fail_closed(self):
        self.cases(redact=['$..email'])
        with patch.object(golden, 'fetch', return_value={'body': 'private', 'headers': {}, 'status': 200}):
            with self.assertRaises(ValueError):
                golden.record(self.root, 'https://example.invalid')
            self.cases()
            with self.assertRaises(ValueError):
                golden.record(self.root, 'https://example.invalid')


class TaskTests(Base):
    scene = 'new'

    def make_task(self, delta=''):
        for stage in ('intent', 'spec', 'plan'):
            self.run_cli(stage, 'feature')
            previous = {'spec': 'intent', 'plan': 'spec'}.get(stage)
            link = f'[up](../../{previous}/feature/{previous}.md)\n' if previous else ''
            extra = '\n范围：src/ docs/ tests/ .ai-sdlc/config.json；检查：test。\n' if stage == 'plan' else (delta if stage == 'spec' else '')
            self.write(f'docs/{stage}/feature/{stage}.md', f'# {stage}\n{link}\nAC-001: value is ok.\n{extra}')
        p = self.root / 'docs/tasks/feature/task.json'
        meta = json.loads(p.read_text())
        meta.update(acceptance_ids=['AC-001'], change_scope=['src/', 'docs/', 'tests/', '.ai-sdlc/config.json'], verification_map={'AC-001': ['test']})
        p.write_text(json.dumps(meta))
        self.write('src/value.txt', 'ok')
        self.config(workflow={'mode': 'enforce'})
        return self.commit()

    def test_analyze_reports_orphans_dangling_references_and_traceability(self):
        self.make_task()
        self.assertEqual(self.data('analyze', 'feature')['status'], 'consistent')
        self.assertEqual(self.data('analyze', 'feature')['warnings'][0]['code'], 'untraced-ac')
        self.write('tests/test_value.py', '# covers AC-001\n')
        result = self.data('analyze', 'feature', '--write')
        self.assertEqual(result['matrix']['AC-001'], ['tests/test_value.py'])
        self.assertIn('AC-001', (self.root / 'docs/tasks/feature/traceability.md').read_text())
        spec = self.root / 'docs/spec/feature/spec.md'
        spec.write_text(spec.read_text() + '\nAC-009 额外验收，修改 `lib/gone/Missing.java`。\n')
        result = self.data('analyze', 'feature', ok=False)
        codes = {i['code'] for i in result['issues']}
        self.assertEqual(result['status'], 'drift')
        self.assertEqual(codes, {'orphan-ac', 'dangling-reference'})

    def test_analyze_strict_turns_warnings_into_failures(self):
        self.make_task()
        self.assertEqual(self.data('analyze', 'feature', '--strict', ok=False)['issues'][0]['code'], 'untraced-ac')

    def test_trace_separates_mentions_from_current_checks(self):
        base = self.make_task()
        self.write('src/value.txt', 'AC-001')
        self.assertEqual(self.data('analyze', 'feature', '--strict', ok=False)['issues'][0]['code'], 'no-test-reference')
        self.write('tests/test_value.py', '# AC-001\n')
        self.data('verify', 'feature', '--base', base)
        evidence = self.data('analyze', 'feature')['evidence']['AC-001']
        self.assertEqual(evidence['test_files'], ['tests/test_value.py'])
        self.assertEqual(evidence['passed_checks'], ['test'])
        self.write('src/value.txt', 'changed')
        self.assertEqual(self.data('analyze', 'feature')['evidence']['AC-001']['passed_checks'], [])

    def test_invalid_mapping_reports_drift(self):
        self.make_task()
        path = self.root / 'docs/tasks/feature/task.json'
        task = json.loads(path.read_text())
        task['verification_map']['AC-001'] = None
        path.write_text(json.dumps(task))
        result = self.data('analyze', 'feature', ok=False)
        self.assertIn('mapping', {issue['code'] for issue in result['issues']})

    def test_archive_preserves_history_and_resumes_after_marker_failure(self):
        path = self.root / 'docs/capabilities/demo/spec.md'
        with patch('sdlc_core.workflow.task_status', return_value={'status': 'verified'}):
            for task, delta in [('first', '新增\n- REQ-001：甲\n- REQ-002：乙'), ('second', '移除\n- REQ-002：停用')]:
                self.write(f'docs/spec/{task}/spec.md', '## 规格增量\n### ' + delta)
                capabilities.archive(self.root, task, 'demo')
            self.write('docs/spec/third/spec.md', '## 规格增量\n### 新增\n- REQ-003：丙')
            write = capabilities.atomic_json
            def interrupt(root, name, data):
                if name.endswith('/archived.json'):
                    raise OSError('interrupted')
                write(root, name, data)
            with patch.object(capabilities, 'atomic_json', side_effect=interrupt), self.assertRaises(OSError):
                capabilities.archive(self.root, 'third', 'demo')
        capabilities.archive(self.root, 'third', 'demo')
        live = path.read_text()
        self.assertIn('甲（来源：first', live)
        self.assertIn('移除原因：停用', live)
        self.assertEqual(live.count('third：新增'), 1)
        self.assertTrue((self.root / 'docs/tasks/third/archived.json').is_file())

    def test_archive_merges_delta_once_and_requires_verified(self):
        delta = '\n## 规格增量\n### 新增\n- REQ-001：用户可按手机号搜索\n- REQ-002：搜索结果最多 50 条\n'
        base = self.make_task(delta)
        self.assertIn('verified', self.run_cli('archive', 'feature', '--capability', 'user-search', ok=False).stderr)
        self.assertEqual(self.data('verify', 'feature', '--base', base)['status'], 'verified')
        preview = self.data('archive', 'feature', '--capability', 'user-search', '--dry-run')
        self.assertEqual(preview['requirements'], 2)
        self.assertFalse((self.root / 'docs/capabilities').exists())
        self.data('archive', 'feature', '--capability', 'user-search')
        live = (self.root / 'docs/capabilities/user-search/spec.md').read_text()
        self.assertIn('REQ-001：用户可按手机号搜索（来源：feature', live)
        self.assertIn('## 变更记录', live)
        self.assertIn('已归档', self.run_cli('archive', 'feature', '--capability', 'user-search', ok=False).stderr.replace('该任务已归档', '已归档'))

    def test_archive_rejects_missing_delta_and_conflicting_changes(self):
        base = self.make_task('\n## 规格增量\n无\n')
        self.data('verify', 'feature', '--base', base)
        self.assertIn('规格增量', self.run_cli('archive', 'feature', '--capability', 'c', ok=False).stderr)
        self.write('docs/spec/feature/spec.md', (self.root / 'docs/spec/feature/spec.md').read_text().replace('无\n', '### 修改\n- REQ-009：不存在的需求\n'))
        self.data('verify', 'feature', '--base', base)
        self.assertIn('REQ-009', self.run_cli('archive', 'feature', '--capability', 'c', ok=False).stderr)


class SlimRulesTests(unittest.TestCase):
    def test_shared_rules_stay_small(self):
        for name, limit in (('templates/AGENTS.md', 3000), ('templates/tools/CODEX.md', 1500), ('templates/tools/DSH.md', 1800)):
            size = len((SOURCE / name).read_text(encoding='utf-8'))
            self.assertLessEqual(size, limit, f'{name} 过长（{size} 字符）：只保留代理无法从代码推断且无法由命令强制的规则')


if __name__ == '__main__':
    unittest.main()
