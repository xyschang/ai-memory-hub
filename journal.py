"""Device-local history shared by the desktop app and its native host."""
import hashlib
import sqlite3
from contextlib import closing, contextmanager
from functools import wraps
from tempfile import NamedTemporaryFile
from pathlib import Path

DB = Path(__file__).with_name('hub_memory.sqlite3')
LABELS = dict(companion_id='預設人物',scene_id='人物場景',character_names='人物名稱',speech_positions='對話框位置',theme='配色',font_family='字體',font_scale='文字倍率',background_dim='背景暗度',
              character_scale='人物倍率',character_offset_x='人物水平位置',character_offset_y='人物垂直位置',
              show_demo='示範資料',show_dev_buttons='測試按鈕',character_image='人物',character_bg_image='人物背景',
              system_bg_image='主畫面背景',messages='共用句子',state_messages='狀態句子',link_browser='連接瀏覽器',
              weather_mode='天氣模式',weather_place='天氣地點')

class MemoryUnavailable(RuntimeError):
    """保留 SQLite 原因與適合顯示的中文說明。"""

problem = ''

def describe(exc):
    category = getattr(exc,'sqlite_errorcode',0) & 255
    if category in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED):
        return '記憶資料庫正在使用中。請關閉占用程式，再重試。'
    if category in (sqlite3.SQLITE_NOTADB,sqlite3.SQLITE_CORRUPT):
        return '記憶資料庫已損毀。請保留原檔並以已驗證備份還原。'
    if category in (sqlite3.SQLITE_READONLY,sqlite3.SQLITE_PERM,sqlite3.SQLITE_CANTOPEN):
        return '無法開啟或寫入記憶資料庫。請檢查資料夾及資料庫權限。'
    return '記憶資料庫暫時無法使用。請保留原檔並重試。'

def optional(default):
    """紀錄無法使用時，讓工作室保留本機資料及受限操作。"""
    def decorate(function):
        @wraps(function)
        def invoke(*args,**kwargs):
            if problem:
                return default() if callable(default) else default
            try:
                return function(*args,**kwargs)
            except MemoryUnavailable:
                return default() if callable(default) else default
        return invoke
    return decorate

@contextmanager
def connection():
    global problem
    try:
        with _connection() as db:
            yield db
    except (sqlite3.Error,OSError) as exc:
        problem=describe(exc)
        raise MemoryUnavailable(problem) from exc

@contextmanager
def _connection():
    with closing(sqlite3.connect(DB, timeout=.25)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, stamp INTEGER DEFAULT (strftime('%s','now')), kind TEXT, title TEXT, detail TEXT, token TEXT UNIQUE)")
        db.execute("CREATE TABLE IF NOT EXISTS runs(room TEXT PRIMARY KEY, cycle INTEGER, closed INTEGER)")
        yield db

@optional(None)
def release(version):
    with connection() as db:
        db.execute("INSERT OR IGNORE INTO events(kind,title,detail,token) VALUES(?,?,?,?)",
                   ('版本','已開啟 '+version,'工作室產品版本','release:'+version))

def display(key, value):
    if key.endswith('_image'):
        return str(value).replace('\\','/').rsplit('/',1)[-1] if value else '預設'
    if key=='weather_place': return str(value[2]) if isinstance(value,list) and len(value)==3 else '未指定'
    if key=='weather_mode': return {'auto':'目前位置','city':'指定城市','off':'關閉'}.get(value,'未設定')
    if key=='messages': return '、'.join(value) or '無'
    if key=='state_messages': return '、'.join(f'{s}（{len(lines)} 句）' for s,lines in value.items()) or '沿用共用句子'
    if isinstance(value,bool):return '開啟' if value else '關閉'
    return str(value)

@optional(None)
def settings(before, after):
    changes=[(key,name) for key,name in LABELS.items() if before.get(key)!=after.get(key)]
    if not changes:return
    with connection() as db:
        for key,name in changes:
            detail=display(key,before.get(key))+' → '+display(key,after.get(key))
            db.execute("INSERT INTO events(kind,title,detail) VALUES('設定',?,?)",('變更'+name,detail))

@optional(None)
def task(provider, room, state, title, manual=False):
    if state not in ('queued','running','complete'):return
    key=hashlib.sha256((provider+'\0'+str(room)).encode()).hexdigest()
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        cycle,closed=db.execute("SELECT cycle,closed FROM runs WHERE room=?",(key,)).fetchone() or (0,0)
        if state=='complete':
            db.execute("INSERT OR IGNORE INTO events(kind,title,detail,token) VALUES('任務',?,?,?)",
                       (title,provider+(' · 使用者確認已完成' if manual else ' · 服務回報已完成'),f'{key}:{cycle}'))
            closed=1
        elif closed:cycle+=1;closed=0
        db.execute("INSERT OR REPLACE INTO runs VALUES(?,?,?)",(key,cycle,closed))

@optional(list)
def entries(limit=50, offset=0):
    with connection() as db:
        db.row_factory=sqlite3.Row
        rows=[dict(r) for r in db.execute('SELECT stamp,kind,title,detail FROM events ORDER BY id DESC LIMIT ? OFFSET ?',(limit,offset))]
    old_titles={'已開啟 v2.0':'已開啟 Memory Hub 核心 v2.0','已開啟 Studio 2.8':'已開啟 Memory Hub Studio 2.8'}
    for row in rows:
        if row['kind']=='版本':
            row['title']=old_titles.get(row['title'],row['title'])
    return rows


def check():
    """只有人工重試和啟動會檢查並清掉受限提示。"""
    global problem
    try:
        with connection() as db:
            if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':
                problem='記憶資料庫已損毀。請保留原檔並以已驗證備份還原。'
                return False
            db.execute('BEGIN IMMEDIATE')
            db.execute('UPDATE events SET kind=kind WHERE id=-1')
    except MemoryUnavailable:
        return False
    problem=''
    return True


def backup(destination):
    """產生一致的 SQLite 備份，保留現有檔案與所有備份。"""
    destination=Path(destination).resolve()
    if destination.exists() or destination==DB.resolve():
        raise FileExistsError('請指定新的備份檔名。')
    if not DB.is_file():
        raise FileNotFoundError('找不到來源記憶資料庫。')
    with NamedTemporaryFile(dir=destination.parent,delete=False) as stream:
        temp=Path(stream.name)
    try:
        with closing(sqlite3.connect(DB.resolve().as_uri()+'?mode=ro',uri=True,timeout=.25)) as source, \
                closing(sqlite3.connect(temp)) as target:
            if source.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise MemoryUnavailable('來源資料庫未通過完整性檢查。')
            source.backup(target,pages=64)
            if target.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise MemoryUnavailable('備份未通過完整性檢查。')
        # 同磁碟硬連結以原子方式建立檔名。目的地已存在時安全失敗。
        destination.hardlink_to(temp)
    finally:
        temp.unlink(missing_ok=True)
