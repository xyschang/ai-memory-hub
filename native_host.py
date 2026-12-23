"""Chromium native host, exclusively stdin/stdout. No network listener."""
import json
import os
import struct
import sys
from ai_link import BrowserSession, HOST_VERSION


def serve(inp, out):
    session = BrowserSession()
    try:
        while True:
            header = inp.read(4)
            if len(header)!=4:
                return
            size = struct.unpack('=I',header)[0]
            if not 0 < size <= 8192:
                return
            raw = inp.read(size)
            if len(raw)!=size:
                return
            try:
                message=json.loads(raw)
                session.update(message)
                reply=json.dumps({'ok':True,'version':HOST_VERSION,'tab':message.get('tab') if message.get('op')=='room' else None}).encode('utf8')
            except (ValueError,KeyError,TypeError,OSError):
                reply = b'{"ok":false}'
            out.write(struct.pack('=I',len(reply))+reply)
            out.flush()
    finally:
        session.close()


if __name__=='__main__':
    if os.name=='nt':
        import msvcrt
        for stream in (sys.stdin,sys.stdout):
            msvcrt.setmode(stream.fileno(),os.O_BINARY)
    serve(sys.stdin.buffer,sys.stdout.buffer)
