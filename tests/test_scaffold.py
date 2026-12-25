import json
from pathlib import Path
import subprocess
import tempfile
import time
import unittest


SOURCE = Path(__file__).resolve().parents[1]
CLI = SOURCE / 'scripts/sdlc.py'


class ScaffoldTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project with spaces'

    def run_cli(self, *args, ok=True, root=None):
        result = subprocess.run(
            ['python3', str(CLI), '--root', str(root or self.root), *args],
            capture_output=True, text=True,
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def git(self, *args):
        result = subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def init(self, scene='new', *args):
        return self.run_cli('init', scene, *args)

    def config(self, **changes):
        path = self.root / '.ai-sdlc/config.json'
        config = json.loads(path.read_text())
        config.update(changes)
        path.write_text(json.dumps(config))

    def test_new_installs_complete_project_without_commits(self):
        self.init()
        for file in ['AGENTS.md', 'CLAUDE.md', '.ai-sdlc/config.json', 'scripts/sdlc.py',
                     'docs/templates/intent-template.md', '.claude/skills/create-plan.sh',
                     'sdlc.mk', '.github/workflows/sdlc-check.yml']:
            self.assertTrue((self.root / file).is_file(), file)
        self.assertNotEqual(subprocess.run(['git', '-C', str(self.root), 'rev-parse', 'HEAD'], capture_output=True).returncode, 0)

    def test_dry_run_does_not_create_target(self):
        result = self.init('new', '--dry-run')
        self.assertIn('AGENTS.md', result.stdout)
        self.assertFalse(self.root.exists())

    def test_legacy_requires_repository_and_preserves_files(self):
        self.run_cli('init', 'legacy', ok=False)
        self.assertFalse(self.root.exists())
        self.root.mkdir()
        self.git('init')
        for file in ['AGENTS.md', 'CLAUDE.md', 'Makefile', 'README.md']:
            (self.root / file).write_text('original ' + file)
        self.init('legacy')
        for file in ['AGENTS.md', 'CLAUDE.md', 'Makefile', 'README.md']:
            self.assertEqual((self.root / file).read_text(), 'original ' + file)
        self.assertTrue((self.root / 'docs/context/project-context.md').exists())

    def test_install_prefills_commands_for_maven_backend_and_vue_frontend(self):
        self.root.mkdir()
        self.git('init')
        (self.root / 'backend').mkdir()
        (self.root / 'backend/pom.xml').write_text('<project/>')
        (self.root / 'backend/mvnw').write_text('')
        (self.root / 'web').mkdir()
        (self.root / 'web/package.json').write_text(json.dumps({'scripts': {'lint': 'eslint .', 'build': 'vite build'}}))
        (self.root / 'web/pnpm-lock.yaml').write_text('')
        (self.root / 'web/node_modules').mkdir()
        (self.root / 'web/node_modules/package.json').write_text('{}')
        self.init('legacy')
        commands = json.loads((self.root / '.ai-sdlc/config.json').read_text())['commands']
        self.assertEqual(commands['test'], '(cd backend && ./mvnw -q test)')
        self.assertEqual(commands['lint'], '(cd web && pnpm run lint)')
        self.assertEqual(commands['build'], '(cd backend && ./mvnw -q package -DskipTests) && (cd web && pnpm run build)')
        self.config(commands={'test': 'true'})
        self.init('legacy')
        self.assertEqual(json.loads((self.root / '.ai-sdlc/config.json').read_text())['commands'], {'test': 'true'})

    def test_reinstall_preserves_custom_config_and_rules(self):
        self.init()
        self.config(commands={'test': 'true'}, collaboration={'require_human_review': True})
        (self.root / '.ai-sdlc/AGENTS.md').write_text('custom rules')
        before = (self.root / '.ai-sdlc/config.json').read_bytes()
        self.init()
        self.assertEqual((self.root / '.ai-sdlc/config.json').read_bytes(), before)
        self.assertEqual((self.root / '.ai-sdlc/AGENTS.md').read_text(), 'custom rules')
        self.run_cli('init', 'legacy', ok=False)

    def test_installed_entrypoint_can_reinstall(self):
        self.init()
        result = subprocess.run(['bash', str(self.root / 'scripts/init-new.sh'), str(self.root)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_config_timeout_and_invalid_schema_fail(self):
        self.init()
        self.config(commands={'test': 'sleep 5'}, timeout_seconds=1)
        self.run_cli('check', 'test', ok=False)
        self.config(commands={'test': 123})
        self.run_cli('doctor', ok=False)

    def test_timeout_stops_child_processes(self):
        self.init()
        command = "python3 -c \"import time; from pathlib import Path; time.sleep(2); Path('late-write').write_text('unexpected')\"; true"
        self.config(commands={'test': command}, timeout_seconds=1)
        self.run_cli('check', 'test', ok=False)
        time.sleep(1.3)
        self.assertFalse((self.root / 'late-write').exists())

    def test_pre_commit_blocks_frozen_zone(self):
        self.init('new', '--install-hooks')
        self.config(commands={'test': 'true'})
        (self.root / '.claude/frozen-zones.txt').write_text('src/*\n')
        (self.root / 'src').mkdir()
        (self.root / 'src/a.py').write_text('change')
        self.git('add', 'src/a.py')
        result = subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'blocked'], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('冻结区域', result.stderr)

    def test_pre_push_checks_actual_pushed_refs(self):
        self.init()
        self.config(commands={'test': 'true'})
        (self.root / '.claude/frozen-zones.txt').write_text('src/*\n')
        (self.root / 'src').mkdir()
        (self.root / 'src/a.py').write_text('change')
        self.git('add', 'src/a.py')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'baseline')
        head = self.git('rev-parse', 'HEAD')
        result = subprocess.run(['bash', str(self.root / '.claude/hooks/pre-push.sh')], cwd=self.root,
                                input=f'refs/heads/main {head} refs/heads/main {"0" * 40}\n', capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('冻结区域', result.stderr)

    def test_existing_hooks_path_is_preserved(self):
        self.init()
        self.git('config', 'core.hooksPath', 'custom-hooks')
        self.init('new', '--install-hooks')
        self.assertEqual(self.git('config', '--get', 'core.hooksPath'), 'custom-hooks')
        self.assertFalse((self.root / 'custom-hooks').exists())

    def test_alert_is_local_and_does_not_overwrite_previous_draft(self):
        self.init()
        self.run_cli('alert', 'API / down & failure', 'Observed timeout only')
        intents = list((self.root / 'docs/intent').glob('*/intent.md'))
        self.assertEqual(len(intents), 1)
        before = intents[0].read_bytes()
        self.run_cli('alert', 'API / down & failure', 'Second observation')
        self.assertEqual(len(list((self.root / 'docs/intent').glob('*/intent.md'))), 2)
        self.assertEqual(intents[0].read_bytes(), before)
        self.assertIn('Observed timeout only', before.decode())
        self.assertNotEqual(subprocess.run(['git', '-C', str(self.root), 'rev-parse', 'HEAD'], capture_output=True).returncode, 0)

    def test_task_flow_and_resume_preserve_edits(self):
        self.init()
        for stage in ['intent', 'spec', 'plan']:
            self.run_cli(stage, 'user-login')
            path = self.root / f'docs/{stage}/user-login/{stage}.md'
            self.assertIn('User Login', path.read_text())
            self.assertNotIn('[YYYY-MM-DD]', path.read_text())
        plan = self.root / 'docs/plan/user-login/plan.md'
        plan.write_text('edited plan')
        self.run_cli('plan', 'user-login', ok=False)
        self.assertEqual(plan.read_text(), 'edited plan')
        self.assertIn('edited plan', self.run_cli('status', 'user-login', '--verbose').stdout)
        self.assertTrue((self.root / 'docs/tasks/user-login/progress.md').exists())

    def test_stage_requires_predecessor_and_valid_slug(self):
        self.init()
        self.run_cli('spec', 'missing', ok=False)
        for slug in ['../escape', '-bad', 'BAD', 'a/b', 'bad--slug']:
            self.run_cli('intent', slug, ok=False)
        self.assertFalse((self.root / 'docs/intent').exists())

    def test_missing_or_failing_command_never_passes(self):
        self.init()
        self.run_cli('check', 'test', ok=False)
        self.config(commands={'test': 'exit 7'})
        self.run_cli('check', 'all', ok=False)
        self.config(commands={'test': "python3 -c 'print(123)'"})
        self.assertIn('123', self.run_cli('check', 'all').stdout)

    def test_skip_unconfigured_only_skips_unset_checks(self):
        self.init()
        self.run_cli('check', 'lint', '--skip-unconfigured')
        self.config(commands={'test': 'true', 'lint': 'exit 3'})
        self.run_cli('check', 'lint', '--skip-unconfigured', ok=False)
        self.run_cli('check', 'all', '--skip-unconfigured', ok=False)

    def test_frozen_zone_staged_paths_with_spaces(self):
        self.init()
        (self.root / '.claude/frozen-zones.txt').write_text('src/auth/*\n')
        file = self.root / 'src/auth/a file.py'
        file.parent.mkdir(parents=True)
        file.write_text('sensitive change')
        self.git('add', str(file))
        self.run_cli('guard', '--staged', ok=False)
        self.git('reset', '--', str(file))
        self.run_cli('guard', '--staged')

    def test_hook_install_is_optional_and_preserves_existing_hooks(self):
        self.init()
        hook = self.root / '.git/hooks/pre-commit'
        self.assertFalse(hook.exists())
        hook.write_text('#!/bin/sh\nexit 42\n')
        self.init('new', '--install-hooks')
        self.assertIn('exit 42', hook.read_text())
        self.assertTrue((self.root / '.git/hooks/pre-push').exists())

    def test_legacy_worktree_is_supported(self):
        self.root.mkdir()
        self.git('init')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '--allow-empty', '-m', 'baseline')
        worktree = Path(self.temp.name) / 'worktree'
        self.git('worktree', 'add', '-b', 'test-worktree', str(worktree))
        self.run_cli('init', 'legacy', '--install-hooks', root=worktree)
        self.assertTrue((worktree / '.ai-sdlc/config.json').exists())

    def test_worktree_hook_does_not_break_uninstalled_primary(self):
        self.root.mkdir()
        self.git('init')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '--allow-empty', '-m', 'baseline')
        worktree = Path(self.temp.name) / 'worktree'
        self.git('worktree', 'add', '-b', 'test-worktree', str(worktree))
        self.run_cli('init', 'legacy', '--install-hooks', root=worktree)
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '--allow-empty', '-m', 'primary still works')

    def test_invalid_collaboration_or_scene_is_rejected(self):
        self.init()
        self.config(commands={'test': 'true'})
        for changes in [
            {'scene': 'unknown'},
            {'version': True, 'scene': 'new'},
            {'version': 1, 'collaboration': {'require_human_review': 'false', 'reviewers': []}},
            {'collaboration': {'require_human_review': True, 'reviewers': 'alice'}},
        ]:
            self.config(**changes)
            self.run_cli('doctor', ok=False)

    def test_optional_timeout_defaults_are_used_by_checks(self):
        self.init()
        self.config(commands={'test': 'true'})
        path = self.root / '.ai-sdlc/config.json'
        value = json.loads(path.read_text())
        value.pop('timeout_seconds')
        path.write_text(json.dumps(value))
        self.run_cli('doctor')
        self.run_cli('check', 'all')

    def test_ci_pr_uses_common_ancestor_but_push_uses_actual_range(self):
        self.init()
        self.git('symbolic-ref', 'HEAD', 'refs/heads/main')
        (self.root / 'src/auth').mkdir(parents=True)
        file = self.root / 'src/auth/a.py'
        file.write_text('baseline')
        self.git('add', 'src/auth/a.py')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'baseline')
        self.git('checkout', '-b', 'feature')
        (self.root / 'feature.txt').write_text('feature')
        self.git('add', 'feature.txt')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'feature')
        head = self.git('rev-parse', 'HEAD')
        self.git('checkout', 'main')
        file.write_text('main-only change')
        self.git('add', 'src/auth/a.py')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'main change')
        base = self.git('rev-parse', 'HEAD')
        (self.root / '.claude/frozen-zones.txt').write_text('src/auth/*\n')
        args = ['python3', str(SOURCE / 'scripts/ci_guard.py'), '--root', str(self.root), '--base', base, '--head', head]
        pr = subprocess.run(args + ['--event', 'pull_request'], capture_output=True, text=True)
        self.assertEqual(pr.returncode, 0, pr.stderr)
        push = subprocess.run(args + ['--event', 'push'], capture_output=True, text=True)
        self.assertNotEqual(push.returncode, 0)

    def test_compatibility_entrypoints_use_two_scenes(self):
        for name, scene in [('solo-new', 'new'), ('team-new', 'new'),
                            ('solo-legacy', 'legacy'), ('team-legacy', 'legacy')]:
            self.assertTrue((SOURCE / f'scripts/init-{name}.sh').exists())
            if scene == 'legacy' and not self.root.exists():
                self.root.mkdir()
                self.git('init')
            result = subprocess.run(['bash', str(SOURCE / f'scripts/init-{name}.sh'), str(self.root), '--dry-run'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(scene, result.stdout)

    def test_symlink_destination_cannot_escape_project(self):
        self.root.mkdir()
        outside = Path(self.temp.name) / 'outside'
        outside.mkdir()
        (self.root / 'scripts').symlink_to(outside, target_is_directory=True)
        self.run_cli('init', 'new', ok=False)
        self.assertEqual(list(outside.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
