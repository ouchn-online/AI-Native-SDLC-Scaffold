"""Offline tool contracts, observed incidents and strict review evidence."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1]


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project'
        r = subprocess.run(['python3', str(SOURCE / 'scripts/sdlc.py'), '--root', str(self.root), 'init', 'new'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.cli = self.root / 'scripts/sdlc.py'

    def call(self, *args, ok=True):
        r = subprocess.run(['python3', str(self.cli), '--root', str(self.root), *args, '--json'], capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def git(self, *args):
        r = subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_offline_eval_fails_broken_cli_reference(self):
        self.assertEqual(self.call('eval')['status'], 'passed')
        p = self.root / '.agents/skills/verifier-loop/SKILL.md'
        p.write_text(p.read_text() + '\npython3 scripts/sdlc.py nonexistent task\n')
        result = self.call('eval', ok=False)
        self.assertIn('nonexistent', str(result))

    def test_offline_eval_checks_parameters_and_paths(self):
        p = self.root / '.claude/commands/verify.md'
        p.write_text(p.read_text() + '\n`python3 scripts/sdlc.py verify task --made-up x`\n`docs/templates/not-present.md`\n')
        result = self.call('eval', ok=False)
        self.assertIn('made-up', str(result))
        self.assertIn('not-present.md', str(result))

    def test_incident_is_idempotent_and_records_observations(self):
        p = self.root / 'incident.json'
        event = {'source': 'manual-monitor', 'event_id': 'evt-01', 'observed_at': '2026-10-21T09:00:00+08:00', 'title': 'API 超时', 'description': '探测请求耗时 12 秒'}
        p.write_text(json.dumps(event, ensure_ascii=False))
        first = self.call('alert-import', 'incident.json')
        second = self.call('alert-import', 'incident.json')
        self.assertEqual(first['task_id'], second['task_id'])
        files = list((self.root / 'docs/intent').glob('*/intent.md'))
        self.assertEqual(len(files), 1)
        text = files[0].read_text()
        self.assertIn('evt-01', text)
        self.assertIn('探测请求耗时 12 秒', text)
        self.assertIn('不推断根因', text)
        event['description'] = 'different event content under same ID'
        p.write_text(json.dumps(event))
        self.call('alert-import', 'incident.json', ok=False)

    def test_incident_missing_source_or_timezone_fails_before_writing(self):
        p = self.root / 'bad.json'
        for event in ({'title': 'only title'}, {'source': 'x', 'event_id': 'e', 'observed_at': '2026-10-21T00:00:00', 'title': 't', 'description': 'd'}):
            p.write_text(json.dumps(event))
            self.call('alert-import', 'bad.json', ok=False)
        self.assertFalse((self.root / 'docs/intent').exists())

    def test_review_import_validates_current_tracked_diff_and_schema(self):
        self.call('task-init', 'feature')
        (self.root / 'src').mkdir()
        p = self.root / 'src/value.txt'
        p.write_text('before')
        self.git('add', 'src/value.txt')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'fixture')
        ancestor = self.git('rev-parse', 'HEAD')
        p.write_text('after')
        diff = self.git('diff', ancestor, '--')
        report = {'verdict': 'pass', 'findings': [], 'ancestor': ancestor, 'diff_sha256': hashlib.sha256(diff.encode()).hexdigest()}
        path = self.root / '.ai-sdlc/reports/review.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report))
        result = self.call('review-import', 'feature', '.ai-sdlc/reports/review.json')
        self.assertEqual(result['status'], 'review-pass')
        self.assertNotEqual(self.call('status', 'feature')['status'], 'verified')
        p.write_text('new content')
        self.call('review-import', 'feature', '.ai-sdlc/reports/review.json', ok=False)
        report['findings'] = [{'severity': 'important', 'file': 'src/value.txt', 'line': 1, 'message': 'problem'}]
        report['diff_sha256'] = hashlib.sha256(self.git('diff', ancestor, '--').encode()).hexdigest()
        path.write_text(json.dumps(report))
        self.call('review-import', 'feature', '.ai-sdlc/reports/review.json', ok=False)


if __name__ == '__main__':
    unittest.main()
