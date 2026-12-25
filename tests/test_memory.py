"""Project knowledge exercised through an installed CLI, without external services."""
import json
from pathlib import Path
import unittest
import test_workflow as fixture


class MemoryTests(unittest.TestCase):
    setUp = fixture.WorkflowTests.setUp
    run_cli = fixture.WorkflowTests.run_cli
    data = fixture.WorkflowTests.data
    config = fixture.WorkflowTests.config
    git = fixture.WorkflowTests.git
    commit = fixture.WorkflowTests.commit
    task = fixture.WorkflowTests.task
    ready = fixture.WorkflowTests.ready

    def note(self, name='architecture', source='README.md'):
        body = self.root / 'docs/context/body.md'
        body.parent.mkdir(parents=True, exist_ok=True)
        body.write_text('认证模块使用统一会话策略，避免重复维护登录状态。')
        return self.data('memory', 'create', name, '--title', '认证架构决策', '--kind', 'decision', '--source', source, '--content-file', 'docs/context/body.md')

    def activate(self, name='architecture'):
        note = self.data('memory', 'show', name)
        return self.data('memory', 'activate', name, '--expected-sha256', note['sha256'])

    def test_note_is_draft_with_basic_memory_frontmatter(self):
        note = self.note()
        self.assertEqual(note['status'], 'draft')
        md = (self.root / note['path']).read_text()
        self.assertIn('type: note', md)
        self.assertIn('permalink: architecture', md)
        self.assertIn('认证模块', md)
        self.note_duplicate()

    def note_duplicate(self):
        before = (self.root / 'docs/knowledge/architecture.md').read_bytes()
        self.data('memory', 'create', 'architecture', '--title', 'other', '--kind', 'decision', '--source', 'README.md', '--content-file', 'docs/context/body.md', ok=False)
        self.assertEqual(before, (self.root / 'docs/knowledge/architecture.md').read_bytes())

    def test_search_is_chinese_capable_and_excludes_draft(self):
        self.note()
        self.assertEqual(self.data('memory', 'search', '认证')['results'], [])
        self.activate()
        result = self.data('memory', 'search', '认证')['results']
        self.assertEqual(result[0]['id'], 'architecture')
        self.assertLessEqual(len(result[0]['excerpt']), 160)

    def test_source_change_and_manual_edit_are_detected(self):
        self.note()
        self.activate()
        source = self.root / 'README.md'
        source.write_text(source.read_text() + '\nnew constraint')
        self.assertEqual(self.data('memory', 'show', 'architecture')['freshness'], 'stale')
        self.assertEqual(self.data('memory', 'search', '认证')['results'], [])
        md = self.root / 'docs/knowledge/architecture.md'
        md.write_text(md.read_text() + '\nmanual edit')
        self.assertEqual(self.data('memory', 'show', 'architecture')['freshness'], 'changed')
        self.activate_fails()

    def activate_fails(self):
        note = self.data('memory', 'show', 'architecture')
        self.data('memory', 'activate', 'architecture', '--expected-sha256', note['sha256'], ok=False)

    def test_update_requires_current_version_and_preserves_history(self):
        first = self.note()
        self.activate()
        self.data('memory', 'update', 'architecture', '--expected-sha256', first['sha256'], '--content-file', 'docs/context/body.md', '--summary', 'outdated request', ok=False)
        current = self.data('memory', 'show', 'architecture')
        (self.root / 'docs/context/body.md').write_text('新的认证决策，所有客户端使用同一会话接口。')
        updated = self.data('memory', 'update', 'architecture', '--expected-sha256', current['sha256'], '--content-file', 'docs/context/body.md', '--summary', '统一客户端接口')
        self.assertEqual(updated['status'], 'draft')
        self.assertGreater(updated['revision'], current['revision'])
        self.assertTrue(list((self.root / 'docs/knowledge/.history/architecture').glob('*.md')))
        self.assertIn('统一客户端接口', str(updated['history']))

    def test_archive_is_excluded_from_retrieval(self):
        self.note()
        current = self.activate()
        self.data('memory', 'archive', 'architecture', '--expected-sha256', current['sha256'])
        self.assertEqual(self.data('memory', 'search', '认证')['results'], [])

    def test_binding_and_context_are_read_only_until_explicit_bind(self):
        self.task()
        self.note()
        self.data('memory', 'bind', 'feature', 'architecture', ok=False)
        self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        p = self.root / 'docs/tasks/feature/memory.json'
        before = p.read_bytes()
        context = self.data('memory', 'context', 'feature')
        self.assertIn('认证模块', context['content'])
        self.assertEqual(context['notes'][0]['id'], 'architecture')
        self.assertEqual(before, p.read_bytes())
        self.data('memory', 'context', 'feature', '--max-chars', '10', ok=False)

    def test_verify_detects_stale_bound_knowledge(self):
        base = self.ready()
        self.note()
        self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        self.assertEqual(self.data('verify', 'feature', '--base', base)['status'], 'verified')
        self.run_cli('memory', 'archive', 'architecture', '--expected-sha256', self.data('memory', 'show', 'architecture')['sha256'])
        report = self.data('verify', 'feature', '--base', base, ok=False)
        self.assertIn('memory', str(report['issues']))
        self.assertNotEqual(self.data('status', 'feature')['status'], 'verified')

    def test_ignored_bound_notes_still_invalidate_snapshot(self):
        base = self.ready()
        self.note()
        self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        ignore = self.root / '.gitignore'
        ignore.write_text(ignore.read_text() + '\ndocs/knowledge/\ndocs/tasks/feature/memory.json\n')
        base = self.commit()
        self.data('verify', 'feature', '--base', base)
        (self.root / 'docs/knowledge/architecture.md').write_text('manual changed ignored knowledge')
        self.assertNotEqual(self.data('status', 'feature')['status'], 'verified')

    def test_sensitive_sources_and_path_escape_are_rejected(self):
        (self.root / '.env').write_text('secret-placeholder')
        for source in ('.env', '../outside.md', '.git/config', '.ai-sdlc/reports/example.json'):
            with self.subTest(source=source):
                self.data('memory', 'create', 'bad', '--title', 'bad', '--kind', 'reference', '--source', source, '--content-file', 'README.md', ok=False)
        self.assertFalse((self.root / 'docs/knowledge/bad.md').exists())

    def test_symlink_and_busy_lock_fail_without_modification(self):
        self.note()
        lock = self.root / '.ai-sdlc/reports/locks/memory.lock'
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text('busy')
        self.activate_fails()
        lock.unlink()
        md = self.root / 'docs/knowledge/architecture.md'
        md.unlink()
        outside = Path(self.temp.name) / 'outside.md'
        outside.write_text('do not change')
        md.symlink_to(outside)
        self.data('memory', 'show', 'architecture', ok=False)
        self.assertEqual(outside.read_text(), 'do not change')

    def test_deleted_source_cannot_be_activated(self):
        self.note()
        (self.root / 'README.md').unlink()
        self.activate_fails()

    def test_unbound_existing_tasks_remain_compatible(self):
        base = self.ready()
        result = self.data('verify', 'feature', '--base', base)
        self.assertEqual(result['status'], 'verified')
        self.assertEqual(self.data('memory', 'context', 'feature')['notes'], [])

    def test_warn_cannot_call_stale_memory_verified(self):
        base = self.ready()
        self.note()
        self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        self.config(workflow={'mode': 'warn'})
        (self.root / 'README.md').write_text('source changed')
        result = self.data('verify', 'feature', '--base', base)
        self.assertEqual(result['status'], 'incomplete')
        self.assertIn('memory-stale', str(result['issues']))

    def test_unbind_explicitly_clears_task_context(self):
        self.task()
        self.note()
        self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        self.data('memory', 'unbind', 'feature')
        self.assertEqual(self.data('memory', 'context', 'feature')['notes'], [])

    def test_case_variants_of_sensitive_sources_are_rejected(self):
        (self.root / 'PRIVATE.KEY').write_text('not real credentials')
        self.data('memory', 'create', 'bad', '--title', 'bad', '--kind', 'reference', '--source', 'PRIVATE.KEY', '--content-file', 'README.md', ok=False)

    def test_credential_directories_are_rejected(self):
        directory = self.root / '.aws'
        directory.mkdir()
        (directory / 'credentials').write_text('test-only')
        self.data('memory', 'create', 'bad', '--title', 'bad', '--kind', 'reference', '--source', '.aws/credentials', '--content-file', 'README.md', ok=False)

    def test_oversized_history_fails_before_replacing_files(self):
        self.note()
        p = self.root / 'docs/knowledge/architecture.json'
        value = json.loads(p.read_text())
        value['history'] = [{'time': '2026-11-02T00:00:00+08:00', 'action': 'create', 'summary': ''}]
        size = len((json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode())
        value['history'][0]['summary'] = 'x' * (1024*1024 - 40 - size)
        p.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
        current = self.data('memory', 'show', 'architecture')
        before, body = p.read_bytes(), (self.root / 'docs/knowledge/architecture.md').read_bytes()
        self.data('memory', 'update', 'architecture', '--expected-sha256', current['sha256'], '--content-file', 'docs/context/body.md', '--summary', 'x'*200, ok=False)
        self.assertEqual(p.read_bytes(), before)
        self.assertEqual((self.root / 'docs/knowledge/architecture.md').read_bytes(), body)
        self.assertFalse((self.root / 'docs/knowledge/.history/architecture').exists())

    def test_missing_bound_note_in_warn_is_incomplete(self):
        base = self.ready()
        self.note()
        self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        self.config(workflow={'mode': 'warn'})
        (self.root / 'docs/knowledge/architecture.md').unlink()
        self.assertEqual(self.data('verify', 'feature', '--base', base)['status'], 'incomplete')

    def test_fifo_content_is_rejected_without_holding_lock(self):
        import os
        import subprocess
        os.mkfifo(self.root / 'body.pipe')
        try:
            result = subprocess.run(['python3', str(self.cli), '--root', str(self.root), 'memory', 'create', 'blocked', '--title', 'blocked', '--kind', 'reference', '--source', 'README.md', '--content-file', 'body.pipe', '--json'], capture_output=True, text=True, timeout=2)
        except subprocess.TimeoutExpired:
            self.fail('FIFO input blocked the CLI')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / '.ai-sdlc/reports/locks/memory.lock').exists())

    def test_context_does_not_reread_unvalidated_changed_note(self):
        import sys
        from unittest.mock import patch
        from test_workflow import SOURCE
        sys.path.insert(0, str(SOURCE / 'scripts'))
        from sdlc_core import memory_context as memory
        self.task()
        self.note()
        self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        original = memory.read_note
        changed = False
        def read_and_archive(*args, **kwargs):
            nonlocal changed
            note = original(*args, **kwargs)
            if not changed:
                changed = True
                self.data('memory', 'archive', 'architecture', '--expected-sha256', note['sha256'])
            return note
        with patch.object(memory, 'read_note', side_effect=read_and_archive):
            with self.assertRaises(ValueError):
                memory.context(self.root, 'feature')

    def test_invalid_binding_in_warn_still_executes_real_checks(self):
        base = self.ready()
        self.note()
        self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        self.config(workflow={'mode': 'warn'})
        (self.root / 'docs/tasks/feature/memory.json').write_text('{')
        report = self.data('verify', 'feature', '--base', base)
        self.assertEqual(report['status'], 'incomplete')
        self.assertEqual(report['checks'][0]['status'], 'passed')
        self.assertIn('memory-invalid', str(report['issues']))


if __name__ == '__main__':
    unittest.main()
