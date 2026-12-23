"""檢查手機配對、撤銷、同來源及角色模型接力。"""
import json
import time
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from PIL import Image

from companion import sprite
from phone_preview import PreviewServer, ROOT
from remote_access import RemoteAccess, PAIR_LIFETIME
from social_dialogue import generate_exchange


class RemoteCheck(unittest.TestCase):
    def test_remote_lifetime_revoke_and_replay(self):
        clock = [0]
        remote = RemoteAccess(clock=lambda:clock[0])
        self.assertIsNone(remote.pair('00000000'))
        pin = remote.start_pairing()
        clock[0] += PAIR_LIFETIME
        self.assertIsNone(remote.pair(pin))
        pin = remote.start_pairing()
        token = remote.pair(pin)
        self.assertIsNone(remote.pair(pin))
        first, second = 'a'*20,'b'*20
        self.assertEqual(remote.submit(token,'ask','你好',first)[0],202)
        request = remote.take()
        self.assertIsNone(remote.take())
        self.assertEqual(remote.submit(token,'ask','第二次',second)[0],409)
        remote.finish(request,'finished','你好')
        self.assertEqual(remote.submit(token,'extract','手機更新',second)[0],202)
        self.assertEqual(remote.submit(token,'ask','你好',first)[1]['state'],'finished')
        remote.revoke()
        self.assertIsNone(remote.report(token))
        self.assertIsNone(remote.take())

    def test_private_gateway_route_and_sync(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        import phone_preview
        identity = {'BackendState':'Running','Self':{'DNSName':'studio.team.ts.net.'}}
        with patch.object(phone_preview.shutil,'which',return_value='tailscale'), patch.object(
                phone_preview.subprocess,'run',return_value=SimpleNamespace(stdout=json.dumps(identity),returncode=0)):
            self.assertEqual(phone_preview.tailscale_origin(),'https://studio.team.ts.net')
        server = PreviewServer('127.0.0.1',0,https_origin='https://studio.team.ts.net').start()
        self.addCleanup(server.stop)
        self.assertEqual(server.server_address[0],'127.0.0.1')
        prefix = f'http://127.0.0.1:{server.server_port}'+server.prefix
        with urlopen(prefix+'health',timeout=3) as response:
            self.assertEqual(json.load(response)['service'],'memory-hub')
        self.assertIsNone(server.peer())
        with patch.object(phone_preview.journal,'entries',return_value=[]):
            pin = server.remote.start_pairing()
            read,_,_=server.remote.pair(pin,credentials=True)
            request = Request(prefix+'status',headers={'Tailscale-User-Login':'test@fixture.invalid',
                                                      'Cookie':'mh_view='+read})
            with urlopen(request,timeout=3) as response:
                self.assertEqual(response.status,200)
                json.load(response)
        # 狀態回應送出後才記錄同步，測試給伺服器執行緒時間完成記錄。
        deadline = time.monotonic()+1
        peer = server.peer()
        while peer is None and time.monotonic()<deadline:
            time.sleep(.01)
            peer = server.peer()
        self.assertIsNotNone(peer)
        self.assertEqual(peer[0],'私人 HTTPS')
        pin = server.remote.start_pairing()
        proxy_request = Request(prefix+'pair',headers={'Origin':server.origin,'Content-Type':'application/json'},
                                data=json.dumps({'pin':pin}).encode('utf8'))
        with urlopen(proxy_request,timeout=3) as response:
            self.assertIn('token',json.load(response))

    def test_local_http_origin_and_auth(self):
        server = PreviewServer('127.0.0.1',0).start()
        self.addCleanup(server.stop)
        def post(route,body,expected,token=None,origin=None):
            headers = {'Origin': origin or server.origin,'Content-Type':'application/json'}
            if token:
                headers['Authorization'] = 'Bearer '+token
            request = Request(server.url+route,data=json.dumps(body).encode(),headers=headers)
            try:
                response = urlopen(request,timeout=3)
            except HTTPError as exc:
                response = exc
            with response:
                self.assertEqual(response.code,expected)
                return json.load(response)
        submit = {'action':'extract','text':'手機版更新紀錄','id':'b'*32}
        post('submit',submit,403)
        pin = server.remote.start_pairing()
        post('pair',{'pin':pin},403,origin='https://other.test')
        token = post('pair',{'pin':pin},200)['token']
        post('submit',submit,202,token)
        self.assertEqual(server.remote.take().text,'手機版更新紀錄')

    def test_model_to_model_dialogue(self):
        a = dict(label='阿澪',role='協調',provider='ChatGPT Agent',model='alpha')
        b = dict(label='小奈',role='核對',provider='Ollama',model='beta')
        replies = iter(('我想先了解你最在意哪個細節。','我想先把引文和正文對齊。'))
        calls = []
        def ask(provider,name,_rules,prompt):
            calls.append((provider,name,json.loads(prompt)))
            return next(replies)
        self.assertEqual(generate_exchange(a,b,'辦公室',ask)[1],'我想先把引文和正文對齊。')
        self.assertEqual(calls[1][0:2],('Ollama','beta'))
        self.assertEqual(calls[1][2]['對方上一句'],'我想先了解你最在意哪個細節。')

    def test_portrait_animation_has_fixed_silhouette(self):
        path = ROOT / sprite('idle','arei',portrait=True)
        with Image.open(path) as clip:
            self.assertGreater(clip.n_frames,2)
            first = clip.convert('RGBA')
            clip.seek(2)
            self.assertEqual(first.getchannel('A').tobytes(),clip.convert('RGBA').getchannel('A').tobytes())
            self.assertNotEqual(first.tobytes(),clip.convert('RGBA').tobytes())
