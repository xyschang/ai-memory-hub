"""Shared character, scene and verified task presentation used by desktop and LAN."""
from pathlib import Path
from character_library import BASE_CHARACTERS, CHARACTERS, asset_folder, preset_character

DEFAULT_SPEECH_POSITION = (.75,.21)
WAITING_LINES = {
    'arei':'我在這裡，等你交代下一步。','xiaozi':'準備好了，想先聊哪一件？',
    'xiaolin':'我等你選好接下來的任務。','ling':'我在待命，選好下一步就告訴我。',
    'xiaonai':'需要我時，在下面留言就好。','tuer':'我在這裡等你開啟新話題。',
}

STATES = ('idle','running','complete','approval','error','queued')


def portrait_state(state):
    visual = {'approved':'complete','rejected':'error','revision_requested':'approval','stale':'error'}.get(state,state)
    return visual if visual in STATES else 'idle'
STATUS_LABELS = dict(idle='待機', running='執行中', complete='已完成',
                     approval='待審核', error='錯誤', queued='排隊中')
SCENES = {'folds':'原有漸層','cafe':'雨巷咖啡館','observatory':'日出觀星台','garden':'月光溫室'}
APP_URL = 'https://xillen-memory-hub-mobile.xyschang628.chatgpt.site/'

def sprite(state, person='xiaozi', animated=True, *, portrait=False):
    person = preset_character(person, 'arei')
    state = state if state in STATES else 'idle'
    # 右欄與手機共用獨立待機動畫。工作室的腳底站姿由 actor_art 管理。
    if portrait and animated and state=='idle':
        return (asset_folder(person)/'portrait-idle.webp').as_posix()
    return (asset_folder(person)/(state+('.webp' if animated else '.png'))).as_posix()

def scene_file(scene):
    return f'assets/scenes/{scene}.jpg' if scene in SCENES and scene!='folds' else 'assets/folds.jpg'

def selected_key(cfg):
    # 舊版內建服裝或自訂衣櫃目錄可辨識角色。切回其預設立繪與動畫。
    path = cfg.get('character_image')
    parts = Path(path).parts if isinstance(path, str) and path else ()
    if len(parts)>=4 and parts[0]=='assets' and parts[2]=='outfits' and parts[1] in BASE_CHARACTERS:
        return parts[1]
    if len(parts)>=5 and parts[:2]==('work','wardrobe') and parts[3]=='outfits' and parts[2] in BASE_CHARACTERS:
        return parts[2]
    return preset_character(cfg.get('companion_id'), 'arei')


def label(cfg,key):
    aliases=cfg.get('character_names',{})
    if isinstance(aliases,dict) and (custom := aliases.get(key)):
        return custom
    return CHARACTERS.get(key) or Path(key).stem

def conversation_line(room):
    if not room or room['state'] in ('stale','page'):return ''
    provider=room['provider']
    project=room.get('project','')
    title=room['title']
    subject='「'+(project or title)+'」'
    state=room['state']
    activity=room.get('activity','')
    if activity:
        if room.get('past'):return provider+' 在'+subject+'剛剛'+activity+'。'
        if state=='running':return provider+' 正在'+activity+' · '+subject
        return provider+' 在'+subject+'的最近活動：'+activity+'。'
    if state=='running':
        return f'現在 {provider} 正在處理{subject}的任務。' if project else f'{provider} 正在「{title}」產生回覆。'
    endings={'complete':'已回報完成','approval':'正在等待審核','queued':'正在排隊','error':'回報異常','stopped':'已停止生成','idle':'目前待機','unknown':'尚待確認狀態'}
    return f'{provider} 的{subject}{endings.get(state,"尚待確認狀態")}。'
