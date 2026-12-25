import re
import subprocess
import tempfile
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1]
CLI = SOURCE / 'scripts/sdlc.py'
COMMANDS = ['grill-me', 'spec-architect', 'plan-architect', 'verify', 'review-pr', 'new-intent']
SKILLS = ['intent-capture', 'spec-architect', 'plan-architect', 'secure-api-design', 'adversarial-review', 'verifier-loop', 'test-first', 'root-cause-debug', 'code-intelligence']
AGENTS = ['product-owner', 'architect', 'engineer', 'auditor']
FORBIDDEN = ['NNN', 'make verify', 'REVIEW.md', 'templates/intent.template', 'templates/spec.template', 'specs/', 'plans/', '.gemini', 'Antigravity', 'GEMINI']


class ToolAdaptationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project with spaces'

    def run_cli(self, *args):
        result = subprocess.run(['python3', str(CLI), '--root', str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def tool_files(self):
        files = [self.root / 'CODEX.md', self.root / 'DSH.md']
        files += [self.root / f'.claude/commands/{name}.md' for name in COMMANDS]
        files += [self.root / f'.agents/skills/{name}/SKILL.md' for name in SKILLS]
        files += [self.root / f'.agents/agents/{name}.md' for name in AGENTS]
        return files

    def frontmatter(self, path):
        text = path.read_text(encoding='utf-8')
        self.assertTrue(text.startswith('---\n'), f'{path} 缺少 frontmatter')
        head = text.split('---\n', 2)[1]
        return dict(line.split(': ', 1) for line in head.splitlines() if ': ' in line)

    def test_new_project_gets_all_three_tool_entrypoints(self):
        self.run_cli('init', 'new')
        for path in self.tool_files():
            self.assertTrue(path.is_file(), path)
        self.assertFalse((self.root / '.agents/skills').is_symlink())

    def test_commands_and_skills_have_valid_frontmatter(self):
        self.run_cli('init', 'new')
        for name in COMMANDS:
            self.assertTrue(self.frontmatter(self.root / f'.claude/commands/{name}.md').get('description'), name)
        for name in SKILLS:
            meta = self.frontmatter(self.root / f'.agents/skills/{name}/SKILL.md')
            self.assertEqual(meta.get('name'), name)
            self.assertTrue(meta.get('description'), name)

    def test_entrypoints_reference_shared_rules(self):
        self.run_cli('init', 'new')
        for name in ('CODEX.md', 'DSH.md', 'CLAUDE.md', 'AGENTS.md'):
            self.assertIn('.ai-sdlc/AGENTS.md', (self.root / name).read_text(encoding='utf-8'), name)

    def test_tool_files_use_scaffold_conventions_only(self):
        self.run_cli('init', 'new')
        for path in self.tool_files():
            text = path.read_text(encoding='utf-8')
            for word in FORBIDDEN:
                self.assertNotIn(word, text, f'{path.name} 含有其他模板的约定：{word}')

    def test_referenced_project_paths_exist_after_install(self):
        self.run_cli('init', 'new')
        pattern = re.compile(r'`((?:docs/templates|scripts|\.ai-sdlc)/[A-Za-z0-9_./-]+\.[a-z]+)`')
        checked = 0
        for path in self.tool_files():
            for relative in pattern.findall(path.read_text(encoding='utf-8')):
                if '<' in relative:
                    continue
                checked += 1
                self.assertTrue((self.root / relative).exists(), f'{path.name} 引用了不存在的 {relative}')
        self.assertGreater(checked, 5)

    def test_codegraph_is_optional_and_never_auto_initialized(self):
        self.run_cli('init', 'new')
        self.assertIn('.codegraph/', (self.root / '.gitignore').read_text(encoding='utf-8'))
        self.assertTrue((self.root / 'docs/guides/code-intelligence.md').is_file())
        self.assertFalse((self.root / '.codegraph').exists())
        for name in ('CODEX.md', 'DSH.md', '.ai-sdlc/AGENTS.md'):
            self.assertIn('codegraph', (self.root / name).read_text(encoding='utf-8'), name)

    def test_workflow_commands_are_real_cli_subcommands(self):
        self.run_cli('init', 'new')
        valid = {'init', 'intent', 'spec', 'plan', 'status', 'check', 'guard', 'doctor', 'alert', 'artifacts', 'task-init', 'record-review', 'verify', 'eval', 'alert-import', 'review-import', 'memory', 'checkpoint', 'resume', 'context', 'analyze', 'archive', 'golden'}
        for path in self.tool_files():
            for sub in re.findall(r'scripts/sdlc\.py(?: --root \S+)? ([a-z]+(?:-[a-z]+)*)', path.read_text(encoding='utf-8')):
                self.assertIn(sub, valid, f'{path.name} 使用了不存在的子命令 {sub}')

    def test_legacy_tools_read_project_context_first(self):
        self.run_cli('init', 'new')
        for name in ('CODEX.md', 'DSH.md'):
            self.assertIn('docs/context/project-context.md', (self.root / name).read_text(encoding='utf-8'), name)
        self.assertIn('project-context', (self.root / '.agents/skills/intent-capture/SKILL.md').read_text(encoding='utf-8'))

    def test_legacy_install_preserves_existing_tool_files_and_hints(self):
        self.root.mkdir()
        subprocess.run(['git', '-C', str(self.root), 'init'], check=True, capture_output=True)
        (self.root / 'CODEX.md').write_text('team codex rules')
        (self.root / 'DSH.md').write_text('team dsh rules')
        skill = self.root / '.agents/skills/intent-capture/SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text('team skill')
        command = self.root / '.claude/commands/verify.md'
        command.parent.mkdir(parents=True)
        command.write_text('team command')
        result = self.run_cli('init', 'legacy')
        self.assertEqual((self.root / 'CODEX.md').read_text(), 'team codex rules')
        self.assertEqual((self.root / 'DSH.md').read_text(), 'team dsh rules')
        self.assertEqual(skill.read_text(), 'team skill')
        self.assertEqual(command.read_text(), 'team command')
        self.assertIn('请在现有 CODEX.md 中添加', result.stdout)
        self.assertIn('请在现有 DSH.md 中添加', result.stdout)
        self.assertTrue((self.root / '.agents/skills/spec-architect/SKILL.md').is_file())

    def test_dry_run_lists_tool_files_without_writing(self):
        result = self.run_cli('init', 'new', '--dry-run')
        for expected in ('CODEX.md', 'DSH.md', '.claude/commands/grill-me.md', '.agents/skills/intent-capture/SKILL.md', '.agents/agents/architect.md'):
            self.assertIn(expected, result.stdout)
        self.assertFalse(self.root.exists())

    def test_reinstall_is_idempotent_for_tool_files(self):
        self.run_cli('init', 'new')
        snapshot = {p: p.read_bytes() for p in self.tool_files()}
        result = self.run_cli('init', 'new')
        self.assertNotIn('新增 ', result.stdout)
        self.assertEqual(snapshot, {p: p.read_bytes() for p in self.tool_files()})

    def test_scaffold_ships_no_other_tool_files(self):
        self.run_cli('init', 'new')
        for relative in ('GEMINI.md', '.gemini', '.cursor', '.cursorrules', '.github/copilot-instructions.md'):
            self.assertFalse((self.root / relative).exists(), relative)


if __name__ == '__main__':
    unittest.main()
