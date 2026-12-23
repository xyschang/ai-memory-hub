"""一般問答的資料範圍與既有手機派工相容性。"""
import json
import unittest
from unittest.mock import patch

from engine import CHATGPT, answer_question
from remote_access import RemoteAccess


class GeneralQuestions(unittest.TestCase):
    def test_only_recent_context_reaches_model(self):
        history = [dict(who='你', text=str(i)) for i in range(12)]
        with patch('engine.openai_response', return_value='這是即時回答') as call:
            self.assertEqual(answer_question(CHATGPT, 'chosen', '新問題', history), '這是即時回答')
        prompt = json.loads(call.call_args.args[2])
        self.assertEqual(prompt, {'近期對話': history[-10:], '問題': '新問題'})
        self.assertEqual(call.call_args.args[0], 'chosen')

    def test_connection_error_is_visible(self):
        with patch('engine.model', side_effect=ValueError('連線中斷')):
            with self.assertRaisesRegex(ValueError, '連線中斷'):
                answer_question(CHATGPT, 'chosen', '請問', [])

    def test_mobile_question_requires_write_pairing(self):
        remote = RemoteAccess()
        read, _, _ = remote.pair(remote.start_pairing(write=False), credentials=True)
        self.assertEqual(remote.submit(read, 'question', '新問題', 'x'*16)[0], 403)
        token = remote.pair(remote.start_pairing())
        self.assertEqual(remote.submit(token, 'question', '新問題', 'x'*16)[0], 202)
        self.assertEqual(remote.take().action, 'question')
