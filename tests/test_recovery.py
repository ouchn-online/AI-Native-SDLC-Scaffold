"""Decision provenance and cross-session recovery through an installed CLI."""
import json
import unittest
import test_memory as fixture


class RecoveryTests(unittest.TestCase):
    setUp = fixture.MemoryTests.setUp
    run_cli = fixture.MemoryTests.run_cli
    data = fixture.MemoryTests.data
    config = fixture.MemoryTests.config
    git = fixture.MemoryTests.git
    commit = fixture.MemoryTests.commit
    task = fixture.MemoryTests.task
    ready = fixture.MemoryTests.ready
    note = fixture.MemoryTests.note
    activate = fixture.MemoryTests.activate

    def handoff(self):
        p = self.root / 'docs/context/handoff.md'
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('已经确认会话策略；剩余工作是验证失效路径。')
        return self.data('checkpoint', 'feature', '--summary-file', 'docs/context/handoff.md', '--next-step', '补会话失效测试', '--blocker', '等待接口确认')

    def test_timeline_reads_existing_history_without_rewriting(self):
        self.note()
        p = self.root / 'docs/knowledge/architecture.json'
        before = p.read_bytes()
        result = self.data('memory', 'timeline', 'architecture')
        self.assertEqual(result['events'][0]['kind'], 'decision')
        self.assertEqual(before, p.read_bytes())

    def test_evidence_append_keeps_current_truth_and_records_source(self):
        current = self.note()
        p = self.root / 'docs/knowledge/architecture.md'
        before = p.read_bytes()
        result = self.data('memory', 'append', 'architecture', '--kind', 'evidence', '--summary', '方案验证了统一入口', '--source', 'README.md', '--expected-sha256', current['sha256'])
        self.assertEqual(before, p.read_bytes())
        self.assertNotEqual(current['sha256'], result['sha256'])
        event = self.data('memory', 'timeline', 'architecture')['events'][-1]
        self.assertEqual(event['kind'], 'evidence')
        self.assertEqual(event['sources'][0]['path'], 'README.md')
        self.assertEqual(event['document_sha256'], current['document_sha256'])

    def test_evidence_requires_source_and_version_conflicts_do_not_write(self):
        current = self.note()
        self.data('memory', 'append', 'architecture', '--kind', 'evidence', '--summary', 'no source', '--expected-sha256', current['sha256'], ok=False)
        self.data('memory', 'append', 'architecture', '--kind', 'note', '--summary', 'first note', '--expected-sha256', current['sha256'])
        self.data('memory', 'append', 'architecture', '--kind', 'note', '--summary', 'stale write', '--expected-sha256', current['sha256'], ok=False)
        self.assertNotIn('stale write', str(self.data('memory', 'timeline', 'architecture')))

    def test_reverse_preserves_old_truth_and_reason_and_returns_draft(self):
        self.note()
        current = self.activate()
        p = self.root / 'docs/knowledge/architecture.md'
        before = p.read_bytes()
        (self.root / 'docs/context/body.md').write_text('改为短期令牌，旧会话策略已经废止。替代方案：保留旧策略；因跨端约束未采用。')
        result = self.data('memory', 'reverse', 'architecture', '--content-file', 'docs/context/body.md', '--summary', '跨端约束要求推翻旧方案', '--expected-sha256', current['sha256'])
        self.assertEqual(result['status'], 'draft')
        self.assertIn('旧会话策略已经废止', p.read_text())
        previous = self.root / f'docs/knowledge/.history/architecture/{current["revision"]}.md'
        self.assertEqual(before, previous.read_bytes())
        event = self.data('memory', 'timeline', 'architecture')['events'][-1]
        self.assertEqual(event['kind'], 'reversal')
        self.assertIn('推翻', event['summary'])

    def test_provenance_event_stales_existing_binding(self):
        self.task()
        self.note()
        current = self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        self.data('memory', 'append', 'architecture', '--kind', 'note', '--summary', '补充讨论记录', '--expected-sha256', current['sha256'])
        self.data('memory', 'context', 'feature', ok=False)

    def test_resume_without_checkpoint_uses_current_artifacts(self):
        self.task()
        result = self.data('resume', 'feature')
        self.assertIsNone(result['checkpoint'])
        self.assertIn('AC-001', result['content'])
        self.assertEqual(result['current']['status'], 'ready')

    def test_checkpoint_resume_retains_handoff_and_reads_current_truth(self):
        self.task()
        self.note()
        self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        cp = self.handoff()
        result = self.data('resume', 'feature')
        self.assertEqual(result['checkpoint']['checkpoint_id'], cp['checkpoint_id'])
        self.assertIn('补会话失效测试', result['content'])
        self.assertIn('认证模块', result['content'])
        self.assertFalse(result['changes']['workspace_changed'])
        p = self.root / 'docs/plan/feature/plan.md'
        p.write_text(p.read_text() + '\n当前计划新增边界测试。\n')
        result = self.data('resume', 'feature')
        self.assertTrue(result['changes']['workspace_changed'])
        self.assertIn('当前计划新增边界测试', result['content'])
        self.assertIn('plan', result['changes']['artifacts_changed'])

    def test_recovery_does_not_replay_stale_knowledge_as_current(self):
        self.task()
        self.note()
        self.activate()
        self.data('memory', 'bind', 'feature', 'architecture')
        self.handoff()
        (self.root / 'README.md').write_text('new source')
        result = self.data('resume', 'feature')
        self.assertTrue(result['current']['memory_issues'])
        self.assertNotIn('认证模块使用统一会话策略', result['content'])
        self.assertNotEqual(result['current']['status'], 'verified')

    def test_resume_is_read_only_and_checkpoint_is_append_only(self):
        self.task()
        first = self.handoff()
        second = self.handoff()
        self.assertNotEqual(first['checkpoint_id'], second['checkpoint_id'])
        files = {str(p): p.read_bytes() for p in self.root.rglob('*') if p.is_file() and '.git' not in p.relative_to(self.root).parts}
        self.data('resume', 'feature')
        after = {str(p): p.read_bytes() for p in self.root.rglob('*') if p.is_file() and '.git' not in p.relative_to(self.root).parts}
        self.assertEqual(files, after)

    def test_latest_corruption_does_not_fall_back_to_old_checkpoint(self):
        self.task()
        self.handoff()
        second = self.handoff()
        (self.root / second['path']).write_text('{')
        self.data('resume', 'feature', ok=False)

    def test_resume_budget_and_unknown_task_fail(self):
        self.task()
        self.handoff()
        self.data('resume', 'feature', '--max-chars', '20', ok=False)
        self.data('resume', 'unknown', ok=False)

    def test_checkpoint_rejects_sensitive_summary_without_record(self):
        self.task()
        (self.root / '.env').write_text('secret placeholder')
        self.data('checkpoint', 'feature', '--summary-file', '.env', '--next-step', 'do work', ok=False)
        self.assertFalse((self.root / 'docs/tasks/feature/checkpoints').exists())

    def test_checkpoint_does_not_mark_checks_as_verified(self):
        self.task()
        self.handoff()
        result = self.data('resume', 'feature')
        self.assertNotEqual(result['current']['status'], 'verified')
        self.assertFalse((self.root / '.ai-sdlc/reports/tasks/feature').exists())

    def test_checkpoint_rejects_inconsistent_inputs(self):
        import sys
        from unittest.mock import patch
        from test_workflow import SOURCE
        sys.path.insert(0, str(SOURCE / 'scripts'))
        from sdlc_core import recovery
        self.task()
        p = self.root / 'docs/context/handoff.md'
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('actual handoff')
        original = recovery.live_facts
        def facts_and_edit(*args):
            result = original(*args)
            source = self.root / 'docs/plan/feature/plan.md'
            source.write_text(source.read_text() + '\nchanged during capture\n')
            return result
        with patch.object(recovery, 'live_facts', side_effect=facts_and_edit):
            with self.assertRaises(ValueError):
                recovery.checkpoint(self.root, 'feature', 'docs/context/handoff.md', 'next')
        self.assertFalse((self.root / 'docs/tasks/feature/checkpoints').exists())

    def test_structurally_invalid_checkpoint_is_rejected(self):
        self.task()
        cp = self.handoff()
        p = self.root / cp['path']
        original = json.loads(p.read_text())
        for changes in ({'progress_sha256': 123}, {'recorded_status': 'shipped'}, {'memory_binding': 'not-an-object'}, {'workspace': dict(original['workspace'], kind='unknown')}):
            with self.subTest(changes=changes):
                p.write_text(json.dumps(dict(original, **changes)))
                self.data('resume', 'feature', ok=False)

    def test_new_decision_preserves_original_source_provenance(self):
        import hashlib
        self.note()
        initial = hashlib.sha256((self.root / 'README.md').read_bytes()).hexdigest()
        p = self.root / 'docs/context/other-source.md'
        p.write_text('a different source')
        (self.root / 'docs/context/body.md').write_text('新的会话策略与理由。')
        current = self.data('memory', 'show', 'architecture')
        self.data('memory', 'reverse', 'architecture', '--content-file', 'docs/context/body.md', '--summary', '采用新约束', '--source', 'docs/context/other-source.md', '--expected-sha256', current['sha256'])
        first = self.data('memory', 'timeline', 'architecture')['events'][0]
        self.assertEqual(first['sources'], [{'path': 'README.md', 'sha256': initial}])
        self.assertTrue(first['document_sha256'])

    def test_reversal_hash_matches_actual_archived_manual_edit(self):
        import hashlib
        self.note()
        md = self.root / 'docs/knowledge/architecture.md'
        md.write_text(md.read_text() + '\nmanual edit to adopt\n')
        current = self.data('memory', 'show', 'architecture')
        actual = hashlib.sha256(md.read_bytes()).hexdigest()
        (self.root / 'docs/context/body.md').write_text('已审阅的新决定。')
        self.data('memory', 'reverse', 'architecture', '--content-file', 'docs/context/body.md', '--summary', '明确接纳外部编辑后推翻', '--expected-sha256', current['sha256'])
        last = self.data('memory', 'timeline', 'architecture')['events'][-1]
        self.assertEqual(last['before_document_sha256'], actual)
        self.assertNotEqual(last['before_recorded_sha256'], actual)

    def test_recovery_detects_report_change_during_read(self):
        import sys
        from unittest.mock import patch
        from test_workflow import SOURCE
        sys.path.insert(0, str(SOURCE / 'scripts'))
        from sdlc_core import recovery
        self.task()
        original = recovery.live_facts
        def facts_and_verify(*args):
            result = original(*args)
            self.data('verify', 'feature', '--base', 'empty-tree')
            return result
        with patch.object(recovery, 'live_facts', side_effect=facts_and_verify):
            with self.assertRaises(ValueError):
                recovery.resume(self.root, 'feature')

    def test_ignored_progress_cannot_evade_checkpoint_bracket(self):
        import sys
        from unittest.mock import patch
        from test_workflow import SOURCE
        sys.path.insert(0, str(SOURCE / 'scripts'))
        from sdlc_core import recovery
        self.task()
        summary = self.root / 'docs/context/handoff.md'
        summary.parent.mkdir(parents=True, exist_ok=True)
        summary.write_text('handoff')
        ignore = self.root / '.gitignore'
        ignore.write_text(ignore.read_text() + '\ndocs/tasks/feature/progress.md\n')
        original = recovery.live_facts
        def facts_and_edit(*args):
            result = original(*args)
            p = self.root / 'docs/tasks/feature/progress.md'
            p.write_text(p.read_text() + '\nnew progress\n')
            return result
        with patch.object(recovery, 'live_facts', side_effect=facts_and_edit):
            with self.assertRaises(ValueError):
                recovery.checkpoint(self.root, 'feature', 'docs/context/handoff.md', 'next')

    def test_ignored_summary_cannot_evade_checkpoint_bracket(self):
        import sys
        from unittest.mock import patch
        from test_workflow import SOURCE
        sys.path.insert(0, str(SOURCE / 'scripts'))
        from sdlc_core import recovery
        self.task()
        summary = self.root / 'docs/context/handoff.md'
        summary.parent.mkdir(parents=True, exist_ok=True)
        summary.write_text('old handoff')
        ignore = self.root / '.gitignore'
        ignore.write_text(ignore.read_text() + '\ndocs/context/handoff.md\n')
        original = recovery.content_from
        def read_and_edit(*args):
            result = original(*args)
            summary.write_text('new handoff')
            return result
        with patch.object(recovery, 'content_from', side_effect=read_and_edit):
            with self.assertRaises(ValueError):
                recovery.checkpoint(self.root, 'feature', 'docs/context/handoff.md', 'next')

    def test_resume_detects_new_checkpoint_during_read(self):
        import sys
        from unittest.mock import patch
        from test_workflow import SOURCE
        sys.path.insert(0, str(SOURCE / 'scripts'))
        from sdlc_core import recovery
        self.task()
        self.handoff()
        original = recovery.live_facts
        def facts_and_checkpoint(*args):
            result = original(*args)
            self.data('checkpoint', 'feature', '--summary-file', 'docs/context/handoff.md', '--next-step', '新的下一步')
            return result
        with patch.object(recovery, 'live_facts', side_effect=facts_and_checkpoint):
            with self.assertRaises(ValueError):
                recovery.resume(self.root, 'feature')


if __name__ == '__main__':
    unittest.main()
