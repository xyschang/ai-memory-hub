"""為桌面與手機提供同一份任務摘要及人工放行狀態。"""
import time
from pathlib import Path

import human_review as review
import journal

PROVIDER = 'Studio Agent'
STATE = {'執行中':'running','已核對':'approval','待修訂':'approval','受阻':'error'}
REVIEW_STATES = {
    review.PENDING: 'approval',
    review.DECISIONS['return']: 'revision_requested',
    review.DECISIONS['reject']: 'rejected',
    review.DECISIONS['approve']: 'approved',
}


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS studio_feed
        (id TEXT PRIMARY KEY, title TEXT, project TEXT, state TEXT, activity TEXT, changed REAL)""")


@journal.optional(None)
def publish(task_id, record):
    state=STATE[record['status']]
    last=record['events'][-1]
    stage={'running':'處理交辦','approval':'已記錄自動核對結果，等待人工裁定','error':'執行受阻'}[state]
    if state=='running' and len(record['events'])==2:
        stage='已取得來源，撰寫中'
    if state=='running' and 'draft' in record:
        stage='草稿已交接，核對中'
    with journal.connection() as db:
        schema(db)
        db.execute('INSERT OR REPLACE INTO studio_feed VALUES(?,?,?,?,?,?)',
                   (task_id,record['goal'][:140],Path(record['folder']).name,state,
                    last['who']+' · '+stage,time.time()))
        if state=='running' and len(record['events'])==1 and record.get('model_dispatch'):
            db.execute('INSERT OR IGNORE INTO events(kind,title,detail,token) VALUES(?,?,?,?)',
                       ('自主派工',record['goal'],last['text'],'dispatch:'+task_id))
        if state!='running':
            db.execute('INSERT OR IGNORE INTO events(kind,title,detail,token) VALUES(?,?,?,?)',
                       ('Studio 任務',record['goal'],last['who']+' · 自動核對：'+record['status'],
                        'studio:check:'+task_id))


@journal.optional(list)
def rooms(now, *, all_recent=False):
    if not journal.DB.is_file():
        return []
    with journal.connection() as db:
        schema(db)
        review.schema(db)
        # 以單次讀取取得最新裁定。補收的任務可能只存在人工審核表。
        rows=db.execute("""WITH recent AS (
            SELECT f.id, f.title, f.project, f.state, f.activity,
                   max(f.changed, coalesce(round((julianday(r.updated)-2440587.5)*86400,3), f.changed)) AS changed,
                   r.state AS review_state, r.version
            FROM studio_feed AS f LEFT JOIN human_review AS r ON r.task_id=f.id
            UNION ALL
            SELECT r.task_id, r.title, r.project, 'approval', '', round((julianday(r.updated)-2440587.5)*86400,3),
                   r.state, r.version
            FROM human_review AS r WHERE NOT EXISTS (
                SELECT 1 FROM studio_feed AS f WHERE f.id=r.task_id
            )
        )
        SELECT * FROM recent WHERE changed>? ORDER BY changed DESC, id""",(now-86400,)).fetchall()
    result=[]
    for identifier,title,project,state,activity,changed,decision,version in rows:
        if decision in REVIEW_STATES:
            state=REVIEW_STATES[decision]
            activity=decision+' · v'+str(version)
        elif state in ('complete','approval'):
            # 舊資料即使曾標示 complete，缺人工裁定仍不得宣稱放行。
            state,activity='approval','待建立人工審核紀錄'
        elif state=='running' and now-changed>360:
            state='stale'
        result.append(dict(id='studio:'+identifier,thread=identifier,task_id=identifier,
                           title=title[:140],project=Path(project).name,provider=PROVIDER,
                           state=state,activity=activity,progress=None,seen=changed,changed=changed,
                           past=state=='approved',review_version=version))
    return result if all_recent else result[:50]


@journal.optional(lambda:(0,0,0))
def today_metrics():
    """依本機時區計算今日人工批准、模型派工與退回修訂。"""
    with journal.connection() as db:
        review.schema(db)
        states=db.execute("""SELECT count(CASE WHEN state=? THEN 1 END),
                                    count(CASE WHEN state=? THEN 1 END)
                             FROM human_review
                             WHERE date(updated,'localtime')=date('now','localtime')""",
                          (review.DECISIONS['approve'],review.DECISIONS['return'])).fetchone()
        dispatches=db.execute("""SELECT count(*) FROM events WHERE kind='自主派工'
                                 AND stamp>=CAST(strftime('%s','now','localtime','start of day','utc') AS INTEGER)""").fetchone()[0]
        return states[0],dispatches,states[1]
