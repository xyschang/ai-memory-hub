"""以受控 HTTP 回覆驗證模型介面；另獨立測試本機檢索與逐字核對。"""
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen, Request
import engine

class Protocol(BaseHTTPRequestHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert self.path.endswith('/api/chat') and body['model']=='fixture'
        system=body['messages'][0]['content']
        if '意圖' in system:
            answer='{"intent":"task","reply":"安排撰寫與核對","goal":"版本更新紀錄","writer":"甲","reviewer":"乙"}'
        elif '獨立核對' in system:
            answer='{"pass":true,"reason":"核對範例引用。"}'
        else:answer='新版增加進度條。 [S1]'
        data=json.dumps({'message':{'content':answer}}).encode()
        self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def log_message(self,*args):pass

class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.src=self.root/'src';self.src.mkdir()
        (self.src/'版本更新紀錄.txt').write_text('本次版本更新增加手機即時任務進度條。',encoding='utf-8')
        self.team=[dict(name=n,role=r,model='fixture',provider=engine.LOCAL) for n,r in [('甲','撰寫'),('乙','核對')]]
    def execute(self,goal):
        return engine.run(goal,self.src,self.team,lambda *args:None,out=self.root/'tasks')
    def test_protocol(self):
        server=HTTPServer(('127.0.0.1',0),Protocol)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def local(req,timeout):
            return urlopen(Request(f'http://127.0.0.1:{server.server_port}/api/chat',data=req.data,headers=req.headers),timeout=timeout)
        try:
            with patch.object(engine,'urlopen',side_effect=local):
                d=engine.route(engine.LOCAL,'fixture','整理版本更新紀錄',[],self.team)
                path,row=self.execute(d['goal'])
                self.assertEqual(row['status'],'已核對');self.assertTrue((path/'客戶說明.md').exists())
        finally:server.shutdown();server.server_close();thread.join()
    def test_no_source(self):
        self.assertEqual(self.execute('zzzz')[1]['status'],'受阻')
    def test_false_citation(self):
        with patch.object(engine,'model',side_effect=['錯誤的引用 [S8]','{"pass":true,"reason":"測試"}']):
            self.assertEqual(self.execute('版本更新')[1]['status'],'待修訂')
    def test_offline(self):
        for m in self.team:m['provider']=engine.EXTRACT
        path,row=self.execute('版本更新')
        self.assertEqual(row['status'],'已核對');self.assertIn('第 1 行',(path/'客戶說明.md').read_text(encoding='utf-8'))
    def test_blocked(self):
        with patch.object(engine,'model',side_effect=ValueError('模型離線')):
            path,row=self.execute('版本更新')
            self.assertEqual(row['status'],'受阻');self.assertFalse((path/'客戶說明.md').exists())

if __name__=='__main__':unittest.main()
