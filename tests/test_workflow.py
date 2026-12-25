"""Task contracts and evidence, exercised through the installed public CLI."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1]


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project with spaces'
        result = subprocess.run(['python3', str(SOURCE / 'scripts/sdlc.py'), '--root', str(self.root), 'init', 'new'], capture_output=True, text=True)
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
        # This is an isolated disposable fixture, never the user's repository.
        self.git('add', '--', '.')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'fixture')
        return self.git('rev-parse', 'HEAD')

    def task(self, name='feature'):
        for stage in ('intent', 'spec', 'plan'):
            self.run_cli(stage, name)
            previous = {'spec': 'intent', 'plan': 'spec'}.get(stage)
            link = f'[upstream](../../{previous}/{name}/{previous}.md)\n' if previous else ''
            scope_text = '\n范围：src/ docs/ .ai-sdlc/config.json；检查：test。\n' if stage == 'plan' else ''
            (self.root / f'docs/{stage}/{name}/{stage}.md').write_text(f'# {stage}\n{link}\nAC-001: value is ok; test reads the value.\n{scope_text}')
        p = self.root / f'docs/tasks/{name}/task.json'
        meta = json.loads(p.read_text())
        meta.update(acceptance_ids=['AC-001'], change_scope=['src/', 'docs/', '.ai-sdlc/config.json'], verification_map={'AC-001': ['test']})
        p.write_text(json.dumps(meta))
        return p

    def ready(self):
        self.task()
        (self.root / 'src').mkdir()
        (self.root / 'src/value.txt').write_text('ok')
        self.config(commands={'test': 'python3 -c "from pathlib import Path; assert Path(\'src/value.txt\').read_text().strip() == \'ok\'"'}, workflow={'mode': 'enforce'})
        base = self.commit()
        (self.root / 'src/value.txt').write_text('ok\n')
        return base

    def test_new_task_has_metadata_and_contract_is_draft(self):
        self.run_cli('intent', 'feature')
        self.assertTrue((self.root / 'docs/tasks/feature/task.json').is_file())
        result = self.data('artifacts', 'feature', ok=False)
        self.assertEqual(result['status'], 'draft')

    def test_task_init_preview_never_writes_or_overwrites(self):
        self.run_cli('task-init', 'old-task', '--dry-run')
        p = self.root / 'docs/tasks/old-task/task.json'
        self.assertFalse(p.exists())
        self.run_cli('task-init', 'old-task')
        before = p.read_bytes()
        self.run_cli('task-init', 'old-task', ok=False)
        self.assertEqual(before, p.read_bytes())

    def test_contract_checks_actual_same_task_link(self):
        self.task()
        self.assertEqual(self.data('artifacts', 'feature')['status'], 'ready')
        (self.root / 'docs/spec/feature/spec.md').write_text('# spec\n[wrong](../../intent/other/intent.md)\nAC-001\n')
        result = self.data('artifacts', 'feature', ok=False)
        self.assertIn('link', str(result['issues']))

    def test_missing_plan_cannot_borrow_other_task(self):
        self.task()
        self.task('other')
        (self.root / 'docs/plan/feature/plan.md').unlink()
        self.data('artifacts', 'feature', ok=False)

    def test_bad_schema_path_and_acceptance_mapping_are_rejected(self):
        p = self.task()
        original = json.loads(p.read_text())
        for change in ({'schema_version': True}, {'change_scope': ['../outside/']}, {'acceptance_ids': ['AC-001', 'AC-001']}, {'verification_map': {'AC-001': ['bogus']}}):
            with self.subTest(change=change):
                p.write_text(json.dumps(dict(original, **change)))
                self.data('artifacts', 'feature', ok=False)

    def test_placeholder_and_symlink_are_not_valid_artifacts(self):
        self.task()
        p = self.root / 'docs/intent/feature/intent.md'
        p.write_text('AC-001 {{FILL_ME}}')
        self.data('artifacts', 'feature', ok=False)
        p.unlink()
        outside = Path(self.temp.name) / 'outside.md'
        outside.write_text('AC-001 content')
        p.symlink_to(outside)
        self.data('artifacts', 'feature', ok=False)

    def test_review_is_explicit_and_upstream_changes_make_it_stale(self):
        self.task()
        self.config(collaboration={'require_human_review': True, 'reviewers': ['alice']})
        self.assertEqual(self.data('artifacts', 'feature', ok=False)['status'], 'review-required')
        for stage in ('intent', 'spec', 'plan'):
            self.run_cli('record-review', 'feature', stage, '--reviewer', 'alice', '--decision', 'approve', '--evidence', 'meeting:2026-10-21')
        self.data('artifacts', 'feature')
        p = self.root / 'docs/intent/feature/intent.md'
        p.write_text(p.read_text() + '\nnew requirement\n')
        self.assertEqual(self.data('artifacts', 'feature', ok=False)['status'], 'stale')

    def test_markdown_approval_does_not_satisfy_review_policy(self):
        self.task()
        self.config(collaboration={'require_human_review': True, 'reviewers': ['alice']})
        p = self.root / 'docs/plan/feature/plan.md'
        p.write_text(p.read_text() + '\n状态：已批准\n')
        self.data('artifacts', 'feature', ok=False)
        self.run_cli('record-review', 'feature', 'plan', '--reviewer', 'mallory', '--decision', 'approve', '--evidence', 'local', ok=False)

    def test_verify_uses_real_checks_and_stales_after_content_changes(self):
        base = self.ready()
        result = self.data('verify', 'feature', '--base', base)
        self.assertEqual(result['status'], 'verified')
        self.assertEqual(self.data('status', 'feature')['status'], 'verified')
        p = self.root / 'src/value.txt'
        p.write_text('ok\n\n')
        self.assertEqual(self.data('status', 'feature')['status'], 'stale')

    def test_failed_run_supersedes_success_and_task_reports_are_separate(self):
        base = self.ready()
        self.data('verify', 'feature', '--base', base)
        self.config(commands={'test': 'exit 7'})
        result = self.data('verify', 'feature', '--base', base, ok=False)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['checks'][0]['exit_code'], 7)
        self.assertEqual(self.data('status', 'feature')['status'], 'failed')
        reports = list((self.root / '.ai-sdlc/reports/tasks/feature').glob('*.json'))
        self.assertEqual(len(reports), 2)
        self.task('other')
        self.assertNotEqual(self.data('status', 'other')['status'], 'verified')

    def test_input_changed_by_test_is_invalidated(self):
        base = self.ready()
        self.config(commands={'test': 'python3 -c "from pathlib import Path; Path(\'src/value.txt\').write_text(\'changed\')"'})
        result = self.data('verify', 'feature', '--base', base, ok=False)
        self.assertEqual(result['status'], 'invalidated')

    def test_untracked_files_and_out_of_scope_changes_are_checked(self):
        base = self.ready()
        (self.root / 'outside.txt').write_text('change')
        result = self.data('verify', 'feature', '--base', base, ok=False)
        self.assertIn('outside.txt', str(result['issues']))
        (self.root / 'outside.txt').unlink()
        (self.root / 'src/new.txt').write_text('new untracked input')
        self.data('verify', 'feature', '--base', base)
        (self.root / 'src/new.txt').write_text('changed')
        self.assertEqual(self.data('status', 'feature')['status'], 'stale')

    def test_frozen_untracked_file_is_blocked(self):
        base = self.ready()
        (self.root / '.claude/frozen-zones.txt').write_text('src/frozen/*\n')
        (self.root / 'src/frozen').mkdir()
        (self.root / 'src/frozen/a.txt').write_text('blocked')
        result = self.data('verify', 'feature', '--base', base, ok=False)
        self.assertIn('冻结', str(result))

    def test_warn_is_incomplete_and_checks_still_fail(self):
        self.run_cli('intent', 'old')
        self.config(commands={'test': 'true'})
        result = self.data('verify', 'old', '--base', 'empty-tree')
        self.assertEqual(result['status'], 'incomplete')
        self.config(commands={'test': 'exit 3'})
        self.data('verify', 'old', '--base', 'empty-tree', ok=False)

    def test_unborn_empty_tree_and_partial_staging(self):
        self.task()
        p = self.root / 'docs/tasks/feature/task.json'
        value = json.loads(p.read_text())
        value['change_scope'] = ['scripts/', 'docs/', '.ai-sdlc/', '.agents/', '.claude/', '.github/', 'templates/', 'AGENTS.md', 'CLAUDE.md', 'CODEX.md', 'DSH.md', 'README.md', 'Makefile', 'sdlc.mk', '.gitignore']
        p.write_text(json.dumps(value))
        plan = self.root / 'docs/plan/feature/plan.md'
        plan.write_text(plan.read_text() + '\n' + ' '.join(value['change_scope']))
        self.config(commands={'test': 'true'}, workflow={'mode': 'enforce'})
        self.git('add', 'README.md')
        (self.root / 'README.md').write_text('unstaged version')
        result = self.data('verify', 'feature', '--base', 'empty-tree')
        self.assertEqual(result['snapshot_before']['head'], 'unborn')
        self.assertTrue(result['warnings'])

    def test_invalid_mode_or_base_is_not_silently_accepted(self):
        self.task()
        self.config(workflow={'mode': 'off'})
        self.run_cli('doctor', ok=False)
        self.config(workflow={'mode': 'warn'}, commands={'test': 'true'})
        self.data('verify', 'feature', '--base', 'nonexistent', ok=False)

    def test_running_report_never_counts_as_verified(self):
        base = self.ready()
        self.data('verify', 'feature', '--base', base)
        reports = self.root / '.ai-sdlc/reports/tasks/feature'
        old = json.loads(next(reports.glob('*.json')).read_text())
        old.update(run_id='99999999-running', status='running', started_at='9999-01-01T00:00:00+00:00')
        (reports / '99999999-running.json').write_text(json.dumps(old))
        self.assertNotEqual(self.data('status', 'feature')['status'], 'verified')

    def test_ci_mode_keeps_legacy_checks_and_requires_task_for_enforce(self):
        base = self.ready()
        args = ['python3', str(self.root / 'scripts/ci_verify.py'), '--root', str(self.root), '--event', 'push', '--base', base, '--head', self.git('rev-parse', 'HEAD')]
        r = subprocess.run(args, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('SDLC_TASK', r.stderr)
        self.config(workflow={'mode': 'warn'})
        r = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_deleted_tracked_input_or_changed_rules_stale_success(self):
        base = self.ready()
        self.data('verify', 'feature', '--base', base)
        rules = self.root / '.ai-sdlc/AGENTS.md'
        rules.write_text(rules.read_text() + '\nnew rule\n')
        self.assertEqual(self.data('status', 'feature')['status'], 'stale')
        rules.unlink()
        self.assertEqual(self.data('status', 'feature')['status'], 'stale')

    def test_corrupt_latest_report_cannot_resurrect_success(self):
        base = self.ready()
        self.data('verify', 'feature', '--base', base)
        folder = self.root / '.ai-sdlc/reports/tasks/feature'
        (folder / 'bad.json').write_text('{invalid')
        self.assertNotEqual(self.data('status', 'feature')['status'], 'verified')

    def test_snapshot_rejects_tracked_parent_symlink(self):
        base = self.ready()
        (self.root / 'src/value.txt').unlink()
        (self.root / 'src').rmdir()
        outside = Path(self.temp.name) / 'outside'
        outside.mkdir()
        (outside / 'value.txt').write_text('ok')
        (self.root / 'src').symlink_to(outside, target_is_directory=True)
        self.data('verify', 'feature', '--base', base, ok=False)

    def test_ignored_config_is_still_part_of_verification_input(self):
        base = self.ready()
        self.git('rm', '--cached', '.ai-sdlc/config.json')
        ignore = self.root / '.gitignore'
        ignore.write_text(ignore.read_text() + '\n.ai-sdlc/config.json\n')
        base = self.commit()
        self.data('verify', 'feature', '--base', base)
        self.config(timeout_seconds=12)
        self.assertEqual(self.data('status', 'feature')['status'], 'stale')

    def test_malformed_success_envelope_never_counts_as_verified(self):
        base = self.ready()
        self.data('verify', 'feature', '--base', base)
        p = next((self.root / '.ai-sdlc/reports/tasks/feature').glob('*.json'))
        report = json.loads(p.read_text())
        report['checks'] = []
        p.write_text(json.dumps(report))
        self.assertNotEqual(self.data('status', 'feature')['status'], 'verified')

    def test_config_change_at_snapshot_boundary_cannot_execute_old_command(self):
        import sys
        from unittest.mock import patch
        sys.path.insert(0, str(SOURCE / 'scripts'))
        from sdlc_core import workflow
        base = self.ready()
        original = workflow.snapshot
        edited = False
        def change_before_snapshot(*args, **kwargs):
            nonlocal edited
            if not edited:
                edited = True
                self.config(commands={'test': 'exit 7'})
            return original(*args, **kwargs)
        with patch.object(workflow, 'snapshot', side_effect=change_before_snapshot):
            result = workflow.verify(self.root, 'feature', base)
        self.assertNotEqual(result['status'], 'verified')

    def test_head_ref_is_recorded_as_immutable_sha(self):
        base = self.ready()
        result = self.data('verify', 'feature', '--base', base, '--head', 'HEAD')
        self.assertEqual(result['source_head'], self.git('rev-parse', 'HEAD'))

    def test_plan_must_declare_metadata_scope_and_check_names(self):
        self.task()
        p = self.root / 'docs/plan/feature/plan.md'
        p.write_text('# plan\n[spec](../../spec/feature/spec.md)\nAC-001 only\n')
        result = self.data('artifacts', 'feature', ok=False)
        self.assertIn('plan-contract', str(result['issues']))

    def test_merge_preview_does_not_attribute_target_branch_changes(self):
        base = self.ready()
        self.git('checkout', '-b', 'source-branch')
        self.git('add', 'src/value.txt')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'source change')
        source = self.git('rev-parse', 'HEAD')
        self.git('checkout', '-b', 'target-branch', base)
        (self.root / 'target-only.txt').write_text('target branch input')
        self.git('add', 'target-only.txt')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'target change')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'merge', '--no-ff', 'source-branch', '-m', 'preview')
        result = self.data('verify', 'feature', '--base', base, '--head', source)
        self.assertNotIn('target-only.txt', result['changed_paths'])
        self.assertEqual(result['snapshot_before']['head'], self.git('rev-parse', 'HEAD'))

    def test_intent_review_can_precede_spec_and_plan_creation(self):
        self.run_cli('intent', 'feature')
        (self.root / 'docs/intent/feature/intent.md').write_text('# intent\nAC-001: approved observable behavior\n')
        self.config(collaboration={'require_human_review': True, 'reviewers': ['alice']})
        self.run_cli('record-review', 'feature', 'intent', '--reviewer', 'alice', '--decision', 'approve', '--evidence', 'meeting:actual')
        self.assertFalse((self.root / 'docs/spec/feature/spec.md').exists())

    def test_merge_only_changes_are_not_hidden_by_preview_handling(self):
        base = self.ready()
        self.git('checkout', '-b', 'source-branch')
        self.git('add', 'src/value.txt')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'source')
        source = self.git('rev-parse', 'HEAD')
        self.git('checkout', '-b', 'target-branch', base)
        (self.root / 'target-only.txt').write_text('target')
        self.git('add', 'target-only.txt')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'target')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'merge', '--no-ff', 'source-branch', '-m', 'preview')
        (self.root / 'merge-only.txt').write_text('introduced only by merge')
        self.git('add', 'merge-only.txt')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '--amend', '--no-edit')
        result = self.data('verify', 'feature', '--base', base, '--head', source, ok=False)
        self.assertIn('merge-only.txt', str(result['issues']))

    def test_success_report_cannot_omit_a_configured_check(self):
        base = self.ready()
        self.config(commands={'test': 'true', 'lint': 'true'})
        result = self.data('verify', 'feature', '--base', base)
        self.assertEqual(len(result['checks']), 2)
        p = next((self.root / '.ai-sdlc/reports/tasks/feature').glob('*.json'))
        report = json.loads(p.read_text())
        report['checks'] = [report['checks'][0]]
        p.write_text(json.dumps(report))
        self.assertNotEqual(self.data('status', 'feature')['status'], 'verified')


if __name__ == '__main__':
    unittest.main()
