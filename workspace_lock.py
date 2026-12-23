"""作業系統鎖保證同一份工作室資料只有一個桌面寫入者。"""
import os
from contextlib import contextmanager

class WorkspaceBusy(Exception):
    pass

@contextmanager
def desktop_lock(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a+b') as stream:
        stream.seek(0)
        if os.name=='nt':
            import msvcrt
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise WorkspaceBusy from exc
        else:
            import fcntl
            try:
                fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise WorkspaceBusy from exc
        yield
