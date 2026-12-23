"""可追溯的人工審核。一個版本只允許一次有效裁定。"""
import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

import journal

DECISIONS={'approve':'人工已批准','reject':'人工已拒絕','return':'退回修訂'}
PENDING='待人工審核'
TASK_ID=re.compile(r'[0-9]{8}-[0-9]{6}-[0-9a-f]{8}')
ROOT=journal.DB.parent/'work'/'tasks'


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS human_review
        (task_id TEXT PRIMARY KEY, project TEXT, title TEXT, version INTEGER, state TEXT,
         draft TEXT, sources TEXT, updated TEXT DEFAULT CURRENT_TIMESTAMP)""")
    db.execute("""CREATE TABLE IF NOT EXISTS review_events
        (seq INTEGER PRIMARY KEY, task_id TEXT, version INTEGER, state_before TEXT, state_after TEXT,
         draft_before TEXT, draft_after TEXT, sources TEXT, actor TEXT, reason TEXT,
         stamp TEXT DEFAULT CURRENT_TIMESTAMP)""")
    db.execute('CREATE INDEX IF NOT EXISTS review_events_task_seq ON review_events(task_id,seq)')


@journal.optional(False)
def register(task_id, record):
    """寫入真實草稿及引文。缺草稿或來源的受阻任務不形成待審版本。"""
    if not record.get('draft') or not record.get('sources'):
        return False
    with journal.connection() as db:
        schema(db)
        db.execute("""INSERT OR IGNORE INTO human_review
            (task_id,project,title,version,state,draft,sources) VALUES(?,?,?,1,?,?,?)""",
            (task_id,record['folder'],record['goal'],PENDING,record['draft'],
             json.dumps(record['sources'],ensure_ascii=False)))
    return True


def reconcile(folder):
    """資料庫受限時先保存任務原檔。復原後補收同專案中已產生的草稿。"""
    if journal.problem:
        return
    with journal.connection() as db:
        schema(db)
        known={row[0] for row in db.execute('SELECT task_id FROM human_review WHERE project=?',(folder,))}
    for path in ROOT.glob('*/task.json'):
        if path.parent.name in known:
            continue
        try:
            record=json.loads(path.read_text(encoding='utf8'))
        except (OSError,ValueError):
            continue
        if record.get('folder')==folder and record.get('status') in ('已核對','待修訂'):
            register(path.parent.name,record)


def listing(folder=None,*,with_reason=False):
    with journal.connection() as db:
        schema(db)
        db.row_factory=journal.sqlite3.Row
        project_filter='' if folder is None else ' WHERE project=?'
        reason_column=""" ,(SELECT reason FROM review_events e WHERE e.task_id=human_review.task_id
                          AND e.state_after=? ORDER BY seq DESC LIMIT 1) AS return_reason""" if with_reason else ''
        params=[DECISIONS['return']] if with_reason else []
        if folder is not None:params.append(folder)
        return [dict(row) for row in db.execute(
            'SELECT task_id,title,version,state,updated'+reason_column+' FROM human_review'+project_filter+
            ' ORDER BY CASE state WHEN ? THEN 0 WHEN ? THEN 1 ELSE 2 END,updated DESC,task_id DESC LIMIT 50',
            (*params,PENDING,DECISIONS['return']))]


def detail(task_id,folder=None):
    with journal.connection() as db:
        schema(db)
        db.row_factory=journal.sqlite3.Row
        item=db.execute('SELECT * FROM human_review WHERE task_id=?',(task_id,)).fetchone()
        if not item or (folder is not None and item['project']!=folder):
            return None
        data={k:item[k] for k in ('task_id','title','version','state','draft','updated')}
        data['sources']=json.loads(item['sources'])
        data['history']=[dict(row) for row in db.execute(
            """SELECT version,state_before,state_after,draft_before,draft_after,actor,reason,stamp
                FROM review_events WHERE task_id=? ORDER BY seq""",(task_id,))]
        return data


class ReviewConflict(ValueError):
    pass


def apply(task_id,version,action,reason,actor,*,folder=None,draft=None):
    if (not isinstance(task_id,str) or not TASK_ID.fullmatch(task_id)
            or type(version) is not int or action not in (*DECISIONS,'revision')
            or not isinstance(reason,str) or not 0<len(reason.strip())<=2000
            or not isinstance(actor,str) or not actor.strip()):
        raise ValueError('請提供目前審核版本及有效理由。')
    with journal.connection() as db:
        schema(db)
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT project,version,state,draft,sources FROM human_review WHERE task_id=?',
                       (task_id,)).fetchone()
        if row is None or (folder is not None and row[0]!=folder):
            raise ReviewConflict('找不到目前專案中的審核項目。')
        project,current,state,previous,sources=row
        expected=DECISIONS['return'] if action=='revision' else PENDING
        if current!=version or state!=expected:
            raise ReviewConflict('版本或狀態已變更，請重新載入。')
        if action=='approve':
            ids=set(re.findall(r'\[(S[0-9]+)\]',previous))
            if not ids or ids-{s['id'] for s in json.loads(sources)}:
                raise ValueError('草稿缺少有效來源引用，請先退回修訂。')
        if action=='revision':
            if not isinstance(draft,str) or not draft.strip() or draft==previous:
                raise ValueError('請輸入有修改的完整草稿。')
            ids=set(re.findall(r'\[(S[0-9]+)\]',draft))
            if not ids or ids-{s['id'] for s in json.loads(sources)}:
                raise ValueError('修訂草稿須保留有效的來源引用。')
            updated,next_state,next_version=draft,PENDING,version+1
        else:
            updated,next_state,next_version=previous,DECISIONS[action],version
        db.execute("""UPDATE human_review SET version=?,state=?,draft=?,updated=strftime('%Y-%m-%d %H:%M:%f','now')
                      WHERE task_id=?""",(next_version,next_state,updated,task_id))
        db.execute("""INSERT INTO review_events
            (task_id,version,state_before,state_after,draft_before,draft_after,sources,actor,reason)
            VALUES(?,?,?,?,?,?,?,?,?)""",
                   (task_id,next_version,state,next_state,previous,updated,sources,actor,reason.strip()))
        return {'version':next_version,'state':next_state}


def approved_document(task_id, version, folder):
    """取件只使用目前版本的批准快照，並核對目前專案。"""
    if not isinstance(task_id,str) or not TASK_ID.fullmatch(task_id) or type(version) is not int:
        raise ReviewConflict('請重新選擇有效的已批准版本。')
    with journal.connection() as db:
        schema(db)
        row=db.execute("""SELECT h.title, e.draft_after, e.sources, e.actor, e.reason, e.stamp
                          FROM human_review AS h JOIN review_events AS e
                            ON e.task_id=h.task_id AND e.version=h.version
                          WHERE h.task_id=? AND h.project=? AND h.version=? AND h.state=?
                            AND e.state_before=? AND e.state_after=?
                          ORDER BY e.seq DESC LIMIT 1""",
                       (task_id,folder,version,DECISIONS['approve'],PENDING,DECISIONS['approve'])).fetchone()
    if not row:
        raise ReviewConflict('目前專案沒有這一版已批准的文件。請重新載入審核狀態。')
    title,draft,sources,actor,reason,stamp=row
    references='\n'.join(f"- [{src['id']}] {src['file']} 第 {src['line']} 行：{src['text']}"
                         for src in json.loads(sources))
    return (f'# {title}\n\n{draft}\n\n## 引文\n{references}\n\n'
            f'## 人工裁定\n- 任務 ID：{task_id}\n- 批准版本：v{version}\n'
            f'- 裁定：人工已批准\n- 審核員：{actor}\n- 時間：{stamp} UTC\n\n'
            f'### 批准理由\n{reason}\n')


def export_approved(task_id, version, folder):
    """從同一批准快照產出固定版本檔。原工作稿和審核紀錄各自保留。"""
    content=approved_document(task_id,version,folder).encode('utf8')
    target=ROOT/task_id/f'客戶說明-已批准-v{version}.md'
    if target.exists():
        if target.read_bytes()==content:
            return target
        raise FileExistsError('同名文件的內容已變更。請先移開該檔，再重新取件。')
    target.parent.mkdir(parents=True,exist_ok=True)
    temp=None
    try:
        with NamedTemporaryFile(dir=target.parent,delete=False) as stream:
            temp=stream.name
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            # 原子建立正式檔名，避免兩次取件互相覆寫。
            os.link(temp,target)
        except FileExistsError:
            if target.read_bytes()!=content:
                raise FileExistsError('同名文件的內容已變更。請先移開該檔，再重新取件。') from None
    finally:
        if temp:
            Path(temp).unlink(missing_ok=True)
    return target
