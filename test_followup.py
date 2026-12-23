"""補資料、角色核對失敗及未授權摘要的迴歸測試。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import engine
import human_review as review
import journal
import task_followup as follow


class Followup(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.project=self.root/'測試專案'
        self.project.mkdir()
        for module,key,value in ((engine,'ROOT',self.root),(review,'ROOT',self.root/'work'/'tasks'),
                                 (journal,'DB',self.root/'隔離.sqlite'),(journal,'problem','')):
            self.enterContext(patch.object(module,key,value))
        self.staff=[dict(name=role,role=role,provider=engine.EXTRACT) for role in ('撰寫','核對')]
        self.emit=lambda *_:None
        task,_=engine.run('摘要香港行程',self.project,self.staff,self.emit)
        self.task=task.name
        self.file=self.root/'香港.md'
        self.file.write_text('香港行程包括可以安排在第二天下午的自由活動。',encoding='utf8')

    def resume(self):
        return engine.resume_sources(self.task,str(self.project),self.file,self.emit)

    def test_model_markdown_keeps_code_and_paths(self):
        code='~~~\n'+r'\n\n- 程式範例'+'\n~~~\n'
        path=r'C:\notes\new'
        self.assertEqual(engine.markdown_draft(code+r'\n\n- 行程'+'\n'+path),code+'\n- 行程\n'+path)
        self.assertEqual(engine.markdown_draft('```markdown\n正文\n```'),'正文')

    def test_wrapping_old_text_does_not_advance_version(self):
        _,record=self.resume()
        review.apply(self.task,1,'return','請修訂','測試者')
        with patch.object(engine,'model',return_value='```markdown\n'+record['draft']+'\n```'):
            with self.assertRaisesRegex(ValueError,'尚未修改'):
                follow.revise(self.task,1,str(self.project),(engine.LOCAL,'qwen3'),self.emit)
        self.assertEqual(review.detail(self.task)['version'],1)

    def test_resume_preserves_task_and_scope(self):
        self.assertEqual(follow.source_requests(str(self.project))[0]['task_id'],self.task)
        with self.assertRaises(ValueError):
            engine.resume_sources(self.task,'其他專案',self.file,self.emit)
        self.assertEqual(engine.resume_sources(self.task,str(self.project),self.project,self.emit)[1]['status'],'受阻')
        task,record=self.resume()
        self.assertEqual(task.name,self.task)
        self.assertEqual(record['sources'][0]['file'],self.file.name)
        self.assertGreater(len(record['events']),5)
        self.assertEqual(follow.source_requests(str(self.project)),[])
        with self.assertRaises(ValueError):self.resume()
        self.assertEqual(len(list(review.ROOT.iterdir())),1)

    def test_reviewer_can_block_revision_and_reason_stays_private(self):
        self.resume()
        review.apply(self.task,1,'return','請說明第二天下午的安排','驗收員')
        with patch.object(engine,'model',side_effect=['變更稿 [S1]','{"pass":false,"reason":"缺少時間"}']*2):
            with self.assertRaisesRegex(ValueError,'缺少時間'):
                follow.revise(self.task,1,str(self.project),(engine.LOCAL,'qwen3'),self.emit)
        detail=review.detail(self.task)
        self.assertEqual((detail['version'],detail['state']),(1,'退回修訂'))
        self.assertNotIn('return_reason',review.listing(str(self.project))[0])
        self.assertEqual(review.listing(str(self.project),with_reason=True)[0]['return_reason'],'請說明第二天下午的安排')
        self.assertEqual(follow.latest_changes(detail),'')
