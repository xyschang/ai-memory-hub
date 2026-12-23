"""複查發布阻擋項，使用隔離專案、資料庫與交付資料夾。"""
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import ai_link
import engine
import human_review as review
import journal
import phone_preview
import team_feed


SOURCE = '驗收關鍵內容的正確引文。'
REVISION = '獨立複查的新核驗段落 [S1]'


class ReviewDelivery(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(TemporaryDirectory()))
        self.project = self.root / '專案'
        self.project.mkdir()
        (self.project / '來源.md').write_text(SOURCE, encoding='utf8')
        for module, attr, value in (
            (journal, 'DB', self.root / 'isolated.sqlite3'),
            (journal, 'problem', ''),
            (engine, 'ROOT', self.root),
            (review, 'ROOT', self.root / 'work' / 'tasks'),
            (ai_link, 'RUNTIME', self.root / 'browser'),
        ):
            stack.enter_context(patch.object(module, attr, value))

    def run_task(self):
        staff = [dict(name=role, role=role, provider=engine.EXTRACT) for role in ('撰寫', '核對')]
        out, record = engine.run('驗收關鍵內容', self.project, staff, lambda *_: None)
        self.assertEqual(record['status'], '已核對')
        return out

    def decide(self, task, version, action, reason='隔離驗收裁定', **kwargs):
        return review.apply(task.name, version, action, reason, '隔離審核員',
                            folder=str(self.project), **kwargs)

    def revised(self, task):
        self.decide(task, 1, 'return')
        initial = review.detail(task.name)['draft']
        self.decide(task, 1, 'revision', draft=initial+'\n\n'+REVISION)
        return initial

    def assert_summary(self, task, state, version, label):
        desktop = next(row for row in team_feed.rooms(time.time()) if row['task_id'] == task.name)
        phone = next(row for row in phone_preview.status()['rooms'] if row['task_id'] == task.name)
        for row in (desktop, phone):
            self.assertEqual((row['state'], row['review_version'], row['progress']), (state, version, None))
        self.assertEqual(ai_link.room_label(desktop), label)
        self.assertEqual(phone['label'], label)

    def test_latest_review_sync_and_approval_metric(self):
        task = self.run_task()
        self.assert_summary(task, 'approval', 1, '待人工審核 · v1')
        self.assertEqual(team_feed.today_metrics(), (0, 0, 0))
        self.decide(task, 1, 'return')
        self.assert_summary(task, 'revision_requested', 1, '退回修訂 · v1')
        self.assertEqual(team_feed.today_metrics(), (0, 0, 1))
        self.decide(task, 1, 'revision', draft=review.detail(task.name)['draft']+'\n\n'+REVISION)
        self.assert_summary(task, 'approval', 2, '待人工審核 · v2')
        with self.assertRaises(review.ReviewConflict):
            self.decide(task, 1, 'approve')
        self.decide(task, 2, 'approve')
        self.assert_summary(task, 'approved', 2, '人工已批准 · v2')
        self.assertEqual(team_feed.today_metrics(), (1, 0, 0))

    def test_export_blocks_every_unapproved_state_and_wrong_scope(self):
        task = self.run_task()
        folder = str(self.project)
        with self.assertRaises(review.ReviewConflict):
            review.export_approved(task.name, 1, folder)
        self.decide(task, 1, 'return')
        with self.assertRaises(review.ReviewConflict):
            review.export_approved(task.name, 1, folder)
        self.decide(task, 1, 'revision', draft=review.detail(task.name)['draft']+'\n\n'+REVISION)
        with self.assertRaises(review.ReviewConflict):
            review.export_approved(task.name, 2, folder)
        self.decide(task, 2, 'reject')
        self.assert_summary(task, 'rejected', 2, '人工已拒絕 · v2')
        with self.assertRaises(review.ReviewConflict):
            review.export_approved(task.name, 2, folder)
        self.assertEqual(list(task.glob('*已批准*')), [])
        approved = self.run_task()
        self.decide(approved, 1, 'approve')
        with self.assertRaises(review.ReviewConflict):
            review.export_approved(approved.name, 1, str(self.root / '別的專案'))
        self.assertIn('批准版本：v1', review.export_approved(approved.name, 1, folder).read_text(encoding='utf8'))

    def test_v2_export_retry_is_idempotent_and_retains_v1(self):
        task = self.run_task()
        workpaper = (task / '客戶說明.md').read_bytes()
        initial = self.revised(task)
        self.decide(task, 2, 'approve', '同意 v2 後取件')
        with self.assertRaises(review.ReviewConflict):
            review.export_approved(task.name, 1, str(self.project))
        previous_names = set(task.iterdir())
        with patch.object(review.os, 'link', side_effect=PermissionError('隔離寫檔拒絕')):
            with self.assertRaises(PermissionError):
                review.export_approved(task.name, 2, str(self.project))
        self.assertEqual(set(task.iterdir()), previous_names)
        output = review.export_approved(task.name, 2, str(self.project))
        text = output.read_text(encoding='utf8')
        for expected in (REVISION, '來源.md 第 1 行：'+SOURCE, task.name, '批准版本：v2',
                         '人工已批准', '隔離審核員', '同意 v2 後取件', ' UTC'):
            self.assertIn(expected, text)
        stamp = output.stat().st_mtime_ns
        self.assertEqual(review.export_approved(task.name, 2, str(self.project)), output)
        self.assertEqual(output.stat().st_mtime_ns, stamp)
        self.assertEqual((task / '客戶說明.md').read_bytes(), workpaper)
        history = review.detail(task.name)['history']
        self.assertEqual([event['version'] for event in history], [1, 2, 2])
        self.assertEqual(history[0]['draft_after'], initial)
        output.write_text('隔離環境手動修改', encoding='utf8')
        with self.assertRaises(FileExistsError):
            review.export_approved(task.name, 2, str(self.project))
        self.assertEqual(output.read_text(encoding='utf8'), '隔離環境手動修改')

    def test_legacy_complete_without_approval_cannot_claim_delivery(self):
        task = self.run_task()
        with journal.connection() as db:
            db.execute("UPDATE studio_feed SET state='complete' WHERE id=?", (task.name,))
            db.execute('DELETE FROM human_review WHERE task_id=?', (task.name,))
        self.assert_summary(task, 'approval', None, '待人工審核')
        with patch.object(journal, 'problem', '隔離資料庫離線'):
            self.assertEqual(team_feed.rooms(time.time()), [])

    def test_recovered_reviews_appear_without_feed_rows(self):
        with patch.object(journal, 'problem', '隔離資料庫離線'):
            task = self.run_task()
        review.reconcile(str(self.project))
        self.assert_summary(task, 'approval', 1, '待人工審核 · v1')

