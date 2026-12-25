import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1]


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project'
        result = subprocess.run(['python3', str(SOURCE / 'scripts/sdlc.py'), '--root', str(self.root), 'init', 'new'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.git('symbolic-ref', 'HEAD', 'refs/heads/main')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '--allow-empty', '-m', 'baseline')
        (self.root / 'change.txt').write_text('change')
        self.git('add', 'change.txt')
        self.bin = Path(self.temp.name) / 'bin'
        self.bin.mkdir()
        self.env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ['PATH'])

    def git(self, *args):
        result = subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def model(self, response, code=0):
        path = self.bin / 'claude'
        path.write_text('#!/usr/bin/env python3\nimport sys\nsys.stdin.read()\nprint(' + repr(response) + ')\nsys.exit(' + str(code) + ')\n')
        path.chmod(0o755)

    def review(self, mode='review', ok=True):
        args = ['python3', str(self.root / 'scripts/ai_review.py'), '--root', str(self.root), mode]
        if mode == 'verify':
            args += ['--task', 'example-task']
        result = subprocess.run(args, capture_output=True, text=True, env=self.env)
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def test_valid_pass_report(self):
        self.model(json.dumps({'verdict': 'pass', 'findings': []}))
        self.review()
        report = json.loads((self.root / '.ai-sdlc/reports/review.json').read_text())
        self.assertEqual(report['verdict'], 'pass')

    def test_important_finding_blocks_even_with_pass_verdict(self):
        self.model(json.dumps({'verdict': 'pass', 'findings': [{'severity': 'important', 'file': 'change.txt', 'line': 1, 'message': 'bug'}]}))
        self.review(ok=False)

    def test_invalid_output_overwrites_stale_success(self):
        path = self.root / '.ai-sdlc/reports/review.json'
        path.parent.mkdir(parents=True)
        path.write_text('{"verdict":"pass"}')
        self.model('friendly text with no JSON')
        self.review(ok=False)
        self.assertEqual(json.loads(path.read_text())['verdict'], 'error')

    def test_cli_failure_is_not_success(self):
        self.model('{"verdict":"pass","findings":[]}', code=3)
        self.review(ok=False)

    def test_schema_rejects_missing_fields(self):
        self.model('{"verdict":"pass"}')
        self.review(ok=False)

    def test_schema_rejects_unexpected_fields(self):
        self.model('{"verdict":"pass","findings":[],"extra":true}')
        self.review(ok=False)

    def test_cli_envelope_structured_output(self):
        self.model(json.dumps({'is_error': False, 'structured_output': {'verdict': 'pass', 'findings': []}}))
        self.review()

    def test_unstaged_sensitive_file_is_not_sent_to_model(self):
        (self.root / '.env').write_text('placeholder-before')
        self.git('add', '-f', '.env')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'existing private file')
        (self.root / '.env').write_text('placeholder-after')
        self.model('{"verdict":"pass","findings":[]}')
        result = self.review(ok=False)
        self.assertIn('敏感文件', result.stderr)

    def test_verifier_requires_plan_and_then_uses_structured_report(self):
        self.model('{"verdict":"pass","findings":[]}')
        self.review('verify', ok=False)
        plan = self.root / 'docs/plan/example-task/plan.md'
        plan.parent.mkdir(parents=True)
        plan.write_text('Acceptance: change.txt exists')
        self.review('verify')


if __name__ == '__main__':
    unittest.main()
