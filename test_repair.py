"""修復候選版的隔離故障與權限回歸。"""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import ai_link
import human_review
import journal
import phone_preview
from character_library import ROOT
from version_info import PRODUCT, MOBILE_LIVE, MOBILE_INSTALL
from workspace_lock import desktop_lock


def call(server,route,data=None,headers=None,context=None):
    headers=dict(headers or {})
    if data is not None:
        headers.update({'Origin':server.origin,'Content-Type':'application/json'})
    request=Request(server.url+route,json.dumps(data).encode() if data is not None else None,headers)
    try:
        response=urlopen(request,timeout=4,context=context)
    except HTTPError as exc:
        response=exc
    with response:
        return response.code,response.headers,response.read()


class Repair(unittest.TestCase):
    def setUp(self):
        box=tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.root=Path(box.name)
        self.db=self.root/'test.sqlite'
        self.enterContext(patch.object(journal,'DB',self.db))
        self.enterContext(patch.object(journal,'problem',''))

    def test_database_recovery_and_original_bytes(self):
        corrupt=b'corrupt test bytes'
        self.db.write_bytes(corrupt)
        self.assertFalse(journal.check())
        self.assertIn('損毀',journal.problem)
        self.assertEqual(journal.entries(),[])
        self.assertEqual(self.db.read_bytes(),corrupt)
        self.db=self.db.rename(self.root/'preserved.sqlite')
        self.assertEqual(self.db.read_bytes(),corrupt)
        self.assertTrue(journal.check())
        journal.release('isolated')
        journal.backup(self.root/'backed-up.sqlite')
        with self.assertRaises(FileExistsError):
            journal.backup(self.root/'backed-up.sqlite')
        with closing(sqlite3.connect(journal.DB)) as other:
            other.execute('BEGIN EXCLUSIVE')
            self.assertFalse(journal.check())
            self.assertIn('使用中',journal.problem)
            other.rollback()
        self.assertTrue(journal.check())
        self.assertEqual(journal.entries()[0]['title'],'已開啟 isolated')

    def test_readonly_database_classified(self):
        self.assertTrue(journal.check())
        readonly=sqlite3.connect(self.db.absolute().as_uri()+'?mode=ro',uri=True)
        self.addCleanup(readonly.close)
        with patch.object(journal.sqlite3,'connect',return_value=readonly):
            self.assertFalse(journal.check())
        self.assertIn('權限',journal.problem)

    def test_two_writers_cannot_open_same_workspace(self):
        path=self.root/'desktop.lock'
        child="from pathlib import Path; import sys; from workspace_lock import desktop_lock; exec('with desktop_lock(Path(sys.argv[1])): print(99)')"
        with desktop_lock(path):
            result=subprocess.run([sys.executable,'-c',child,str(path)],capture_output=True,timeout=4)
            self.assertNotEqual(result.returncode,0)
            self.assertIn(b'WorkspaceBusy',result.stderr)
        result=subprocess.run([sys.executable,'-c',child,str(path)],capture_output=True,timeout=4)
        self.assertEqual(result.stdout.strip(),b'99')

    def start(self,**kw):
        server=phone_preview.PreviewServer('127.0.0.1',0,**kw).start()
        self.addCleanup(server.stop)
        return server

    def pairing(self,server,*,write=True,review=False,context=None):
        pin=server.remote.start_pairing(write=write,review=review,reviewer='本機測試員')
        code,headers,data=call(server,'pair',{'pin':pin},context=context)
        self.assertEqual(code,200)
        value=json.loads(data)
        return {'Cookie':headers['Set-Cookie'].split(';',1)[0]},value,headers['Set-Cookie']

    def test_phone_read_write_tokens_expiry_and_replay(self):
        server=self.start()
        request={'id':'1'*20,'text':'測試資料','action':'extract'}
        self.assertEqual(call(server,'status')[0],403)
        self.assertEqual(call(server,'reviews')[0],403)
        self.assertEqual(call(server,'media/character_image')[0],403)
        self.assertEqual(call(server,'remote-result')[0],403)
        self.assertEqual(call(server,'submit',request)[0],403)
        readonly,tokens,cookie=self.pairing(server,write=False)
        self.assertIn('HttpOnly',cookie)
        self.assertEqual(tokens['token'],'')
        self.assertEqual(call(server,'status',headers=readonly)[0],200)
        self.assertEqual(call(server,'submit',request,readonly)[0],403)
        auth,tokens,_=self.pairing(server)
        self.assertEqual(call(server,'status',headers=readonly)[0],403)
        bearer={'Authorization':'Bearer '+tokens['token']}
        self.assertEqual(call(server,'status',headers=bearer)[0],403)
        self.assertEqual(call(server,'submit',request,auth)[0],403)
        self.assertEqual(call(server,'submit',request,bearer)[0],202)
        self.assertEqual(call(server,'submit',request,bearer)[0],202)
        self.assertIsNotNone(server.remote.take())
        self.assertIsNone(server.remote.take())
        server.remote.revoke()
        self.assertEqual(call(server,'status',headers=auth)[0],403)
        self.assertEqual(call(server,'submit',request,bearer)[0],403)
        auth,tokens,_=self.pairing(server)
        then=server.remote.session_until+1
        server.remote.clock=lambda:then
        self.assertEqual(call(server,'status',headers=auth)[0],403)
        self.assertEqual(call(server,'submit',request,{'Authorization':'Bearer '+tokens['token']})[0],403)

    def test_no_plain_lan_listener(self):
        with self.assertRaisesRegex(ValueError,'HTTPS'):
            phone_preview.PreviewServer('192.168.51.6',0)

    def test_https_loopback_requires_trusted_certificate(self):
        cert,key=self.root/'cert.pem',self.root/'key.pem'
        if os.name!='nt':
            self.skipTest('測試憑證使用 Windows PowerShell .NET API')
        script=(
            "$rsa=[System.Security.Cryptography.RSA]::Create(2048);"
            "$req=[System.Security.Cryptography.X509Certificates.CertificateRequest]::new("
            "'CN=127.0.0.1',$rsa,[System.Security.Cryptography.HashAlgorithmName]::SHA256,"
            "[System.Security.Cryptography.RSASignaturePadding]::Pkcs1);"
            "$san=[System.Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder]::new();"
            "$san.AddIpAddress([System.Net.IPAddress]::Parse('127.0.0.1'));"
            "$req.CertificateExtensions.Add($san.Build());"
            "$cert=$req.CreateSelfSigned([System.DateTimeOffset]::Now.AddMinutes(-1),[System.DateTimeOffset]::Now.AddHours(1));"
            "[IO.File]::WriteAllText($args[0],$cert.ExportCertificatePem());"
            "[IO.File]::WriteAllText($args[1],$rsa.ExportPkcs8PrivateKeyPem());"
        )
        file=self.root/'cert.ps1'
        file.write_text(script,encoding='utf8')
        command=os.environ.get('REPAIR_PWSH','pwsh')
        subprocess.run([command,'-NoProfile','-File',str(file),str(cert),str(key)],check=True,timeout=12)
        server=self.start(tls=phone_preview.lan_tls(cert,key))
        with self.assertRaises(Exception) as refused:
            call(server,'health')
        self.assertIsInstance(refused.exception.reason,ssl.SSLCertVerificationError)
        context=ssl.create_default_context(cafile=str(cert))
        self.assertEqual(call(server,'health',context=context)[0],200)
        auth,_,cookie=self.pairing(server,context=context)
        self.assertIn('Secure',cookie)
        self.assertEqual(call(server,'status',headers=auth,context=context)[0],200)

    def test_atomic_human_decisions_and_review_roles(self):
        record={'folder':'A','goal':'隔離測試','draft':'初稿 [S1]',
                'sources':[{'id':'S1','file':'來源.md','line':2,'text':'隔離來源'}]}
        identifier='20261122-120000-abcdef01'
        second='20261122-120001-abcdef02'
        human_review.register(identifier,record)
        human_review.register(second,record|{'folder':'B'})
        server=self.start(review_project=lambda:'A')
        read,plain,_=self.pairing(server)
        req={'id':identifier,'version':1,'action':'return','reason':'需補充'}
        with self.subTest('讀取摘要不授予裁定'):
            self.assertEqual(len(json.loads(call(server,'reviews',headers=read)[2])['rows']),1)
            self.assertEqual(call(server,'reviews/'+identifier,headers=read)[0],403)
            self.assertEqual(call(server,'review-decision',req,read)[0],403)
        read,grants,_=self.pairing(server,write=False,review=True)
        headers=read|{'Authorization':'Bearer '+grants['reviewToken']}
        self.assertEqual(call(server,'reviews/'+second,headers=headers)[0],404)
        self.assertEqual(json.loads(call(server,'reviews/'+identifier,headers=headers)[2])['draft'],'初稿 [S1]')
        self.assertEqual(call(server,'review-decision',req,headers)[0],200)
        self.assertEqual(call(server,'review-decision',req,headers)[0],409)
        human_review.apply(identifier,1,'revision','依退回要求修訂','桌面測試員',folder='A',draft='更新草稿 [S1]')
        self.assertEqual(call(server,'review-decision',req|{'version':2,'action':'approve'},headers)[0],200)
        actual=human_review.detail(identifier,'A')
        self.assertEqual(actual['version'],2)
        self.assertEqual(actual['state'],'人工已批准')
        self.assertEqual(actual['history'][1]['draft_before'],'初稿 [S1]')
        self.assertEqual(actual['history'][1]['draft_after'],'更新草稿 [S1]')
        self.assertEqual(actual['history'][2]['actor'],'本機測試員')
        human_review.apply(second,1,'reject','此稿不採用','桌面測試員',folder='B')
        self.assertEqual(human_review.detail(second,'B')['state'],'人工已拒絕')

    def test_mixed_feed_limit_and_session_retention(self):
        import team_feed
        now=time.time()
        runtime=self.root/'status'
        runtime.mkdir()
        items={}
        for i in range(59):
            items[str(i)]={'provider':'Claude','state':'running','title':str(i),'seen':now,
                           'changed':now-i-1}
        items['old']={'provider':'Claude','state':'running','title':'old','seen':now,'changed':now-90000}
        session=runtime/'isolated.json'
        session.write_text(json.dumps(dict(seen=now,providers=['Claude'],rooms=items)),encoding='utf8')
        with journal.connection() as db:
            db.execute('CREATE TABLE studio_feed(id TEXT, title TEXT, project TEXT, state TEXT, activity TEXT, changed REAL)')
            for i in range(55):
                db.execute('INSERT INTO studio_feed VALUES(?,?,?,?,?,?)',
                           ('id'+str(i),'任務','隔離','complete','已完成',now-i-.5))
        with patch.object(ai_link,'RUNTIME',runtime):
            online,providers,rows=ai_link.read_status(now)
        self.assertTrue(online)
        self.assertEqual(len(rows),50)
        self.assertEqual(set(providers),{'Claude',team_feed.PROVIDER})
        self.assertTrue(all(x['changed']>now-86400 for x in rows))
        self.assertEqual([x['changed'] for x in rows],sorted([x['changed'] for x in rows],reverse=True))
        self.assertEqual(len(json.loads(session.read_bytes())['rooms']),60)
        with journal.connection() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM studio_feed').fetchone()[0],55)
            db.execute("UPDATE studio_feed SET state='running',changed=?",(now-450,))
            db.execute("UPDATE studio_feed SET state='complete',changed=? WHERE id='id54'",(now-600,))
        # 活躍／完成項目優先。此筆若在 Studio 端先限 50，就會消失。
        with patch.object(ai_link,'RUNTIME',self.root/'no-sessions'):
            _,_,rows=ai_link.read_status(now)
        self.assertEqual(rows[0]['id'],'studio:id54')
        self.assertEqual(rows[0]['state'],'approval')
        self.assertIsNone(rows[0]['progress'])
        self.assertIsNone(rows[0]['review_version'])

    def test_product_version_consistency(self):
        self.assertEqual(MOBILE_LIVE,PRODUCT)
        journal.release('v2.0')
        journal.release('Studio 2.8')
        journal.release('Memory Hub Studio '+PRODUCT)
        self.assertEqual([event['title'] for event in journal.entries()],
                         ['已開啟 Memory Hub Studio '+PRODUCT,'已開啟 Memory Hub Studio 2.8','已開啟 Memory Hub 核心 v2.0'])
        self.assertEqual(json.loads((ROOT/'mobile_install/version.json').read_bytes())['version'],MOBILE_INSTALL)
        server=self.start()
        self.assertEqual(call(server,'version.js')[2],f'const LIVE_VERSION = "{PRODUCT}";'.encode())
        src=(ROOT/'mobile/mobile.js').read_text(encoding='utf8')
        self.assertIn("'桌面已離線 · v'+LIVE_VERSION",src)
        self.assertNotIn('v2.5',src)
