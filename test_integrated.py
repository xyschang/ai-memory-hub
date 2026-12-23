"""驗證瀏覽器與 Agent 並存，且區網只讀取任務摘要。"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import ai_link, engine, journal, phone_preview
from companion import STATES
from hub_storage import DEFAULT_STATE_MESSAGES, bubble_text, messages_for_state

def paired_status(server, *, route='status', **headers):
    server.remote.start_pairing()
    result=server.remote.pair(server.remote.pin,credentials=True)
    headers['Cookie']='mh_view='+result[0]
    return urlopen(Request(server.url+route,headers=headers),timeout=5)


class IntegratedCheck(unittest.TestCase):
    def test_messages_defaults_and_rotation_with_live_notice(self):
        self.assertEqual(set(DEFAULT_STATE_MESSAGES), set(STATES))
        for state in STATES:
            lines = messages_for_state({},state)
            self.assertEqual(len(set(lines)),5)
            for i, line in enumerate(lines):
                self.assertEqual(bubble_text(lines,'即時進度',20*i),'即時進度')
                self.assertEqual(bubble_text(lines,'即時進度',20*i+10),line)
                self.assertEqual(bubble_text(lines,'',20*i),line)
        settings = {'state_messages': {'approval':['我的自訂句'],'idle':[]},'messages':['原有共用']}
        self.assertEqual(messages_for_state(settings,'approval'),['我的自訂句'])
        self.assertEqual(messages_for_state(settings,'idle'),['原有共用'])

    def test_phone_current_qr_path_reserved_port_and_new_assets(self):
        # 保留原埠來重現埠衝突；備用網址、無尾斜線及圖檔都走真正的 HTTP。
        reserved = phone_preview.PreviewServer('127.0.0.1', 0)
        self.addCleanup(reserved.stop)
        server = phone_preview.PreviewServer('127.0.0.1', reserved.server_port, fallback=True).start()
        self.addCleanup(server.stop)
        self.assertNotEqual(server.server_port, reserved.server_port)
        server.probe()
        with urlopen(server.url.rstrip('/'), timeout=3) as response:
            self.assertEqual(response.url, server.url)
            self.assertIn(b'id="characterPicker"', response.read())
        for name in ('ling','xiaonai','tuer'):
            with urlopen(server.url+f'assets/{name}/idle.webp',timeout=3) as response:
                self.assertEqual(response.headers.get_content_type(), 'image/webp')
                self.assertEqual(response.read(4), b'RIFF')
        with urlopen(server.url+'messages.json',timeout=3) as response:
            self.assertEqual(json.load(response), DEFAULT_STATE_MESSAGES)
        for route in ('/status','/old-link/status'):
            with self.assertRaises(HTTPError) as failure:
                urlopen(f'http://127.0.0.1:{server.server_port}' + route, timeout=3)
            self.assertEqual(failure.exception.code, 404)
            failure.exception.close()
        self.assertIsNone(server.peer(), '電腦自測不可算成手機同步')

    def test_phone_restores_tuer_from_legacy_wardrobe(self):
        config = {'companion_id':'tuer','character_image':'assets/tuer/outfits/02_old.png'}
        server = phone_preview.PreviewServer('127.0.0.1',0).start()
        self.addCleanup(server.stop)
        with tempfile.TemporaryDirectory() as tmp, patch.object(journal,'DB',Path(tmp)/'memory.sqlite'), \
                patch.object(phone_preview,'config',return_value=config):
            with paired_status(server) as response:
                data = json.load(response)
            self.assertEqual(data['companionId'],'tuer')
            self.assertEqual(data['characterKey'],'tuer')
            self.assertEqual(data['characterName'],'兔兒')
            image = data['slots']['character_image']['src']
            self.assertEqual(image,'assets/tuer/portrait-idle.webp')
            with urlopen(server.url+image,timeout=3) as response:
                self.assertEqual(response.headers.get_content_type(), 'image/webp')
                self.assertEqual(response.read(4),b'RIFF')
            with self.assertRaises(HTTPError) as blocked:
                paired_status(server,route='media/character_image')
            self.assertEqual(blocked.exception.code,404)
            blocked.exception.close()

    def test_phone_lists_six_presets_and_restores_independent_character(self):
        server = phone_preview.PreviewServer('127.0.0.1',0).start()
        self.addCleanup(server.stop)
        with tempfile.TemporaryDirectory() as tmp, patch.object(journal,'DB',Path(tmp)/'memory.sqlite'), \
                patch.object(phone_preview,'config',return_value={'companion_id':'xiaozi-02'}):
            with paired_status(server) as response:
                data = json.load(response)
            self.assertEqual(data['companionId'],'xiaozi')
            self.assertEqual(data['characterName'],'小紫')
            self.assertEqual(set(data['names']),{'arei','xiaolin','xiaonai','xiaozi','ling','tuer'})
            self.assertEqual(data['slots']['character_image']['src'],'assets/xiaozi/portrait-idle.webp')
            for code in data['names']:
                with urlopen(server.url+f'assets/{code}/portrait-idle.webp',timeout=3) as response:
                    self.assertEqual(response.headers.get_content_type(),'image/webp')
                    self.assertEqual(response.read(4),b'RIFF')
            with self.assertRaises(HTTPError) as blocked:
                urlopen(server.url+'assets/characters/xiaozi-02/portrait-idle.webp',timeout=3)
            self.assertEqual(blocked.exception.code,404)
            blocked.exception.close()

    def test_shared_feed_and_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch.object(journal,'DB',root/'memory.sqlite'),patch.object(engine,'ROOT',root),patch.object(ai_link,'RUNTIME',root/'sessions'):
                session=ai_link.BrowserSession()
                session.update(dict(op='hello',providers=['Claude']))
                session.update(dict(op='room',tab=2,title='聊天室測試',provider='Claude',state='running'))
                src=root/'project';src.mkdir()
                (src/'更新.md').write_text('這次更新加入了手機任務共用進度條。',encoding='utf-8')
                staff=[dict(name=r,role=r,provider=engine.EXTRACT,model='') for r in ['撰寫','核對']]
                directory,record=engine.run('手機更新',src,staff,lambda *_:None)
                self.assertTrue((directory/'客戶說明.md').is_file())
                self.assertEqual(record['status'],'已核對')
                server=phone_preview.PreviewServer('127.0.0.1',0).start()
                try:
                    with paired_status(server) as r:data=json.load(r)
                finally:server.stop();session.close()
                self.assertEqual(set(data['providers']),{'Claude','Studio Agent'})
                agent=next(r for r in data['rooms'] if r['provider']=='Studio Agent')
                self.assertEqual(agent['task_id'],directory.name)
                self.assertEqual(agent['state'],'approval')
                self.assertEqual(agent['label'],'待人工審核 · v1')
                self.assertIsNone(agent['progress'])
                self.assertNotIn('sources',agent)
                self.assertTrue(any(e['kind']=='Studio 任務' for e in data['history']))
                self.assertFalse(any(e['kind']=='自主派工' for e in data['history']))

    def test_cloud_protocols(self):
        from io import BytesIO
        import os
        cases=[('Claude API',{'content':[{'type':'text','text':'文字'}]},'x-api-key','messages'),
               ('Gemini API',{'candidates':[{'content':{'parts':[{'text':'文字'}]}}]},'x-goog-api-key','contents'),
               ('Grok API',{'choices':[{'message':{'content':'文字'}}]},'authorization','messages')]
        for provider,reply,header,field in cases:
            with self.subTest(provider=provider),patch.dict(os.environ,{engine.CLOUD_KEYS[provider]:'fixture'}),patch.object(engine,'urlopen',return_value=BytesIO(json.dumps(reply).encode())) as call:
                self.assertEqual(engine.model(provider,'test','職責','任務'),'文字')
                req=call.call_args.args[0]
                self.assertIn(field,json.loads(req.data))
                self.assertIn(header,{k.lower() for k in req.headers})

    def test_chatgpt_routes_and_dispatches_real_pipeline(self):
        """檢查正式 Responses API 請求與本機任務串接，回應使用測試資料。"""
        from io import BytesIO
        import os
        expected = ['{"intent":"task","reply":"安排撰寫與核對","goal":"手機更新","writer":"甲","reviewer":"乙"}',
                    '手機頁加入共用進度條。 [S1]',
                    '{"pass":true,"reason":"來源與草稿的進度條敘述一致。"}']
        def response(text):
            return BytesIO(json.dumps({'status':'completed','output':[
                {'type':'message','content':[{'type':'output_text','text':text}]}]}).encode())
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'OPENAI_API_KEY':'fixture'}):
            root = Path(tmp)
            source = root/'project'
            source.mkdir()
            (source/'手機更新.md').write_text('這次更新加入手機頁與電腦共用的任務進度條。',encoding='utf-8')
            team = [dict(name=n, role=r, provider=engine.CHATGPT, model='fixture')
                    for n,r in [('甲','撰寫'),('乙','核對')]]
            with patch.object(engine,'urlopen',side_effect=map(response,expected)) as api:
                decision = engine.route(engine.CHATGPT,'fixture','整理手機更新',[],team)
                folder, record = engine.run(decision['goal'],source,team,lambda *_:None,
                                            out=root/'tasks',assignments=decision)
            self.assertEqual(record['status'],'已核對')
            self.assertIn('[S1]',(folder/'客戶說明.md').read_text(encoding='utf-8'))
            requests = [call.args[0] for call in api.call_args_list]
            self.assertEqual(len(requests), 3)
            self.assertTrue(all(request.full_url=='https://api.openai.com/v1/responses' for request in requests))
            payloads = [json.loads(request.data) for request in requests]
            self.assertTrue(all(not payload['store'] for payload in payloads))
            self.assertEqual(payloads[0]['text']['format']['schema'],engine.ROUTE_SCHEMA)
            self.assertIn('任務進度條',payloads[1]['input'])
            self.assertEqual(payloads[2]['text']['format']['schema'],engine.REVIEW_SCHEMA)
