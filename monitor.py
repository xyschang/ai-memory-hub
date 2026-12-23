# -*- coding: utf-8 -*-
"""AI Memory Hub v2.0 · 桌面與手機工作台。操作方式請見 README。"""
# 載入 json 模組
import json
# 載入 math 模組
import math
# 讀取共用的任務監看資料與狀態標籤
from ai_link import read_status, room_label
# 從 connections 引入 show_setup
from connections import show_setup
# 從 device_panels 引入 DeviceTools
from device_panels import DeviceTools
# 從 sheets 引入 Sheet
from sheets import Sheet
# 從 copy 引入 deepcopy
from copy import deepcopy
# 從 tkinter 引入 font, messagebox
from tkinter import font as tkfont, messagebox
# 從 hub_storage 引入 DEFAULT_MESSAGES, MediaLibrary, save_json
from hub_storage import DEFAULT_MESSAGES, DEFAULT_STATE_MESSAGES, MediaLibrary, bubble_text, messages_for_state, save_json
# 載入 time 模組
import time
# 載入 tkinter 模組
import tkinter as tk
# 載入 journal 模組
import journal
from companion import portrait_state
# 從 companion 引入 CHARACTERS, SCENES, sprite, scene_file, label, selected_key, conversation_line
from companion import (CHARACTERS, SCENES, STATUS_LABELS, DEFAULT_SPEECH_POSITION, WAITING_LINES,
                       sprite, scene_file, label, selected_key, conversation_line)
# 從 studio_panel 引入 character_menu, gallery_tools
from studio_panel import character_menu, gallery_tools
# 從 bisect 引入 bisect_right
from bisect import bisect_right
# 從 datetime 引入 datetime
from datetime import datetime
# 從 pathlib 引入 Path
from pathlib import Path

# 嘗試執行此區段，交由下方對應的例外處理復原
try:
    # 可選第三方套件：處理 PNG/JPG/WEBP、縮放與裁切、GIF 逐幀
    # 從 PIL 引入 Image, ImageTk, ImageOps, ImageDraw, ImageSequence, ImageChops
    from PIL import Image, ImageTk, ImageOps, ImageDraw, ImageSequence, ImageChops
    # PIL_AVAILABLE：啟用
    PIL_AVAILABLE = True
# 處理此處列出的例外情況
except ImportError:
    # PIL_AVAILABLE：停用
    PIL_AVAILABLE = False

# 【v0.6 新增】影片解碼套件（擇一即可，優先 OpenCV；都沒有時影片優雅降級為提示文字）
# 嘗試執行此區段，交由下方對應的例外處理復原
try:
    # 載入 cv2 模組
    import cv2  # py -m pip install opencv-python
    # CV2_AVAILABLE：啟用
    CV2_AVAILABLE = True
# 處理此處列出的例外情況
except ImportError:
    # CV2_AVAILABLE：停用
    CV2_AVAILABLE = False

# 嘗試執行此區段，交由下方對應的例外處理復原
try:
    import imageio.v2 as imageio  # 備援：py -m pip install imageio imageio-ffmpeg
    # IMAGEIO_AVAILABLE：啟用
    IMAGEIO_AVAILABLE = True
# 處理此處列出的例外情況
except ImportError:
    # IMAGEIO_AVAILABLE：停用
    IMAGEIO_AVAILABLE = False


# ============================================================
# [01] 基本設定：改螢幕尺寸、測試資料開關，先看這裡
# ============================================================
BASE_WIDTH = 480                  # 首頁設計的原始寬度（邏輯像素）
BASE_HEIGHT = 900                 # 800px 主內容 + 底部開發測試列
# WINDOW_WIDTH：520
WINDOW_WIDTH = 520
# WINDOW_HEIGHT：940
WINDOW_HEIGHT = 940
from version_info import CORE, PRODUCT
APP_VERSION = 'v'+CORE              # 【v0.6 新增】版本字串集中管理，頁尾與標題共用
# APP_TITLE：f'AI Memory Hub｜Python 可擴充版 {APP_VERSION}'
APP_TITLE = f'AI Memory Hub｜Python 可擴充版 {APP_VERSION}'
# APP_DIR：Path(__file__).resolve().parent
APP_DIR = Path(__file__).resolve().parent
# ASSET_DIR：依 APP_DIR / 'assets' 計算
ASSET_DIR = APP_DIR / 'assets'
# SETTING_FILE：依 APP_DIR / 'AI_Memory_Hub_settings.json' 計算
SETTING_FILE = APP_DIR / 'AI_Memory_Hub_settings.json'

# 首次啟動用這組預設值，之後會優先套用本地 JSON 設定。
# DEFAULT_SETTINGS：建立對應表
DEFAULT_SETTINGS = {
    'companion_id':'arei','scene_id':'cafe','speech_positions':{},'character_names':{},
    'weather_mode': 'off',
    'weather_place': None,
    'link_browser': 'Chrome',
    'show_demo': False,             # ★ 改 False 就不使用示範資料
    'show_dev_buttons': False,      # ★ 改 False 可隱藏底部測試模式按鈕
    'font_family': 'Microsoft JhengHei',  # ★ 系統字體；需為電腦已安裝的字型
    'font_scale': 1.0,             # ★ 字體大小倍率（0.8～1.4）
    'character_scale': 1.0,        # ★ 人物預設縮放（0.6～1.8）
    'character_bg_image': '',      # ★ 人物顯示區的背景素材路徑
    'system_bg_image': '',         # ★ 整個首頁的系統背景素材路徑
    # ---- 【v0.6 新增欄位】舊設定檔沒有這些欄位時，自動使用以下預設值 ----
    'character_bg_media_type': 'image',  # ★ 人物背景素材類型
    'system_bg_media_type': 'image',     # ★ 主頁面背景素材類型
    'theme': '星夜紫',                   # ★ 配色主題名稱，需是 THEMES 裡的鍵
    'background_dim': 0.35,              # ★ 主背景暗化程度（0～0.8），避免背景太亮看不清文字
    # ---- 【v0.7 新增欄位】人物拖曳位移（邏輯像素，0,0＝置中）；舊設定檔沒有時為 0 ----
    'messages': DEFAULT_MESSAGES,
    'state_messages': {},
    'character_offset_x': 0.0,           # ★ 人物左右位移（正數往右）
    'character_offset_y': 0.0,           # ★ 人物上下位移（正數往下）
}

# 【v0.7 新增】人物區版面常數：卡片範圍、100% 縮放基準框、位移上限
CHAR_CARD = (17, 244, 373, 763)          # ★ 人物卡片外框＝人物實際可繪製範圍（只在這裡裁切）
CHAR_FIT_BOX = (36, 300, 356, 652)       # ★ 100% 時人物「完整放進」的大小基準（沿用 v0.6）
CHAR_OFFSET_LIMIT = 400                  # 位移最多 ±400，避免人物拖到完全看不見

# ============================================================
# [02] 配色主題 / 人物素材 / 背景素材：想換色或背景就改這裡
# ============================================================
# 【v0.6 修改】原本只有一組 COLORS，改為多套主題；每套主題的鍵名必須相同。
# ★ 想新增主題：複製其中一組、改名稱與色碼即可，設定頁會自動出現在切換清單。
# THEMES：建立對應表
THEMES = {
    '星夜紫': {
        'outer': '#090c12',
        'background': '#141a28',   # ★ 系統背景底色
        'grad_top': '#1d2440',     # ★ 預設漸層背景（上）
        'grad_bottom': '#0e121d',  # ★ 預設漸層背景（下）
        'task': '#202a3b',         # ★ 任務卡 / 按鈕背景色
        'panel': '#1c2638',        # ★ 人物區、頁面面板底色
        'border': '#374358',
        'text': '#eaf0fc',         # ★ 主要字體顏色
        'muted': '#abb7cb',
        'accent': '#a48dff',       # ★ 選單選取色 / 強調色
        'track': '#3a4459',
        'fill': '#87d5e6',         # ★ 進度條顏色
        'highlight': '#363153',    # 選取中的按鈕底色
        'hover': '#2a3552',        # 【v0.6 新增】滑鼠移上去的按鈕底色
        'shadow': '#07090f',       # 【v0.6 新增】卡片陰影色
        'gold': '#ebd9a4',         # 天氣文字
        'pill_text': '#d5c9ff',    # 狀態膠囊文字
        'toast_bg': '#30283f',
        'toast_border': '#826fbd',
        'danger': '#e8909f',       # 【v0.6 新增】還原 / 清除類按鈕的文字色
        'ok': '#8fd8a8',           # 【v0.6 新增】套件狀態「已安裝」顏色
    },
    '深海藍': {
        'outer': '#050d16', 'background': '#0e1a2a',
        'grad_top': '#123050', 'grad_bottom': '#08121e',
        'task': '#16263b', 'panel': '#122136', 'border': '#2c4563',
        'text': '#e8f3ff', 'muted': '#9fb6cf', 'accent': '#5cc8ff',
        'track': '#2a3d55', 'fill': '#7ef0d6', 'highlight': '#173a55',
        'hover': '#1c3250', 'shadow': '#03080e', 'gold': '#f1dfa0',
        'pill_text': '#c9ecff', 'toast_bg': '#12324a', 'toast_border': '#4aa8d8',
        'danger': '#ff9aa8', 'ok': '#8fe0b0',
    },
    '櫻花粉': {
        'outer': '#120a0e', 'background': '#22141c',
        'grad_top': '#40203a', 'grad_bottom': '#170c13',
        'task': '#2f1d28', 'panel': '#2a1a24', 'border': '#55394a',
        'text': '#fff0f6', 'muted': '#d3b3c3', 'accent': '#ff8fc0',
        'track': '#4a3040', 'fill': '#ffc2dc', 'highlight': '#4a2440',
        'hover': '#3b2534', 'shadow': '#0a0508', 'gold': '#ffe0a8',
        'pill_text': '#ffd6ea', 'toast_bg': '#45243a', 'toast_border': '#d77aa8',
        'danger': '#ffa0a0', 'ok': '#9fe0b5',
    },
}
# THEMES中的星夜紫：更新（{'outer': '#13131B', 'background': '#1C1B…）
THEMES['星夜紫'].update({
    'outer': '#13131B', 'background': '#1C1B25', 'grad_top': '#292735',
    'grad_bottom': '#1B1A24', 'task': '#34313F', 'panel': '#292733',
    'border': '#45414F', 'text': '#FAF7FF', 'muted': '#C4BECD',
    'accent': '#D5BCFB', 'highlight': '#4E405F', 'hover': '#403B4C',
    'fill': '#CCACEF', 'track': '#4C4756', 'pill_text': '#ECDAFF',
    'shadow': '#17161D', 'toast_bg': '#3B3447',
})
# THEMES中的霧白：組合欄位
THEMES['霧白'] = dict(THEMES['星夜紫'], outer='#E8E7EC', background='#F4F3F7',
    grad_top='#FAF9FC', grad_bottom='#EDEAF1', task='#FFFFFF', panel='#F9F8FB',
    border='#DDD9E3', text='#24222D', muted='#655F70', accent='#674B88',
    highlight='#EADFF5', hover='#EEEAF3', fill='#8D72AA', track='#E6E2EA',
    pill_text='#594175', toast_bg='#F1EAF8', shadow='#E1DCE5', danger='#9C3656',
    ok='#37734C', gold='#74571F')
# DEFAULT_THEME：'星夜紫'
DEFAULT_THEME = '星夜紫'
# COLORS 保留原本名稱，其他函式照舊用 COLORS['xxx']；切換主題時就地更新內容。
# COLORS：組合欄位
COLORS = dict(THEMES[DEFAULT_THEME])

# ★ 未來人物不同狀態可用不同的正式素材，例如 assets/idle.png、assets/running.gif。
# ★ 【v0.6 修改】檔案不存在時會自動改用設定頁選的人物，不會再擋住自選人物。
# ★ 導航頁面：加新頁面時，改這裡 + [06] render_page() 裡的分支。
# PAGE_NAMES：建立清單
PAGE_NAMES = ['首頁', '任務', '記憶', '審核', '設定']
# STATE_LABELS：建立對應表
STATE_LABELS = {'shared': '共用', **STATUS_LABELS}

# 【v0.6 新增】三個可替換媒體的「部分」：設定頁的 ① 就是從這裡產生。
#   path_key：路徑存在 settings 的哪個欄位（沿用 v0.5 欄位名稱，舊設定檔可直接讀）
#   type_key：媒體類型存在哪個欄位（v0.6 新增）
#   fit：cover＝裁切填滿；contain＝完整顯示（人物用）
# MEDIA_SLOTS：建立對應表
MEDIA_SLOTS = {
    'character_bg': {'label': '人物背景', 'path_key': 'character_bg_image',
                     'type_key': 'character_bg_media_type', 'fit': 'cover'},
    'system_bg': {'label': '主頁面背景', 'path_key': 'system_bg_image',
                  'type_key': 'system_bg_media_type', 'fit': 'cover'},
}

# 【v0.6 新增】三種媒體類型與可接受的副檔名（設定頁的 ② 從這裡產生）
# MEDIA_KINDS：建立對應表
MEDIA_KINDS = {
    'image': {'label': '照片', 'exts': ('.png', '.jpg', '.jpeg', '.webp', '.bmp')},
    'video': {'label': '影片', 'exts': ('.mp4', '.webm', '.mov', '.avi', '.mkv', '.m4v')},
    'gif':   {'label': 'GIF',  'exts': ('.gif',)},
}

# ============================================================
# [03] 任務資料：示範和真實監控資訊必須分開
# ============================================================
# 這裡全是示範用，不會宣稱 Claude / Codex 真的在執行任務。
# DEMO_TASKS：建立對應表
DEMO_TASKS = {
    'idle': {
        'title': 'AI Memory Hub｜待機', 'status': '待機',
        'task': '目前沒有正在執行的任務', 'progress': 0,
        'phase': '等待新任務', 'activity': '待機動畫示意',
    },
    'running': {
        'title': 'Codex｜任務事件', 'status': '執行中',
        'task': '建立共享記憶服務（示範資料）', 'progress': 40,
        'phase': '目前第 2 / 5 階段（示範）', 'activity': '工作動畫示意',
    },
    'complete': {
        'title': 'Codex｜任務事件', 'status': '已回報完成',
        'task': '建立共享記憶服務（示範資料）', 'progress': 100,
        'phase': '執行結束；尚未獨立驗收', 'activity': '完成動畫示意',
    },
    'approval': {
        'title': 'Claude｜記憶提案', 'status': '待審核',
        'task': '提出更新知識庫規則（示範資料）', 'progress': 0,
        'phase': '需要人工查看修改差異', 'activity': '提醒動畫示意',
    },
}

# ★ 未來接 FastAPI / MCP / WebSocket 時，不要去改介面繪圖程式。
# ★ 只要把這個資料物件更新後呼叫 draw()，首頁就會刷新。
# ★ 未接入真實服務時保持 None，避免把假資料當成真實資料。
# REAL_TASK：目前無值
REAL_TASK = None


# 選擇示範或外部任務。
def get_task_data(show_demo: bool, demo_mode: str):
    """回傳首頁目前應顯示的任務資料（示範資料和真實資料二選一）。"""
    # 當 show_demo 成立時處理下列分支
    if show_demo:
        # 回傳DEMO_TASKS中的demo_mode：複製資料
        return dict(DEMO_TASKS[demo_mode], state=demo_mode)
    # 當 REAL_TASK is not None 成立時處理下列分支
    if REAL_TASK is not None:
        # 回傳REAL_TASK：複製資料
        return REAL_TASK.copy()
    # 回傳建立對應表
    return {
        'title': 'AI 任務監控', 'status': '未連線',
        'task': '尚未連接 Windows 本地 AI 服務', 'progress': 0,
        'phase': '未提供即時任務資料', 'activity': '尚無人物狀態事件',
    }


# ============================================================
# [11] 【v0.6 新增】媒體素材載入：照片 / GIF / 影片
# ============================================================
# 設計重點：
#   - 三種素材都包成「來源物件」，對外只提供 frame_at(現在時間) → (幀編號, PIL 圖片)。
#   - 畫面端（[07] place_media）不需要知道是照片、GIF 還是影片，統一縮放與裁切。
#   - 任何讀檔失敗都只記錄 error 文字，不丟例外，畫面改顯示提示或佔位圖。
MAX_MEDIA_SIDE = 1280      # ★ 素材讀入後的最大邊長；太大的圖 / 影片先縮小，節省記憶體與 CPU
MAX_GIF_FRAMES = 600       # ★ GIF 最多讀入幾幀，避免超長 GIF 吃光記憶體
MEDIA_TICK_MS = 33         # ★ 動態素材（GIF / 影片）畫面更新間隔，約 30 FPS


# 由副檔名辨認媒體類型。
def detect_media_kind(filename):
    """依副檔名判斷媒體類型；無法判斷回傳 None。"""
    # 當 not filename 成立時處理下列分支
    if not filename:
        # 回傳目前無值
        return None
    # ext：Path(str(filename)).suffix：轉成小寫
    ext = Path(str(filename)).suffix.lower()
    # 逐一取出媒體類型、欄位設定，來源為 MEDIA_KINDS.items()
    for kind, info in MEDIA_KINDS.items():
        # 當 ext in info['exts'] 成立時處理下列分支
        if ext in info['exts']:
            # 回傳媒體類型
            return kind
    # 回傳目前無值
    return None


# 限制影像最大邊長。
def _shrink(img):
    """把過大的素材等比例縮小到 MAX_MEDIA_SIDE 以內。"""
    # 當 max(img.size) > MAX_MEDIA_SIDE 成立時處理下列分支
    if max(img.size) > MAX_MEDIA_SIDE:
        # img：img：複製資料
        img = img.copy()
        # img：等比例縮小到限制尺寸
        img.thumbnail((MAX_MEDIA_SIDE, MAX_MEDIA_SIDE), Image.Resampling.LANCZOS)
    # 回傳img
    return img


# 定義單張影像來源
class StillSource:
    """照片：只有一幀，不需要動畫更新。"""
    # 是否含多幀動畫：停用
    animated = False

    # 建立實例並初始化欄位。
    def __init__(self, path):
        # 錯誤說明：''
        self.error = ''
        # 影格：目前無值
        self.frame = None
        # 嘗試執行此區段，交由下方對應的例外處理復原
        try:
            # 在限定範圍使用 Image.open(path)，離開時自動釋放
            with Image.open(path) as im:
                # 影格：限制影像最大邊長
                self.frame = _shrink(im.convert('RGBA'))
                # 欄位設定中的pixel_art：Path(path).parent == ASSET_DIR / 'xiaozi'
                self.frame.info['pixel_art'] = Path(path).parent == ASSET_DIR/'xiaozi'
        # 處理此處列出的例外情況
        except (OSError, ValueError) as exc:
            # 錯誤說明：f'圖片讀取失敗：{exc}'
            self.error = f'圖片讀取失敗：{exc}'

    # 依經過時間取得目前影格。
    def frame_at(self, now):
        # 回傳0、影格
        return 0, self.frame

    # 釋放媒體資源。
    def close(self):
        # 此處無需額外處理
        pass


# 定義逐幀播放的 GIF／WebP 解碼器
class GifSource:
    """GIF 動畫：一次讀入全部幀與每幀時間，依經過時間循環播放。"""

    # 建立實例並初始化欄位。
    def __init__(self, path):
        # 錯誤說明：''
        self.error = ''
        # 動畫影格清單：空清單
        self.frames = []
        self.ends = []          # 每一幀「結束」的累計毫秒數，用二分搜尋找目前幀
        # 起始位置或時間：time：讀取不受系統校時影響的計時器
        self.start = time.monotonic()
        # 嘗試執行此區段，交由下方對應的例外處理復原
        try:
            # 在限定範圍使用 Image.open(path)，離開時自動釋放
            with Image.open(path) as im:
                # 累計值：0
                total = 0
                # 逐一取出索引、fr，來源為 enumerate(ImageSequence.Iterator(im))
                for i, fr in enumerate(ImageSequence.Iterator(im)):
                    # 當 i >= MAX_GIF_FRAMES 成立時處理下列分支
                    if i >= MAX_GIF_FRAMES:
                        # 結束目前迴圈
                        break
                    # 每幀時間太短的 GIF 很常見（0 或 10ms），統一最少 20ms
                    # 影格：限制影像最大邊長
                    frame=_shrink(fr.convert('RGBA'))
                    # 欄位設定中的pixel_art：Path(path).parent.name in CHARACTERS and Path(path).parent.parent == …
                    frame.info['pixel_art']=Path(path).parent.name in CHARACTERS and Path(path).is_relative_to(ASSET_DIR)
                    # 依 max(20, int(fr.info.get('duration', 100) or 100)) 調整累計值
                    total += max(20, int(fr.info.get('duration', 100) or 100))
                    # 動畫影格清單：加入項目（frame）
                    self.frames.append(frame)
                    # 各影格的結束時間：加入項目（total）
                    self.ends.append(total)
        # 處理此處列出的例外情況
        except (OSError, ValueError, EOFError) as exc:
            # 錯誤說明：f'GIF 讀取失敗：{exc}'
            self.error = f'GIF 讀取失敗：{exc}'
        self.animated = len(self.frames) > 1   # 單幀 GIF 視為靜態圖

    # 依經過時間取得目前影格。
    def frame_at(self, now):
        # 當 not self.frames 成立時處理下列分支
        if not self.frames:
            # 回傳0、None
            return 0, None
        # 當 not self.animated 成立時處理下列分支
        if not self.animated:
            # 回傳0、動畫影格清單中的0
            return 0, self.frames[0]
        # 循環內的毫秒位置：依 (now - self.start) * 1000 % self.ends[-1] 計算
        ms = ((now - self.start) * 1000) % self.ends[-1]
        # 項目索引：取最小值
        idx = min(bisect_right(self.ends, ms), len(self.frames) - 1)
        # 回傳項目索引、動畫影格清單中的idx
        return idx, self.frames[idx]

    # 釋放媒體資源。
    def close(self):
        # 動畫影格清單：清空
        self.frames.clear()


# 定義可循環讀取的影片來源
class VideoSource:
    """影片：邊播邊解碼（不整支載入記憶體），播完自動回到開頭＝循環播放。
    本程式不輸出任何聲音，所以影片一律是靜音播放。
    """
    # 是否含多幀動畫：啟用
    animated = True

    # 建立實例並初始化欄位。
    def __init__(self, path):
        # 檔案路徑：轉成文字
        self.path = str(path)
        # 錯誤說明：''
        self.error = ''
        self.cap = None         # OpenCV 解碼器
        self.reader = None      # imageio 解碼器（備援）
        # self.iterator：目前無值
        self.iterator = None
        # 每秒影格數：24.0
        self.fps = 24.0
        # self.index：-1
        self.index = -1
        # 影格：目前無值
        self.frame = None
        # 起始位置或時間：time：讀取不受系統校時影響的計時器
        self.start = time.monotonic()
        # 當 not PIL_AVAILABLE 成立時處理下列分支
        if not PIL_AVAILABLE:
            # 錯誤說明：'影片需要 Pillow + opencv-python'
            self.error = '影片需要 Pillow + opencv-python'
        # 當 CV2_AVAILABLE 成立時處理下列分支
        elif CV2_AVAILABLE:
            # 影片擷取器：執行 cv2.VideoCapture 的操作
            self.cap = cv2.VideoCapture(self.path)
            # 當 not self.cap.isOpened() 成立時處理下列分支
            if not self.cap.isOpened():
                # 錯誤說明：'影片無法開啟（格式不支援或檔案損壞）'
                self.error = '影片無法開啟（格式不支援或檔案損壞）'
                # 影片擷取器：目前無值
                self.cap = None
            else:
                # 每秒影格數：影片擷取器：讀取對應欄位（cv2.CAP_PROP_FPS）
                fps = self.cap.get(cv2.CAP_PROP_FPS)
                # 每秒影格數：依 fps and 1 <= fps <= 120 選擇對應值
                self.fps = fps if fps and 1 <= fps <= 120 else 24.0
        # 當 IMAGEIO_AVAILABLE 成立時處理下列分支
        elif IMAGEIO_AVAILABLE:
            # 嘗試執行此區段，交由下方對應的例外處理復原
            try:
                # 使用備援影片解碼器
                self._open_imageio()
            # 處理此處列出的例外情況
            except Exception as exc:  # imageio 外掛缺少時錯誤種類很多，統一攔下
                # 錯誤說明：f'影片無法開啟：{exc}'
                self.error = f'影片無法開啟：{exc}'
        else:
            # 錯誤說明：'播放影片需安裝 opencv-python'
            self.error = '播放影片需安裝 opencv-python'
        # 當 not self.error 成立時處理下列分支
        if not self.error:
            self._read(1)   # 先讀第一幀，讓畫面立刻有東西
            # 當 self.frame is None 成立時處理下列分支
            if self.frame is None:
                # 錯誤說明：'影片沒有可讀取的畫面'
                self.error = '影片沒有可讀取的畫面'

    # 使用備援影片解碼器。
    def _open_imageio(self):
        # 備援影片讀取器：執行 imageio.get_reader 的操作
        self.reader = imageio.get_reader(self.path)
        # 每秒影格數：self.reader.get_meta_data().get('fps', 24) or 24
        fps = self.reader.get_meta_data().get('fps', 24) or 24
        # 每秒影格數：依 1 <= fps <= 120 選擇對應值
        self.fps = float(fps) if 1 <= fps <= 120 else 24.0
        # self.iterator：呼叫 iter 取得結果
        self.iterator = iter(self.reader)

    # 將解碼位置移回影片開頭。
    def _rewind(self):
        """播完回到第一幀（循環播放）。"""
        # 當 self.cap is not None 成立時處理下列分支
        if self.cap is not None:
            # 影片擷取器：設定值（cv2.CAP_PROP_POS_FRAMES）
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        # 當 self.reader is not None 成立時處理下列分支
        elif self.reader is not None:
            # 釋放媒體資源
            self.reader.close()
            # 使用備援影片解碼器
            self._open_imageio()
        # self.index：-1
        self.index = -1
        # 起始位置或時間：time：讀取不受系統校時影響的計時器
        self.start = time.monotonic()

    # 擷取下一格影片。
    def _grab_one(self, keep):
        """讀下一幀；keep=False 時只跳過不轉換（追進度用）。回傳是否成功。"""
        # 當 self.cap is not None 成立時處理下列分支
        if self.cap is not None:
            # 當 not keep 成立時處理下列分支
            if not keep:
                # 回傳影片擷取器：跳過或擷取目前畫格
                return self.cap.grab()
            # ok、bgr：執行 self.cap.read 的操作
            ok, bgr = self.cap.read()
            # 當 not ok 成立時處理下列分支
            if not ok:
                # 回傳停用
                return False
            # RGB 色彩：執行 cv2.cvtColor 的操作
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            # 影格：限制影像最大邊長
            self.frame = _shrink(Image.fromarray(rgb).convert('RGBA'))
            # 回傳啟用
            return True
        # 當 self.iterator is not None 成立時處理下列分支
        if self.iterator is not None:
            # 嘗試執行此區段，交由下方對應的例外處理復原
            try:
                # arr：呼叫 next 取得結果
                arr = next(self.iterator)
            # 處理此處列出的例外情況
            except (StopIteration, IndexError, RuntimeError):
                # 回傳停用
                return False
            # 當 keep 成立時處理下列分支
            if keep:
                # 影格：限制影像最大邊長
                self.frame = _shrink(Image.fromarray(arr).convert('RGBA'))
            # 回傳啟用
            return True
        # 回傳停用
        return False

    # 推進影片讀取位置。
    def _read(self, steps):
        # 逐一取出索引，來源為 range(steps)
        for i in range(steps):
            # 當 not self._grab_one(keep=i == steps - 1) 成立時處理下列分支
            if not self._grab_one(keep=(i == steps - 1)):
                # 將解碼位置移回影片開頭
                self._rewind()
                # 當 not self._grab_one(keep=True) 成立時處理下列分支
                if not self._grab_one(keep=True):
                    # 到此結束這次呼叫
                    return
                # self.index：0
                self.index = 0
                # 到此結束這次呼叫
                return
            # 依 1 調整self.index
            self.index += 1

    # 依經過時間取得目前影格。
    def frame_at(self, now):
        # 當 self.error 成立時處理下列分支
        if self.error:
            # 回傳0、None
            return 0, None
        # due：轉成整數
        due = int((now - self.start) * self.fps)
        # 當 due > self.index 成立時處理下列分支
        if due > self.index:
            # steps：依 due - self.index 計算
            steps = due - self.index
            # 當 steps > 5 成立時處理下列分支
            if steps > 5:
                # 電腦太慢跟不上時不要狂追，直接把時間軸對齊目前幀，避免卡頓
                # steps：1
                steps = 1
                # 起始位置或時間：依 now - (self.index + 1) / self.fps 計算
                self.start = now - (self.index + 1) / self.fps
            # 推進影片讀取位置
            self._read(steps)
        # 回傳self.index、影格
        return self.index, self.frame

    # 釋放媒體資源。
    def close(self):
        # 當 self.cap is not None 成立時處理下列分支
        if self.cap is not None:
            # 影片擷取器：釋放影片擷取器
            self.cap.release()
            # 影片擷取器：目前無值
            self.cap = None
        # 當 self.reader is not None 成立時處理下列分支
        if self.reader is not None:
            # 釋放媒體資源
            self.reader.close()
            # 備援影片讀取器：目前無值
            self.reader = None


# 用同一播放介面回報媒體無法載入
class MissingSource:
    """缺少套件或讀不到檔案時使用的空來源，只帶錯誤訊息。"""
    # 是否含多幀動畫：停用
    animated = False

    # 建立實例並初始化欄位。
    def __init__(self, error):
        # 錯誤說明：錯誤說明
        self.error = error

    # 依經過時間取得目前影格。
    def frame_at(self, now):
        # 回傳0、None
        return 0, None

    # 釋放媒體資源。
    def close(self):
        # 此處無需額外處理
        pass


# 依類型挑選媒體解碼器。
def open_media_source(path, kind):
    """依媒體類型建立對應的來源物件。"""
    # 當 not PIL_AVAILABLE 成立時處理下列分支
    if not PIL_AVAILABLE:
        # 回傳呼叫 MissingSource 取得結果
        return MissingSource('需安裝 Pillow 才能縮放圖片 / 播放 GIF 與影片')
    # 當 kind == 'video' 成立時處理下列分支
    if kind == 'video':
        # 回傳呼叫 VideoSource 取得結果
        return VideoSource(path)
    # 當 kind == 'gif' 成立時處理下列分支
    if kind == 'gif':
        # 回傳呼叫 GifSource 取得結果
        return GifSource(path)
    # 回傳呼叫 StillSource 取得結果
    return StillSource(path)


# 列出可用的圖片與影片套件。
def package_status():
    """回傳 (套件名稱, 是否可用, 用途) 清單，給設定頁顯示。"""
    # 回傳建立清單
    return [
        ('Pillow', PIL_AVAILABLE, '照片縮放 / GIF'),
        ('OpenCV', CV2_AVAILABLE or IMAGEIO_AVAILABLE, '影片播放'),
    ]


# 定義桌面工作台主視窗
class MemoryHub(tk.Frame):
    # 使用工作台的 Tk 事件迴圈與同一份資料目錄。
    def __init__(self, master):
        # 建立可獨立收合的監看視窗。
        super().__init__(master)
        self.home_overlay=None
        # 使用者設定：讀取並校正使用者設定
        self.settings = self.load_settings()
        # self.external_task：目前無值
        self.external_task=None
        # 上次儲存的設定：產生互不影響的完整複本
        self.saved_settings = deepcopy(self.settings)
        # 記憶頁碼：0
        self.memory_page = 0
        # 記錄本版本的首次開啟
        # 桌面入口統一記錄 Studio 產品版本。
        # 目前的浮動面板：目前無值
        self.sheet=None
        # self.palette：COLORS
        self.palette=COLORS
        # self.device：呼叫 DeviceTools 取得結果
        self.device=DeviceTools(self)
        # self.library：呼叫 MediaLibrary 取得結果
        self.library = MediaLibrary(APP_DIR / 'media_library')
        # 圖庫頁碼：0
        self.library_page = 0
        # 收藏項目清單：空清單
        self.library_items = []
        # 目前播報內容的識別值：目前無值
        self.speech_key = None
        # 句子輪播起始時間：time：讀取不受系統校時影響的計時器
        self.speech_start = time.monotonic()
        # self.edit_scope：'shared'
        self.edit_scope = 'shared'
        # 介面字型快取：空的對應表
        self.fonts = {}
        # 將舊版外部素材收進可攜圖庫
        self.migrate_media()
        self.apply_theme(self.settings['theme'])     # 【v0.6 新增】依設定套用配色主題
        # self：設定元件屬性
        self.configure(bg=COLORS['outer'])
        # self：設定視窗大小

        # self：限制視窗最小尺寸

        # self.browser_online、已連接的 AI 服務、聊天室清單：False、、
        self.browser_online, self.providers, self.rooms = False, [], []
        # 目前 AI 分頁：目前無值
        self.task_provider = None
        # 聊天室頁碼：0
        self.room_page = 0
        # 開場動畫顯示狀態：啟用
        self.splash = True
        # 開場時間起點：目前無值
        self.splash_start = None
        # 目前作業狀態：'idle'
        self.mode = 'idle'
        self.preview_state = None
        # 目前頁面：'首頁'
        self.page = '首頁'
        # 短暫提示文字：''
        self.toast = ''
        # 介面動畫計數：0
        self.frame_tick = 0
        # self.toast_handle：目前無值
        self.toast_handle = None
        self.image_cache = {}    # 保存已處理的圖片，避免每次重繪都重新縮放
        self.image_refs = []     # Tkinter 圖片必須保留參考，不然可能不顯示
        self.click_areas = []    # 每個可點按區域：(左,上,右,下,功能)
        self.inputs = {}         # 設定頁的滑鼠／鍵盤表單欄位預留
        # ---- 【v0.6 新增】媒體、hover 與設定頁狀態 ----
        self.sources = {}        # 已開啟的媒體來源：(路徑, 類型, 修改時間) → 來源物件
        self.live_layers = []    # 目前畫面上「會動」的媒體圖層，由 media_tick 逐幀更新
        self.mask_cache = {}     # 圓角遮罩快取
        self.hover = None        # 滑鼠目前停在哪個按鈕（action 字串）
        self.settings_tab = 'general'   # 設定頁目前分頁：display 顯示設定 / media 媒體素材
        self.media_part = 'character_bg'   # 媒體素材分頁 ① 目前選的部分
        self.media_kind = self.settings[MEDIA_SLOTS[self.media_part]['type_key']]  # ② 目前選的類型
        # ---- 【v0.7 新增】人物拖曳平移狀態 ----
        # 對話框拖曳起點：目前無值
        self.bubble_drag = None
        # 對話框實際中心比例：0.72、0.22
        self.bubble_anchor = (.72,.22)
        self.dragging = False    # 是否正在拖曳人物
        self.drag_start = None   # 拖曳起點：(滑鼠x, 滑鼠y, 起始位移x, 起始位移y)

        # self.canvas：執行 tk.Canvas 的操作
        self.canvas = tk.Canvas(self, bg=COLORS['outer'], borderwidth=0,
                                highlightthickness=0)
        # self.canvas：將元件加入版面
        self.canvas.pack(fill='both', expand=True)
        # 為 '<Configure>' 登記事件回呼
        self.canvas.bind('<Configure>', lambda event: self.draw())
        # 為 '<Button-1>' 登記事件回呼
        self.canvas.bind('<Button-1>', self.on_click)
        self.canvas.bind('<B1-Motion>', self.on_drag)              # 【v0.7 新增】拖曳人物
        # 為 '<ButtonRelease-1>' 登記事件回呼
        self.canvas.bind('<ButtonRelease-1>', self.on_release)
        # 【v0.6 修改】Windows / macOS / Tk9 的滾輪事件與 Linux 的 Button-4/5 統一交給 on_wheel
        # 為 '<MouseWheel>' 登記事件回呼
        self.canvas.bind('<MouseWheel>', self.on_wheel)
        # 為 '<Button-4>' 登記事件回呼
        self.canvas.bind('<Button-4>', lambda e: self.on_wheel(e, 1))
        # 為 '<Button-5>' 登記事件回呼
        self.canvas.bind('<Button-5>', lambda e: self.on_wheel(e, -1))
        self.canvas.bind('<Motion>', self.on_motion)          # 【v0.6 新增】按鈕 hover 效果
        # 為 '<Leave>' 登記事件回呼
        self.canvas.bind('<Leave>', self.on_leave)
        # 為 '<plus>' 登記事件回呼
        self.bind('<plus>', lambda e: not self.sheet and self.adjust_zoom(0.1))
        self.bind('<equal>', lambda e: not self.sheet and self.adjust_zoom(0.1))  # 不用按 Shift 的 + 鍵
        # 為 '<minus>' 登記事件回呼
        self.bind('<minus>', lambda e: not self.sheet and self.adjust_zoom(-0.1))
        # 為 '<Key-0>' 登記事件回呼
        self.bind('<Key-0>', lambda e: not self.sheet and self.reset_zoom())
        self.bind('<Key-r>', lambda e: not self.sheet and self.reset_position())   # 【v0.7 新增】R 鍵：人物位置置中
        # 關閉工作室時一併釋放監看資源。       # 【v0.6 新增】關窗時釋放影片檔
        # 為 '<Escape>' 登記事件回呼
        self.bind('<Escape>', lambda event: self.sheet.close() if self.sheet else self.end_splash() if self.splash else None)
        # self：等待介面閒置後執行
        self.after_idle(self.splash_frame)
        # 在 100 毫秒後執行 self.poll_browser
        self.after(100, self.poll_browser)
        # 在 300 毫秒後執行 self.tick_clock
        self.after(300, self.tick_clock)
        # 在 250 毫秒後執行 self.animate
        self.after(250, self.animate)
        self.after(MEDIA_TICK_MS, self.media_tick)             # 【v0.6 新增】GIF / 影片逐幀更新

    # ========================================================
    # [04] 共用繪圖：放大／縮小視窗不改變原本的版面座標
    # ========================================================
    # 計算畫布原點與等比縮放倍率。
    def geometry_scale(self):
        # 寬度：取最大值
        width = max(1, self.canvas.winfo_width())
        # 高度：取最大值
        height = max(1, self.canvas.winfo_height())
        # factor：取最小值
        factor = min((width - 12) / BASE_WIDTH, (height - 12) / BASE_HEIGHT)
        # factor：取最大值
        factor = max(factor, 0.05)
        # 上邊界：依 self.settings['show_dev_buttons'] 選擇對應值
        top = (height - BASE_HEIGHT*factor)/2 if self.settings['show_dev_buttons'] else 6
        # 回傳(width - BASE_WIDTH * factor) / 2、上邊界、factor
        return (width - BASE_WIDTH * factor) / 2, top, factor

    # 計算隱藏測試列後可回收的高度。
    def world_extension(self):
        # 當 self.settings['show_dev_buttons'] 成立時處理下列分支
        if self.settings['show_dev_buttons']:
            # 回傳0
            return 0
        # 縮放倍率：self.geometry_scale()中的2
        scale = self.geometry_scale()[2]
        # 回傳取最大值
        return max(0, (self.canvas.winfo_height()-12)/scale - 812)

    # 取得人物舞台邊界。
    def char_box(self):
        # 左邊界、上邊界、右邊界、下邊界：CHAR_CARD
        left, top, right, bottom = CHAR_CARD
        # 回傳左邊界、上邊界、右邊界、bottom + self.world_extension()
        return left, top, right, bottom+self.world_extension()

    # 讀取瀏覽器連線快照。
    def poll_browser(self):
        # 連線快照：讀取瀏覽器聊天室快照
        snapshot = read_status()
        # 當 snapshot != (self.browser_online, self.providers, self.rooms) 成立時處理下列分支
        if snapshot != (self.browser_online,self.providers,self.rooms):
            # self.browser_online、已連接的 AI 服務、聊天室清單：連線快照
            self.browser_online,self.providers,self.rooms = snapshot
            # 當 self.task_provider not in self.providers 成立時處理下列分支
            if self.task_provider not in self.providers:
                # 目前 AI 分頁：依 self.providers 選擇對應值
                self.task_provider = self.providers[0] if self.providers else None
                # 聊天室頁碼：0
                self.room_page = 0
            # 重畫目前頁面
            self.draw()
        # 在 1000 毫秒後執行 self.poll_browser
        self.after(1000,self.poll_browser)

    # 選出首頁要呈現的任務。
    def task_data(self):
        # 當 self.rooms 成立時處理下列分支
        if self.rooms:
            # 聊天室：聊天室清單中的0
            room = self.rooms[0]
            # 回傳組合欄位
            return dict(title=room['provider'],task=room['title'],status=room_label(room),
                        phase=room.get('activity') or '瀏覽器聊天室',progress=room.get('progress') if room['state']!='stale' else None,state=room['state'])
        # 當 self.providers 成立時處理下列分支
        if self.providers:
            # 回傳組合欄位
            return dict(title='AI Memory Hub',task='等待聊天室回報',status='已連接',
                        phase='瀏覽器已授權',progress=None,state='idle')
        # 任務資料：選擇示範或外部任務
        data = get_task_data(self.settings['show_demo'], self.mode)
        # 當 not self.settings['show_demo'] and REAL_TASK is None 成立時處理下列分支
        if not self.settings['show_demo'] and REAL_TASK is None:
            # 任務資料：更新
            data.update(task='前往任務頁連接 AI 聊天室',phase='等待連接',progress=None)
        # 回傳任務資料
        return data

    # 結束開場動畫。
    def end_splash(self):
        # 開場動畫顯示狀態：停用
        self.splash = False
        # 重畫目前頁面
        self.draw()

    # 依時間更新開場畫面。
    def splash_frame(self):
        # 當 not self.splash 成立時處理下列分支
        if not self.splash:
            # 到此結束這次呼叫
            return
        # 重畫目前頁面
        self.draw()
        # 當 self.splash 成立時處理下列分支
        if self.splash:
            # 在 32 毫秒後執行 self.splash_frame
            self.after(32,self.splash_frame)

    # 繪製啟動畫面。
    def draw_splash(self):
        # 當 self.canvas.winfo_width() < 10 成立時處理下列分支
        if self.canvas.winfo_width()<10:
            # 到此結束這次呼叫
            return
        # 目前時間：time：讀取不受系統校時影響的計時器
        now=time.monotonic()
        # 當 self.splash_start is None 成立時處理下列分支
        if self.splash_start is None:
            # 開場時間起點：目前時間
            self.splash_start=now
        # t：取最小值
        t=min(1,(now-self.splash_start)/1.1)
        # 當 t >= 1 成立時處理下列分支
        if t>=1:
            # 開場動畫顯示狀態：停用
            self.splash=False
            # 到此結束這次呼叫
            return
        # ease：依 1 - (1 - t) ** 3 計算
        ease=1-(1-t)**3
        # 垂直座標：依 408 + 22 * (1 - ease) 計算
        y=408+22*(1-ease)
        # 繪製矩形或圓角底板
        self.rect(198,y-42,282,y+42,COLORS['highlight'],radius=25)
        # 逐一取出索引，來源為 range(3)
        for i in range(3):
            # 高度：依 9 + (11 if i == 1 else 4) * ease + 4 * math.sin(t * 7 + i) 計算
            h=9+(11 if i==1 else 4)*ease+4*math.sin(t*7+i)
            # 水平座標：依 224 + i * 16 計算
            x=224+i*16
            # 繪製矩形或圓角底板
            self.rect(x-4,y-h,x+4,y+h,COLORS['accent'],radius=4)
        # 在指定位置顯示'Memory Hub'
        self.txt(240,y+80,'Memory Hub',25,bold=True,anchor='center')
        # 繪製矩形或圓角底板
        self.rect(208,y+122,272,y+125,COLORS['track'],radius=2)
        # 繪製矩形或圓角底板
        self.rect(208,y+122,209+63*ease,y+125,COLORS['accent'],radius=2)

    # 依實測字寬截短標籤。
    def fit_label(self,text,size,width,bold=False):
        # 文字內容：' '：串接字串
        text=' '.join(str(text).split())
        # sc：self.geometry_scale()中的2
        sc=self.geometry_scale()[2]
        # 顯示字型：取得指定字級和字重的快取字型
        font=self.ui_font(max(8,round(size*sc*self.settings['font_scale']*1.12)),bold)
        # 當 font.measure(text) <= width * sc 成立時處理下列分支
        if font.measure(text)<=width*sc:
            # 回傳文字內容
            return text
        # 在 text and font.measure(text + '…') > width * sc 成立期間重複處理
        while text and font.measure(text+'…')>width*sc:
            # 文字內容：文字內容中的:-1
            text=text[:-1]
        # 回傳依 text + '…' 計算
        return text+'…'

    # 將設計座標換成畫布像素。
    def pos(self, x, y):
        # 左邊界、上邊界、factor：計算畫布原點與等比縮放倍率
        left, top, factor = self.geometry_scale()
        # 回傳left + x * factor、top + y * factor
        return left + x * factor, top + y * factor

    # 繪製矩形或圓角底板。
    def rect(self, x1, y1, x2, y2, fill, outline='', radius=0, width=1):
        # 畫布左側位置、畫布上側位置：將設計座標換成畫布像素
        ax, ay = self.pos(x1, y1)
        # 畫布右側位置、畫布下側位置：將設計座標換成畫布像素
        bx, by = self.pos(x2, y2)
        # 縮放倍率：self.geometry_scale()中的2
        scale = self.geometry_scale()[2]
        # 當 radius <= 0 成立時處理下列分支
        if radius <= 0:
            # self.canvas：繪製矩形
            self.canvas.create_rectangle(ax, ay, bx, by, fill=fill, outline=outline, width=width)
            # 到此結束這次呼叫
            return
        # r：取最小值
        r = min(radius * scale, (bx - ax) / 2, (by - ay) / 2)
        # Canvas 近似圓角矩形，跨平台無需額外圖形庫
        # 當 PIL_AVAILABLE 成立時處理下列分支
        if PIL_AVAILABLE:
            # 寬度、高度：max(1, round(bx - ax))、max(1, round(by - ay))
            w, h = max(1, round(bx-ax)), max(1, round(by-ay))
            # 索引鍵：'surface'、寬度、高度、round(r, 1)、填色、外框色、寬度
            key = ('surface', w, h, round(r,1), fill, outline, width)
            # 當 key not in self.image_cache 成立時處理下列分支
            if key not in self.image_cache:
                # ss：3
                ss = 3
                # im：Image：建立空白影像
                im = Image.new('RGBA', (w*ss, h*ss))
                # ImageDraw.Draw(im)：繪製圓角矩形
                ImageDraw.Draw(im).rounded_rectangle((0,0,w*ss-1,h*ss-1), radius=r*ss,
                    fill=fill or None, outline=outline or None, width=max(1, round(width*scale*ss)))
                # 已縮放圖片快取中的key：ImageTk：建立 Tk 圖片
                self.image_cache[key] = ImageTk.PhotoImage(im.resize((w,h), Image.Resampling.LANCZOS))
            # 畫布圖片：已縮放圖片快取中的key
            photo = self.image_cache[key]
            # 畫布圖片參照：加入項目（photo）
            self.image_refs.append(photo)
            # self.canvas：將圖片放到畫布
            self.canvas.create_image(ax, ay, anchor='nw', image=photo)
            # 到此結束這次呼叫
            return
        # pts：空清單
        pts = []
        # 逐一取出中心橫座標、中心縱座標、起始位置或時間，來源為 ((bx - r, ay + r, -90), (bx - r, by - r, 0), (ax + …
        for cx, cy, start in ((bx-r, ay+r, -90), (bx-r, by-r, 0),
                              (ax+r, by-r, 90), (ax+r, ay+r, 180)):
            # 逐一取出angle，來源為 range(start, start + 91, 10)
            for angle in range(start, start+91, 10):
                # t：執行 math.radians 的操作
                t = math.radians(angle)
                # pts：加入一組資料（(cx + r * math.cos(t), cy + r * math.sin(…）
                pts.extend((cx+r*math.cos(t), cy+r*math.sin(t)))
        # self.canvas：繪製多邊形
        self.canvas.create_polygon(pts, smooth=False,
                                   fill=fill, outline=outline, width=width)

    # 疊放陰影和卡片底色。
    def card(self, x1, y1, x2, y2, fill, outline='', radius=14, shadow=True):
        """【v0.6 新增】卡片：先畫往右下偏移的陰影，再畫本體，做出浮起來的感覺。"""
        # 當 shadow 成立時處理下列分支
        if shadow:
            # 繪製矩形或圓角底板
            self.rect(x1, y1+2, x2, y2+2, COLORS['shadow'], radius=radius)
        # 繪製矩形或圓角底板
        self.rect(x1, y1, x2, y2, fill, outline, radius)

    # 依介面字級繪製文字。
    def txt(self, x, y, text, size=14, color=None, bold=False, anchor='nw', width=None):
        # 畫布左側位置、畫布上側位置：將設計座標換成畫布像素
        ax, ay = self.pos(x, y)
        # 縮放倍率：self.geometry_scale()中的2
        scale = self.geometry_scale()[2]
        # font_scale：轉成浮點數
        font_scale = float(self.settings['font_scale'])
        # 字型像素尺寸：取最大值
        pixels = max(8, round(size * scale * font_scale * 1.12))
        # 顯示字型：取得指定字級和字重的快取字型
        font = self.ui_font(pixels, bold)
        # opts：組合欄位
        opts = dict(text=str(text), font=font, fill=color or COLORS['text'], anchor=anchor)
        # 當 width 成立時處理下列分支
        if width:
            # opts中的寬度：依 width * scale 計算
            opts['width'] = width * scale
        # 回傳執行 self.canvas.create_text 的操作
        return self.canvas.create_text(ax, ay, **opts)

    # 取得指定字級和字重的快取字型。
    def ui_font(self, pixels, bold=False):
        # family：使用者設定中的font_family
        family = self.settings['font_family']
        # 索引鍵：family、字型像素尺寸、bold
        key = (family, pixels, bold)
        # 當 key not in self.fonts 成立時處理下列分支
        if key not in self.fonts:
            # resolved：family
            resolved = family
            # 當 family == 'Microsoft JhengHei' and self.tk.call('tk', 'windowingsyste… 成立時處理下列分支
            if family == 'Microsoft JhengHei' and self.tk.call('tk', 'windowingsystem') == 'x11':
                # resolved：'Noto Sans CJK TC'
                resolved = 'Noto Sans CJK TC'
            # 介面字型快取中的key：執行 tkfont.Font 的操作
            self.fonts[key] = tkfont.Font(self, family=resolved, size=-pixels,
                                          weight='bold' if bold else 'normal')
        # 回傳介面字型快取中的key
        return self.fonts[key]

    # 繪製橢圓。
    def oval(self, x1, y1, x2, y2, fill, outline=''):
        # 畫布左側位置、畫布上側位置：將設計座標換成畫布像素
        ax, ay = self.pos(x1, y1)
        # 畫布右側位置、畫布下側位置：將設計座標換成畫布像素
        bx, by = self.pos(x2, y2)
        # self.canvas：繪製橢圓
        self.canvas.create_oval(ax, ay, bx, by, fill=fill, outline=outline)

    # 登記可點按區域。
    def hitbox(self, box, action):
        """註冊點擊區域；若日後增加按鈕，在畫完按鈕後加一個 hitbox。"""
        # 點擊區域清單：加入項目（(*box, action)）
        self.click_areas.append((*box, action))

    # 繪製按鈕並登記動作。
    def button(self, box, label, action, size=12, active=False, color=None, radius=10, bold=False):
        """【v0.6 新增】統一按鈕外觀：一般 / hover（滑鼠移上）/ 選取中 三種狀態。
        ★ 想改所有按鈕的樣式，只要改這個函式。
        """
        # hovered：self.hover == action
        hovered = self.hover == action
        # 當 active 成立時處理下列分支
        if active:
            # 填色、外框色：COLORS中的highlight、''
            fill, outline = COLORS['highlight'], ''
        # 當 hovered 成立時處理下列分支
        elif hovered:
            # 填色、外框色：COLORS中的游標下的動作、''
            fill, outline = COLORS['hover'], ''
        else:
            # 填色、外框色：COLORS中的task、''
            fill, outline = COLORS['task'], ''
        # x1、y1、x2、y2：範圍座標
        x1, y1, x2, y2 = box
        # 繪製矩形或圓角底板
        self.rect(x1, y1, x2, y2, fill, outline, radius, width=2 if (active or hovered) else 1)
        # 在指定位置顯示顯示名稱
        self.txt((x1+x2)/2, (y1+y2)/2, label, size, color, bold=bold or active, anchor='center')
        # 將點擊範圍連到 action
        self.hitbox(box, action)

    # ========================================================
    # [07] 媒體：人物、人物背景、系統背景三者各自獨立（照片 / 影片 / GIF）
    # ========================================================
    # 解析可讀的素材路徑。
    def resolve_image_path(self, name):
        # 當 not name 成立時處理下列分支
        if not name:
            # 回傳目前無值
            return None
        # 檔案路徑：執行 Path(name).expanduser 的操作
        path = Path(name).expanduser()
        # 當 not path.is_absolute() 成立時處理下列分支
        if not path.is_absolute():
            # 檔案路徑：依 APP_DIR / path 計算
            path = APP_DIR / path
        # 回傳依 path.is_file() 選擇對應值
        return path if path.is_file() else None

    # 載入或重用媒體來源。
    def get_source(self, path, kind):
        """【v0.6 新增】取得（必要時開啟）媒體來源；檔案被改過會自動重新讀取。"""
        # 嘗試執行此區段，交由下方對應的例外處理復原
        try:
            # mtime：path.stat().st_mtime
            mtime = path.stat().st_mtime
        # 處理此處列出的例外情況
        except OSError:
            # mtime：0
            mtime = 0
        # 索引鍵：str(path)、媒體類型、mtime
        key = (str(path), kind, mtime)
        # 當 key not in self.sources 成立時處理下列分支
        if key not in self.sources:
            # 已開啟的媒體來源中的key：依類型挑選媒體解碼器
            self.sources[key] = open_media_source(path, kind)
        # 回傳已開啟的媒體來源中的key
        return self.sources[key]

    # 關閉來源並清理畫格快取。
    def release_sources(self):
        """【v0.6 新增】換素材時關閉舊的影片檔並清空快取。"""
        # 逐一取出媒體來源，來源為 self.sources.values()
        for src in self.sources.values():
            # 釋放媒體資源
            src.close()
        # 已開啟的媒體來源：清空
        self.sources.clear()
        # 已縮放圖片快取：清空
        self.image_cache.clear()

    # 建立或重用圓角透明遮罩。
    def rounded_mask(self, w, h, r):
        """【v0.6 新增】圓角遮罩（白色＝保留），讓背景圖跟卡片一樣有圓角。"""
        # 索引鍵：寬度、高度、r
        key = (w, h, r)
        # 當 key not in self.mask_cache 成立時處理下列分支
        if key not in self.mask_cache:
            # 透明遮罩：Image：建立空白影像
            mask = Image.new('L', (w, h), 0)
            # ImageDraw.Draw(mask)：繪製圓角矩形
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, w-1, h-1), radius=r, fill=255)
            # 圓角遮罩快取中的key：透明遮罩
            self.mask_cache[key] = mask
        # 回傳圓角遮罩快取中的key
        return self.mask_cache[key]

    # 縮放並合成人物或背景畫格。
    def render_frame(self, frame, w, h, fit, zoom, bob, radius, dim, fast, layout=None):
        """【v0.6 新增】把一幀素材處理成畫面要的大小。
        cover：裁切填滿整個框（背景用）
        contain：等比例完整顯示並置中，可用 zoom 放大縮小、bob 上下浮動（人物用）
        dim：蓋一層半透明黑，讓背景暗一點、文字更清楚
        radius：圓角裁切
        layout：【v0.7 新增】(縮放基準寬, 縮放基準高, 中心點 x 偏移, 中心點 y 偏移)，單位像素。
                人物用：「縮放基準」決定 100% 時的大小，但實際繪製範圍是整個圖層
                （整張人物卡片），所以放大後只會被卡片外框裁切，不會被上下欄位切掉。
        """
        # 縮放取樣方式：依 fast 選擇對應值
        method = Image.Resampling.BILINEAR if fast else Image.Resampling.LANCZOS
        # 當 frame.info.get('pixel_art') 成立時處理下列分支
        if frame.info.get('pixel_art'):
            # 縮放取樣方式：Image.Resampling.NEAREST
            method = Image.Resampling.NEAREST
        # 當 fit == 'cover' 成立時處理下列分支
        if fit == 'cover':
            # 合成影像：執行 ImageOps.fit 的操作
            out = ImageOps.fit(frame, (w, h), method=method)
        else:
            # 【v0.7 修改】有 layout 時用「縮放基準框」算大小、用偏移量決定中心點
            # fw、fh、中心橫座標、中心縱座標：依 layout 選擇對應值
            fw, fh, cx, cy = layout if layout else (w, h, w/2, h/2)
            # 縮放比例：取最小值
            ratio = min(fw*zoom / frame.width, fh*zoom / frame.height)
            # nw、nh：max(1, int(frame.width * ratio))、max(1, int(frame.height * ratio))
            nw, nh = max(1, int(frame.width*ratio)), max(1, int(frame.height*ratio))
            # sprite：影格：調整圖片尺寸
            sprite = frame.resize((nw, nh), method)
            # 合成影像：Image：建立空白影像
            out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            # 【v0.6 修正】用 paste 取代 alpha_composite：放大超出框時自動裁切，不再報錯
            # 合成影像：把影格貼入指定位置
            out.paste(sprite, (int(cx - nw/2), int(cy - nh/2) + bob))
        # 當 dim > 0 成立時處理下列分支
        if dim > 0:
            # shade：Image：建立空白影像
            shade = Image.new('RGBA', (w, h), (0, 0, 0, int(255*dim)))
            # 合成影像：Image：合成透明圖層
            out = Image.alpha_composite(out.convert('RGBA'), shade)
        # 當 radius > 0 成立時處理下列分支
        if radius > 0:
            # 合成影像：合成影像：轉換影像模式（'RGBA'）
            out = out.convert('RGBA')
            # 合成影像：設定透明度通道
            out.putalpha(ImageChops.multiply(out.getchannel('A'), self.rounded_mask(w, h, radius)))
        # 回傳ImageTk：建立 Tk 圖片
        return ImageTk.PhotoImage(out)

    # 把媒體放入指定畫面區塊。
    def place_media(self, filename, kind, box, fit='cover', zoom=1.0, bob=0, radius=0, dim=0.0,
                    layout=None):
        """【v0.6 新增】在指定區塊顯示照片 / GIF / 影片，成功回傳 True。
        會動的素材登記到 live_layers，之後由 media_tick 只更換圖片、不重畫整頁。
        """
        # 檔案路徑：解析可讀的素材路徑
        path = self.resolve_image_path(filename)
        # 當 path is None 成立時處理下列分支
        if path is None:
            # 回傳停用
            return False
        # 媒體類型：依 kind in MEDIA_KINDS 選擇對應值
        kind = kind if kind in MEDIA_KINDS else (detect_media_kind(path) or 'image')
        # x1、y1、x2、y2：範圍座標
        x1, y1, x2, y2 = box
        # 畫布左側位置、畫布上側位置：將設計座標換成畫布像素
        ax, ay = self.pos(x1, y1)
        # 畫布右側位置、畫布下側位置：將設計座標換成畫布像素
        bx, by = self.pos(x2, y2)
        # 寬度、高度：max(1, int(bx - ax))、max(1, int(by - ay))
        w, h = max(1, int(bx-ax)), max(1, int(by-ay))
        # 當 not PIL_AVAILABLE 成立時處理下列分支
        if not PIL_AVAILABLE:
            # 回傳使用 Tk 的基本圖片顯示
            return self.place_plain_image(path, kind, box, (ax, ay, bx, by))
        # 媒體來源：載入或重用媒體來源
        src = self.get_source(path, kind)
        # 項目索引、影格：依經過時間取得目前影格
        idx, frame = src.frame_at(time.monotonic())
        # 當 frame is None 成立時處理下列分支
        if frame is None:
            # 當 src.error 成立時處理下列分支
            if src.error:
                # 在指定位置顯示'⚠ ' + src.error
                self.txt((x1+x2)/2, (y1+y2)/2, '⚠ ' + src.error, 11,
                         COLORS['danger'], anchor='center', width=(x2-x1)-24)
            # 回傳停用
            return False
        # r：轉成整數
        r = int(radius * self.geometry_scale()[2])
        # 【v0.7 新增】layout 傳入的是邏輯座標 (基準寬, 基準高, 中心x, 中心y)，這裡換成像素
        # 當 layout is not None 成立時處理下列分支
        if layout is not None:
            # sc：self.geometry_scale()中的2
            sc = self.geometry_scale()[2]
            # layout：int(layout[0] * sc)、int(layout[1] * sc)、int((layout[2] - x1) * sc)、int((layout[3] - y1) * sc)
            layout = (int(layout[0]*sc), int(layout[1]*sc),
                      int((layout[2]-x1)*sc), int((layout[3]-y1)*sc))
        # 畫格繪製參數：寬度、高度、fit、round(zoom, 2)、人物垂直偏移、r、round(dim, 2)、layout
        params = (w, h, fit, round(zoom, 2), bob, r, round(dim, 2), layout)
        # 畫布圖片：取得已縮放的畫格
        photo = self.cached_frame(src, idx, frame, params)
        # 畫布物件：self.canvas：將圖片放到畫布
        item = self.canvas.create_image(ax, ay, anchor='nw', image=photo)
        # 畫布圖片參照：加入項目（photo）
        self.image_refs.append(photo)
        # 當 src.animated 成立時處理下列分支
        if src.animated:
            # 動畫圖層清單：加入項目（{'src': src, 'item': item, 'idx': idx, 'p…）
            self.live_layers.append({'src': src, 'item': item, 'idx': idx, 'params': params})
        # 回傳啟用
        return True

    # 取得已縮放的畫格。
    def cached_frame(self, src, idx, frame, params):
        """【v0.6 新增】GIF / 照片處理後的結果放快取；影片每幀都不同就不快取。"""
        # 寬度、高度、fit、zoom、人物垂直偏移、r、dim、layout：畫格繪製參數
        w, h, fit, zoom, bob, r, dim, layout = params
        # 當 isinstance(src, VideoSource) 成立時處理下列分支
        if isinstance(src, VideoSource):
            # 回傳縮放並合成人物或背景畫格
            return self.render_frame(frame, w, h, fit, zoom, bob, r, dim, fast=True, layout=layout)
        # 【v0.7 修改】拖曳人物時改用快速縮放，拖動才順；放開後自動重畫高品質版本
        # 快速繪圖模式：src.animated or self.dragging
        fast = src.animated or self.dragging
        # 索引鍵：依 (id(src), idx, fast) + params 計算
        key = (id(src), idx, fast) + params
        # 當 key not in self.image_cache 成立時處理下列分支
        if key not in self.image_cache:
            if len(self.image_cache) > 400:   # 簡單的快取上限，避免記憶體一直長大
                # 已縮放圖片快取：清空
                self.image_cache.clear()
            # 已縮放圖片快取中的key：縮放並合成人物或背景畫格
            self.image_cache[key] = self.render_frame(frame, w, h, fit, zoom, bob, r, dim,
                                                      fast=fast, layout=layout)
        # 回傳已縮放圖片快取中的key
        return self.image_cache[key]

    # 使用 Tk 的基本圖片顯示。
    def place_plain_image(self, path, kind, box, pixel_box):
        """未安裝 Pillow 時的退路（保留 v0.5 行為）：只顯示 PNG / GIF 靜態圖、不縮放。"""
        # 畫布左側位置、畫布上側位置、畫布右側位置、畫布下側位置：pixel_box
        ax, ay, bx, by = pixel_box
        # 當 kind == 'video' 成立時處理下列分支
        if kind == 'video':
            # x1、y1、x2、y2：範圍座標
            x1, y1, x2, y2 = box
            # 顯示「⚠ 播放影片需安裝 Pillow + opencv-python」
            self.txt((x1+x2)/2, (y1+y2)/2, '⚠ 播放影片需安裝 Pillow + opencv-python', 11,
                     COLORS['danger'], anchor='center', width=(x2-x1)-24)
            # 回傳停用
            return False
        # 嘗試執行此區段，交由下方對應的例外處理復原
        try:
            # 畫布圖片：tk：建立 Tk 圖片
            photo = tk.PhotoImage(file=str(path))
            # 畫布圖片參照：加入項目（photo）
            self.image_refs.append(photo)
            # self.canvas：將圖片放到畫布
            self.canvas.create_image((ax+bx)/2, (ay+by)/2, image=photo)
            # 回傳啟用
            return True
        # 處理此處列出的例外情況
        except tk.TclError:
            # 回傳停用
            return False

    # 透過共用媒體流程顯示圖片。
    def draw_image(self, filename, box, fit='cover', zoom=1.0, bob=0):
        """【v0.6 修改】保留 v0.5 的函式名稱與參數，內部改走 place_media，
        類型依副檔名判斷；舊程式或外掛呼叫 draw_image 依然有效。
        """
        # 回傳把媒體放入指定畫面區塊
        return self.place_media(filename, detect_media_kind(filename), box, fit, zoom, bob)

    # 取得指定欄位的素材路徑與類型。
    def slot_media(self, slot):
        """【v0.6 新增】回傳某個部分目前的 (路徑, 類型)。"""
        # 欄位設定：MEDIA_SLOTS中的slot
        info = MEDIA_SLOTS[slot]
        # 回傳使用者設定中的info['path_key']、使用者設定中的info['type_key']
        return self.settings[info['path_key']], self.settings[info['type_key']]

    # 決定本次人物與動作素材。
    def character_state(self):
        state = self.preview_state or self.task_data().get('state','idle')
        return portrait_state(state)

    def character_image_for_mode(self):
        # 桌面右欄直接從預設人物取待機及任務狀態素材。
        path = sprite(self.character_state(), selected_key(self.settings), PIL_AVAILABLE, portrait=True)
        return path, 'gif' if PIL_AVAILABLE else 'image'

    # 繪製主題漸層背景。
    def draw_default_background(self, box, radius):
        """【v0.6 新增】沒有自訂主背景時，畫主題色的直向漸層（無 Pillow 時用純色）。"""
        # 當 not PIL_AVAILABLE 成立時處理下列分支
        if not PIL_AVAILABLE:
            # 到此結束這次呼叫
            return
        # x1、y1、x2、y2：範圍座標
        x1, y1, x2, y2 = box
        # 畫布左側位置、畫布上側位置：將設計座標換成畫布像素
        ax, ay = self.pos(x1, y1)
        # 畫布右側位置、畫布下側位置：將設計座標換成畫布像素
        bx, by = self.pos(x2, y2)
        # 寬度、高度：max(1, int(bx - ax))、max(1, int(by - ay))
        w, h = max(1, int(bx-ax)), max(1, int(by-ay))
        # r：轉成整數
        r = int(radius * self.geometry_scale()[2])
        # 索引鍵：'gradient'、使用者設定中的配色主題、寬度、高度、r
        key = ('gradient', self.settings['theme'], w, h, r)
        # 當 key not in self.image_cache 成立時處理下列分支
        if key not in self.image_cache:
            # 上邊界：Image：建立空白影像
            top = Image.new('RGB', (w, h), COLORS['grad_top'])
            # 下邊界：Image：建立空白影像
            bottom = Image.new('RGB', (w, h), COLORS['grad_bottom'])
            # ramp：Image.linear_gradient('L')：調整圖片尺寸
            ramp = Image.linear_gradient('L').resize((w, h))
            # 合成影像：Image.composite(bottom, top, ramp)：轉換影像模式（'RGBA'）
            out = Image.composite(bottom, top, ramp).convert('RGBA')
            # 合成影像：設定透明度通道
            out.putalpha(self.rounded_mask(w, h, r))
            # 已縮放圖片快取中的key：ImageTk：建立 Tk 圖片
            self.image_cache[key] = ImageTk.PhotoImage(out)
        # 畫布圖片：已縮放圖片快取中的key
        photo = self.image_cache[key]
        # 畫布圖片參照：加入項目（photo）
        self.image_refs.append(photo)
        # self.canvas：將圖片放到畫布
        self.canvas.create_image(ax, ay, anchor='nw', image=photo)

    # ========================================================
    # [05] 首頁：直式版面，任務卡 + 人物區 + 右側選單
    # ========================================================
    # 重畫目前頁面。
    def draw(self):
        # 當 not self.canvas.winfo_exists() 成立時處理下列分支
        if not self.canvas.winfo_exists():
            # 到此結束這次呼叫
            return
        # 當 len(self.image_cache) > 450 成立時處理下列分支
        if len(self.image_cache) > 450:
            # 已縮放圖片快取：清空
            self.image_cache.clear()
        # self.canvas：刪除繪圖物件
        self.canvas.delete('all')
        # 畫布圖片參照：清空
        self.image_refs.clear()
        # 點擊區域清單：清空
        self.click_areas.clear()
        self.live_layers.clear()      # 【v0.6 新增】動態圖層每次重畫重新登記
        # self.canvas：設定元件屬性
        self.canvas.configure(bg=COLORS['outer'])
        # 當 self.splash 成立時處理下列分支
        if self.splash:
            # 繪製啟動畫面
            self.draw_splash()
            # 當 self.splash 成立時處理下列分支
            if self.splash:
                # 到此結束這次呼叫
                return
        # world_bottom：依 self.settings['show_dev_buttons'] 選擇對應值
        world_bottom = 800 if self.settings['show_dev_buttons'] else self.char_box()[3]+14
        # 繪製矩形或圓角底板
        self.rect(0, 0, 480, world_bottom, COLORS['background'], radius=25)
        # ★ 主系統背景：換背景只需在設定頁「媒體素材 → 主頁面背景」指定。
        # 【v0.6 修改】支援照片 / 影片 / GIF，圓角裁切並依 background_dim 暗化。
        # 檔案路徑、媒體類型：取得指定欄位的素材路徑與類型
        path, kind = self.slot_media('system_bg')
        # 當 not self.place_media(path, kind, (0, 0, 480, world_bottom), 'cover', … 成立時處理下列分支
        if not self.place_media(path, kind, (0, 0, 480, world_bottom), 'cover',
                                radius=25, dim=self.settings['background_dim']):
            # 繪製主題漸層背景
            self.draw_default_background((0, 0, 480, world_bottom), 25)
        # 繪製時間、日期與天氣入口
        self.draw_header()
        # 當 self.page == '首頁' 成立時處理下列分支
        if self.page == '首頁':
            # 繪製任務摘要與人物舞台
            self.draw_home()
        else:
            # 依頁面名稱選擇內容
            self.render_page(self.page)
        # 繪製工具列和選取狀態
        self.draw_navigation()
        # 繪製頁尾與可選測試列
        self.draw_footer()
        if self.home_overlay:self.home_overlay()
        # 當 self.toast 成立時處理下列分支
        if self.toast:
            # 【v0.6 修改】提示訊息改成有陰影的卡片
            # 疊放陰影和卡片底色
            self.card(26, 706, 364, 754, COLORS['toast_bg'], COLORS['toast_border'], 12)
            # 在指定位置顯示短暫提示文字
            self.txt(42, 730, self.toast, 12, COLORS['text'], anchor='w', width=308)

        # 當 self.sheet 成立時處理下列分支
        if self.sheet:
            # 繪製半透明圓角面板
            self.glass((0,0,480,max(900,world_bottom+40)),24,fill='#121019',alpha=.65)

    # 繪製時間、日期與天氣入口。
    def draw_header(self):
        """★ 修改時間格式、天氣來源與 Wi-Fi 圖示請從這裡加程式碼。"""
        # 目前時間：datetime：讀取本機日期時間
        now = datetime.now()
        # weekday：'一二三四五六日'中的now.weekday()
        weekday = '一二三四五六日'[now.weekday()]
        # custom_bg：解析可讀的素材路徑
        custom_bg = self.resolve_image_path(self.settings['system_bg_image'])
        # 當 custom_bg 成立時處理下列分支
        if custom_bg:
            # 繪製半透明圓角面板
            self.glass((17, 6, 229, 77), 22, alpha=.91)
        # clock_size：取最小值
        clock_size = min(36, 40/self.settings['font_scale'])
        # 在指定位置顯示now.strftime('%H:%M')
        self.txt(29, 32, now.strftime('%H:%M'), clock_size, bold=True, anchor='w')
        # 在指定位置顯示f'{now.month} 月 {now.day} 日\u3000星期{weekday}'
        self.txt(32, 64, f'{now.month} 月 {now.day} 日　星期{weekday}', 12, COLORS['muted'], anchor='w')
        # weather：執行 self.device.summary 的操作
        weather = self.device.summary()
        # 繪製矩形或圓角底板
        self.rect(330, 25, 461, 58, COLORS['panel'], radius=17)
        # 繪製橢圓
        self.oval(344, 36, 355, 47, COLORS['gold'])
        # 在指定位置顯示self.fit_label(weather, 12, 99)
        self.txt(403, 41, self.fit_label(weather,12,99), 12, anchor='center')
        # 將點擊範圍連到 'weather_sheet'
        self.hitbox((323,12,469,66),'weather_sheet')

    # 繪製任務摘要與人物舞台。
    def draw_home(self):
        """首頁：改任務區高度、人物框大小、文字位置，就修改此函式。"""
        # 任務資料：選出首頁要呈現的任務
        data = self.task_data()
        # 疊放陰影和卡片底色
        self.card(17, 85, 463, 232, COLORS['task'], radius=24)
        # 繪製矩形或圓角底板
        self.rect(18,109,22,194,COLORS['gold'],radius=2)
        # 在指定位置顯示'AI Memory Hub' if not self.providers and self.mode == 'idle' and sel…
        self.txt(37, 99, 'AI Memory Hub' if not self.providers and self.mode == 'idle' and self.settings['show_demo']
                 else data['title'], 21, bold=True)
        # 繪製矩形或圓角底板
        self.rect(345, 102, 445, 130, COLORS['highlight'], radius=14)
        # 繪製橢圓
        self.oval(355, 113, 362, 120, COLORS['accent'])
        # 在指定位置顯示任務資料中的status
        self.txt(402, 116, data['status'], 11, COLORS['pill_text'], bold=True, anchor='center')
        # 在指定位置顯示self.fit_label(data['task'], 15, 399)
        self.txt(37, 145, self.fit_label(data['task'],15,399), 15)
        # 當 data['progress'] is not None 成立時處理下列分支
        if data['progress'] is not None:
            # pct：取最小值
            pct = min(100,max(0,float(data['progress'])))
            # 繪製矩形或圓角底板
            self.rect(37,181,443,186,COLORS['track'],radius=3)
            # 當 pct 成立時處理下列分支
            if pct:
                # 繪製矩形或圓角底板
                self.rect(37,181,37+406*pct/100,186,COLORS['fill'],radius=3)
            # 在指定位置顯示f'{int(pct)}%'
            self.txt(443,194,f'{int(pct)}%',12,COLORS['accent'],bold=True,anchor='ne')
        # 當 data.get('state') == 'running' 成立時處理下列分支
        elif data.get('state')=='running':
            # 水平座標：依 37 + self.frame_tick % 32 * 10 計算
            x = 37 + (self.frame_tick%32)*10
            # 繪製矩形或圓角底板
            self.rect(37,181,443,185,COLORS['track'],radius=2)
            # 繪製矩形或圓角底板
            self.rect(x,181,x+72,185,COLORS['accent'],radius=2)
        # 在指定位置顯示self.fit_label(data['phase'], 12, 328)
        self.txt(37,194,self.fit_label(data['phase'],12,328),12,COLORS['muted'])

        # ★ 人物區範圍；人物背景和人物素材「分開設定」。
        # 人物舞台邊界：取得人物舞台邊界
        char_area = self.char_box()
        # 疊放陰影和卡片底色
        self.card(*char_area, COLORS['panel'], radius=24)
        # bg_path、bg_kind：取得指定欄位的素材路徑與類型
        bg_path, bg_kind = self.slot_media('character_bg')
        # 當 not self.place_media(bg_path, bg_kind, char_area, 'cover', radius=24) 成立時處理下列分支
        if not self.place_media(bg_path, bg_kind, char_area, 'cover', radius=24):
            # 把媒體放入指定畫面區塊
            self.place_media(scene_file(self.settings['scene_id']), 'image', char_area, 'cover', radius=24)
        # 人物動作原型：沒有載入正式人物素材時，繼續使用抽象佔位圖。
        # image_path、image_kind：決定本次人物與動作素材
        image_path, image_kind = self.character_image_for_mode()
        # 人物以原始影格顯示，固定照片不做整張上下抖動。
        # 【v0.7 修正】人物的繪製範圍從 CHAR_FIT_BOX 改成「整張人物卡片」CHAR_CARD：
        #   - 100% 大小仍以 CHAR_FIT_BOX 為基準（外觀和 v0.6 一樣）
        #   - 放大後超出 CHAR_FIT_BOX 的部分照樣畫出來，只有超出卡片外框才裁切（套卡片圓角）
        #   - 中心點 = 基準框中心 + 使用者拖曳的位移
        # fx1、fy1、fx2、fy2：CHAR_FIT_BOX
        fx1, fy1, fx2, fy2 = CHAR_FIT_BOX
        # 原水平位移、原垂直位移：使用者設定中的character_offset_x、使用者設定中的character_offset_y
        ox, oy = self.settings['character_offset_x'], self.settings['character_offset_y']
        # layout：fx2 - fx1、fy2 - fy1 + self.world_extension()、(fx1 + fx2) / 2 + ox、(fy1 + fy2 + self.world_extension()) / 2 + oy
        layout = (fx2-fx1, fy2-fy1+self.world_extension(), (fx1+fx2)/2 + ox, (fy1+fy2+self.world_extension())/2 + oy)
        # 當 not self.place_media(image_path, image_kind, char_area, 'contain', zo… 成立時處理下列分支
        # 六位預設角色沿用阿澪的右欄構圖與原本縮放倍率。
        fw,fh,cx,cy=layout
        layout=(fw,fh,cx,cy+fw*.53)
        if not self.place_media(image_path, image_kind, char_area, 'contain',
                                zoom=self.settings['character_scale']*2.1,
                                radius=24, layout=layout):
            # 中心縱座標：依 499 + self.world_extension() / 2 計算
            cy=499+self.world_extension()/2
            # 範圍座標：131、cy - 20、259、cy + 20
            box=(131,cy-20,259,cy+20)
            # 繪製半透明圓角面板
            self.glass(box,20,alpha=.90)
            self.txt(195,cy,'選擇預設人物',13,bold=True,anchor='center')
            self.hitbox(box,'character_menu')
        # 當 self.resolve_image_path(image_path) 成立時處理下列分支
        if self.resolve_image_path(image_path):
            # 繪製人物選單和疊加控制項
            self.draw_character_overlay(image_path, image_kind)
        else:
            # 繪製對話框並登記拖曳區
            self.draw_speech(time.monotonic())

    # 繪製人物選單和疊加控制項。
    def draw_character_overlay(self, image_path, image_kind):
        """在人物圖層之上繪製快捷選單，並保留框內拖曳及滾輪縮放。"""
        # 索引鍵：取得目前人物的設定識別值
        key=selected_key(self.settings)
        # 名稱：依實測字寬截短標籤
        name=self.fit_label(label(self.settings,key),12,100)
        # 繪製按鈕並登記動作
        self.button((219,257,361,293),name+'  ▾','character_menu',12,radius=16)
        if self.character_state()=='idle' and not self.preview_state:
            self.glass((34,257,104,293),12,fill=COLORS['panel'])
            self.txt(69,275,'等候輸入',10,anchor='center')
        if self.preview_state:
            self.glass((31,300,176,333),13,fill=COLORS['panel'])
            self.txt(103,316,'預覽 · '+STATUS_LABELS[self.preview_state],12,anchor='center')
        # 【v0.7 新增】「置中」按鈕：人物被拖曳過才出現，一鍵回到預設位置
        # 當 self.settings['character_offset_x'] or self.settings['character_offse… 成立時處理下列分支
        if self.settings['character_offset_x'] or self.settings['character_offset_y']:
            # hovered：self.hover == 'pos_reset'
            hovered = self.hover == 'pos_reset'
            # 繪製半透明圓角面板
            self.glass((107, 263, 177, 298), 12, fill=COLORS['hover'] if hovered else None,
                       outline=COLORS['accent'] if hovered else None)
            # 顯示「置中」
            self.txt(142, 280, '置中', 11, anchor='center')
            # 將點擊範圍連到 'pos_reset'
            self.hitbox((107, 263, 177, 298), 'pos_reset')
        # 繪製對話框並登記拖曳區
        self.draw_speech(time.monotonic())
        # 人物區其餘位置可拖曳；最先登記＝優先度最低，不會蓋掉上面的按鈕
        # 點擊區域清單：插入指定內容（0）
        self.click_areas.insert(0, (*self.char_box(), 'char_drag'))

    # 繪製半透明圓角面板。
    def glass(self, box, radius, fill=None, alpha=0.90, outline=None):
        """【v0.7 新增】半透明圓角底（毛玻璃感）：下面的人物會淡淡透出來。
        Tk Canvas 本身不支援半透明，所以用 Pillow 產生帶透明度的圖片；
        沒有 Pillow 時改用網點（stipple）近似半透明。
        """
        # 填色：fill or COLORS['panel']
        fill = fill or COLORS['panel']
        # 外框色：outline or ''
        outline = outline or ''
        # x1、y1、x2、y2：範圍座標
        x1, y1, x2, y2 = box
        # 畫布左側位置、畫布上側位置：將設計座標換成畫布像素
        ax, ay = self.pos(x1, y1)
        # 畫布右側位置、畫布下側位置：將設計座標換成畫布像素
        bx, by = self.pos(x2, y2)
        # 寬度、高度：max(1, int(bx - ax))、max(1, int(by - ay))
        w, h = max(1, int(bx-ax)), max(1, int(by-ay))
        # r：轉成整數
        r = int(radius * self.geometry_scale()[2])
        # 當 PIL_AVAILABLE 成立時處理下列分支
        if PIL_AVAILABLE:
            # 索引鍵：'glass'、填色、alpha、寬度、高度、r
            key = ('glass', fill, alpha, w, h, r)
            # 當 key not in self.image_cache 成立時處理下列分支
            if key not in self.image_cache:
                # RGB 色彩：轉成不可變序列
                rgb = tuple(int(fill[i:i+2], 16) for i in (1, 3, 5))
                # img：Image：建立空白影像
                img = Image.new('RGBA', (w, h), rgb + (int(255*alpha),))
                # img：設定透明度通道
                img.putalpha(ImageChops.multiply(img.getchannel('A'), self.rounded_mask(w, h, r)))
                # 已縮放圖片快取中的key：ImageTk：建立 Tk 圖片
                self.image_cache[key] = ImageTk.PhotoImage(img)
            # 畫布圖片：已縮放圖片快取中的key
            photo = self.image_cache[key]
            # 畫布圖片參照：加入項目（photo）
            self.image_refs.append(photo)
            # self.canvas：將圖片放到畫布
            self.canvas.create_image(ax, ay, anchor='nw', image=photo)
            # 當 outline 成立時處理下列分支
            if outline:
                # 繪製矩形或圓角底板
                self.rect(x1, y1, x2, y2, '', outline, radius)
        else:
            # self.canvas：繪製矩形
            self.canvas.create_rectangle(ax, ay, bx, by, fill=fill, outline=outline, stipple='gray50')
        # 【v0.7】原 v0.5 的 activity 說明文字維持註解停用：#self.txt(195, 699, data['activity'], ...)

    # 選擇狀態專屬或共用句子。
    def speech_lines(self):
        return messages_for_state(self.settings, self.character_state())

    # 繪製對話框並登記拖曳區。
    def draw_speech(self, now):
        # 聊天室：依 self.rooms 選擇對應值
        room=self.rooms[0] if self.rooms else None
        # 聊天室播報文字：依最新聊天室活動產生播報
        notice=conversation_line(room) if not self.preview_state else ''
        # 句子清單：選擇狀態專屬或共用句子
        lines=self.speech_lines()
        # 索引鍵：聊天室播報文字、tuple(lines)
        key=(self.character_state(),bool(notice),tuple(lines))
        # 當 key != self.speech_key 成立時處理下列分支
        if key!=self.speech_key:
            # 目前播報內容的識別值、句子輪播起始時間：索引鍵、目前時間
            self.speech_key,self.speech_start=key,now
        # 已經過的時間：依 now - self.speech_start 計算
        elapsed=now-self.speech_start
        line=bubble_text(lines,notice,elapsed)
        if not line and self.character_state()=='idle' and not notice:
            line=WAITING_LINES.get(self.settings['companion_id'],'我在等候你的下一步。')
        if not line and not self.bubble_drag:
            return
        # 左邊界、上邊界、右邊界、下邊界：取得人物舞台邊界
        left,top,right,bottom=self.char_box()
        # 寬度、高度：right - left、bottom - top
        width,height=right-left,bottom-top
        # 對話框所屬人物：取得目前人物的設定識別值
        persona=selected_key(self.settings)
        # 儲存的位置：使用者設定中的各人物的對話框位置：讀取對應欄位（persona）
        position=self.settings['speech_positions'].get(persona,DEFAULT_SPEECH_POSITION)
        # 水平比例、垂直比例：儲存的位置
        px,py=position
        # 對話框實際中心比例：水平比例、垂直比例
        self.bubble_anchor=(px,py)
        # 對話框文字先量測再限位；最上方保留人物選單的操作空間。
        # 畫布物件：在指定位置顯示line[:86] + ('…' if len(line) > 86 else '')
        item=self.txt(0,0,line[:86]+('…' if len(line)>86 else ''),12,anchor='center',width=160)
        # self.canvas：更新畫布物件屬性
        self.canvas.itemconfigure(item,justify='left',fill='#32293c')
        # x1、y1、x2、y2：self.canvas：量測物件外框
        x1,y1,x2,y2=self.canvas.bbox(item)
        # 縮放倍率：self.geometry_scale()中的2
        scale=self.geometry_scale()[2]
        # 寬度：取最小值
        w=min(width-18,(x2-x1)/scale+28)
        # 高度：依 (y2 - y1) / scale + 18 計算
        h=(y2-y1)/scale+18
        # 中心橫座標：取最大值
        cx=max(left+9+w/2,min(right-9-w/2,left+px*width))
        # 中心縱座標：取最大值
        cy=max(top+55+h/2,min(bottom-20-h/2,top+py*height))
        # 對話框實際中心比例：(cx - left) / width、(cy - top) / height
        self.bubble_anchor=((cx-left)/width,(cy-top)/height)
        # 範圍座標：cx - w / 2、cy - h / 2、cx + w / 2、cy + h / 2
        box=(cx-w/2,cy-h/2,cx+w/2,cy+h/2)
        # 尾端指向：依 cx < (left + right) / 2 選擇對應值
        direction=1 if cx<(left+right)/2 else -1
        # 對話框尾端位置：依 cx + direction * w * 0.3 計算
        tip=cx+direction*w*.30
        # self.canvas：繪製多邊形
        self.canvas.create_polygon(*self.pos(tip-8,box[3]-2),*self.pos(tip+8,box[3]-2),*self.pos(tip+direction*12,box[3]+10),fill='#fff8eb',outline='')
        # 繪製矩形或圓角底板
        self.rect(*box,'#fff8eb',radius=14)
        # self.canvas：重新設定畫布物件位置
        self.canvas.coords(item,*self.pos(cx,cy))
        # self.canvas：將文字提升到最上層
        self.canvas.tag_raise(item)
        # 將點擊範圍連到 'bubble_drag'
        self.hitbox(box,'bubble_drag')

    # 依頁面名稱選擇內容。
    def render_page(self, name):
        """★ 想新增頁面：PAGE_NAMES 新增名稱，再在這裡增加 elif。"""
        # 疊放陰影和卡片底色
        self.card(17, 88, 373, 761+self.world_extension(), COLORS['panel'], radius=24)
        # 在指定位置顯示名稱
        self.txt(35, 120, name, 23, bold=True, anchor='w')
        # 當 name == '任務' 成立時處理下列分支
        if name == '任務':
            # 顯示各 AI 與聊天室任務
            self.draw_tasks_page()
        # 當 name == '記憶' 成立時處理下列分支
        elif name == '記憶':
            # 列出目前頁的活動紀錄
            self.draw_memory_page()
        # 當 name == '審核' 成立時處理下列分支
        elif name == '審核':
            # 顯示審核頁
            self.draw_review_page()
        # 當 name == '設定' 成立時處理下列分支
        elif name == '設定':
            # 顯示設定頁與頁籤
            self.draw_settings_page()
        else:
            # 在指定位置顯示f'頁面「{name}」尚未新增'
            self.txt(35, 170, f'頁面「{name}」尚未新增', 14, COLORS['muted'])

    # 顯示各 AI 與聊天室任務。
    def draw_tasks_page(self):
        # 建立按鈕「連接 AI」
        self.button((248,101,355,138),'連接 AI','setup_ai',12,active=True,radius=18)
        # 當 not self.providers 成立時處理下列分支
        if not self.providers:
            # 顯示「AI 聊天室」
            self.txt(36,175,'AI 聊天室',17,bold=True)
            # hint：依 self.browser_online 選擇對應值
            hint = '請在瀏覽器中授權你想追蹤的 AI。' if self.browser_online else '連接瀏覽器後，可在這裡查看正在運作的聊天室。'
            # 在指定位置顯示hint
            self.txt(36,221,hint,14,COLORS['muted'],width=308)
            # 當 self.settings['show_demo'] or REAL_TASK 成立時處理下列分支
            if self.settings['show_demo'] or REAL_TASK:
                # 任務資料：選出首頁要呈現的任務
                data=self.task_data()
                # 在指定位置顯示'示範任務' if self.settings['show_demo'] else '外部任務'
                self.txt(36,338,'示範任務' if self.settings['show_demo'] else '外部任務',12,COLORS['muted'])
                # 在指定位置顯示任務資料中的task
                self.txt(36,375,data['task'],15,width=310)
            # 到此結束這次呼叫
            return
        # count：計算項目數
        count=len(self.providers)
        # 寬度：依 (320 - 5 * (count - 1)) / count 計算
        width=(320-5*(count-1))/count
        # 逐一取出索引、名稱，來源為 enumerate(self.providers)
        for i,name in enumerate(self.providers):
            # 水平座標：依 35 + i * (width + 5) 計算
            x=35+i*(width+5)
            # 尺寸：取最小值
            size=min(13, width/(len(name)*.83*self.settings['font_scale']))
            # 繪製按鈕並登記動作
            self.button((x,156,x+width,196),name,'ai_tab:'+name,size,
                        active=name==self.task_provider,radius=13)
        # rows：逐項篩選並整理資料
        rows=[r for r in self.rooms if r['provider']==self.task_provider]
        # 在指定位置顯示f'{self.task_provider}  ·  {len(rows)} 個分頁'
        self.txt(36,225,f'{self.task_provider}  ·  {len(rows)} 個分頁',16,bold=True)
        # 當 not rows 成立時處理下列分支
        if not rows:
            # 顯示「等待聊天室回報。請開啟已授權網站的對話分頁。」
            self.txt(36,278,'等待聊天室回報。請開啟已授權網站的對話分頁。',13,COLORS['muted'],width=300)
            # 到此結束這次呼叫
            return
        # 頁數：依 (len(rows) + 3) // 4 計算
        pages=(len(rows)+3)//4
        # 聊天室頁碼：取最小值
        self.room_page=min(self.room_page,pages-1)
        # 逐一取出索引、這筆紀錄，來源為 enumerate(rows[self.room_page * 4:self.room_page * …
        for i,row in enumerate(rows[self.room_page*4:self.room_page*4+4]):
            # 垂直座標：依 272 + 95 * i 計算
            y=272+95*i
            # 繪製矩形或圓角底板
            self.rect(35,y,355,y+84,COLORS['task'],radius=17)
            # 在指定位置顯示self.fit_label(row['title'], 15, 286, True)
            self.txt(49,y+10,self.fit_label(row['title'],15,286,True),15,bold=True)
            # 在指定位置顯示LABELS中的row['state']
            self.txt(49,y+40,room_label(row),12,COLORS['accent'])
            if row.get('task_id'):
                self.txt(49,y+60,row['task_id'],10,COLORS['muted'])
            # stamp：datetime.fromtimestamp(row['seen'])：格式化日期時間
            stamp=datetime.fromtimestamp(row['seen']).strftime('%H:%M:%S')
            # 在指定位置顯示stamp
            self.txt(340,y+49,stamp,11,COLORS['muted'],anchor='ne')
            # 當 row['state'] in ('unknown', 'stale', 'stopped') 成立時處理下列分支
            if not row.get('task_id') and row['state'] in ('unknown','stale','stopped'):
                # 建立按鈕「確認完成」
                self.button((155,y+38,252,y+77),'確認完成','confirm_room:'+row['id'],10,radius=12)
        # 當 pages > 1 成立時處理下列分支
        if pages>1:
            # 當 self.room_page 成立時處理下列分支
            if self.room_page:
                # 建立按鈕「上一頁」
                self.button((35,666,110,702),'上一頁','rooms_prev',11)
            # 在指定位置顯示f'{self.room_page + 1} / {pages}'
            self.txt(195,683,f'{self.room_page+1} / {pages}',12,anchor='center')
            # 當 self.room_page + 1 < pages 成立時處理下列分支
            if self.room_page+1<pages:
                # 建立按鈕「下一頁」
                self.button((280,666,355,702),'下一頁','rooms_next',11)

    # 列出目前頁的活動紀錄。
    def show_memory_issue(self):
        if journal.problem:
            self.show_toast('記憶暫停｜'+journal.problem,ms=7000)

    def retry_memory(self):
        if journal.check():
            journal.release('Memory Hub Studio '+PRODUCT)
            self.show_toast('記憶資料庫已恢復。')
        else:
            self.show_memory_issue()
        self.draw()

    def draw_memory_page(self):
        # 顯示「活動記錄」
        self.txt(35, 163, '活動記錄', 19, bold=True)
        # rows：journal：列出保存的紀錄
        rows = journal.entries(6,self.memory_page*5)
        if journal.problem:
            self.txt(36,217,journal.problem,13,width=306)
            self.button((35,320,355,370),'重試記憶資料庫','retry_memory',active=True)
            return
        # 逐一取出索引、這筆紀錄，來源為 enumerate(rows[:5])
        for i,row in enumerate(rows[:5]):
            # 垂直座標：依 210 + i * 84 計算
            y=210+i*84
            # 繪製矩形或圓角底板
            self.rect(35,y,355,y+76,COLORS['task'],radius=14)
            # stamp：datetime.fromtimestamp(row['stamp'])：格式化日期時間
            stamp=datetime.fromtimestamp(row['stamp']).strftime('%m/%d %H:%M')
            # 在指定位置顯示row['kind'] + '  ·  ' + stamp
            self.txt(48,y+8,row['kind']+'  ·  '+stamp,10,COLORS['accent'])
            # 在指定位置顯示self.fit_label(row['title'], 14, 290, True)
            self.txt(48,y+26,self.fit_label(row['title'],14,290,True),14,bold=True)
            # 在指定位置顯示self.fit_label(row['detail'], 11, 290, False)
            self.txt(48,y+49,self.fit_label(row['detail'],11,290,False),11,COLORS['muted'])
            # 將點擊範圍連到 'memory_detail:' + str(i)
            self.hitbox((35,y,355,y+76),'memory_detail:'+str(i))
        # 當 self.memory_page 成立時處理下列分支；建立按鈕「較新紀錄」
        if self.memory_page:self.button((35,656,150,700),'較新紀錄','memory_prev')
        # 當 len(rows) > 5 成立時處理下列分支；建立按鈕「較早紀錄」
        if len(rows)>5:self.button((240,656,355,700),'較早紀錄','memory_next')

    # 顯示審核頁。
    def draw_review_page(self):
        """★ 新增正式記憶修改審核、批准、拒絕、版本差異請寫在這裡。"""
        # 顯示「人工審核」
        self.txt(35, 174, '人工審核', 17, bold=True)
        self.txt(35,219,'查看目前專案草稿、引文及人工裁定。',13,COLORS['muted'],width=305)
        self.button((35,275,355,320),'開啟人工審核','open_review',active=True)


    # 顯示設定頁與頁籤。
    def draw_settings_page(self):
        """★ 設定頁：修改字體、背景、人物與示範資料開關都集中在這裡。
        【v0.6 修改】分成「顯示設定」與「媒體素材」兩個分頁。
        """
        # 逐一取出索引、索引鍵、顯示名稱，來源為 enumerate((('general', '一般'), ('display', '外觀'), ('…
        for i, (key, label) in enumerate((('general','一般'),('display', '外觀'), ('media', '圖庫'), ('speech', '訊息'))):
            # 水平座標：依 35 + 81 * i 計算
            x = 35 + 81*i
            # 繪製按鈕並登記動作
            self.button((x, 150, x+76, 188), label, 'settings_tab:'+key, 13,
                        active=self.settings_tab == key, radius=18)
        # 當 self.settings_tab == 'general' 成立時處理下列分支
        if self.settings_tab == 'general':
            # 顯示「裝置與連線」
            self.txt(38,218,'裝置與連線',18,bold=True)
            # 逐一取出索引、標題、hint、操作代號，來源為 enumerate([('所在地天氣', '設定定位、搜尋城市，或開啟系統天氣。', 'weather…
            for i,(title,hint,action) in enumerate([
                ('所在地天氣','設定定位、搜尋城市，或開啟系統天氣。','weather_sheet'),
                ('手機安裝與更新','掃描 QR Code，在 iPhone 加入主畫面。','install_phone'),
                ('電腦即時畫面','產生同 Wi-Fi 專用的網址與 QR Code。','phone_sheet'),
                ('連接 AI','安裝瀏覽器擴充功能、登入及排除問題。','setup_ai')]):
                # 垂直座標：依 265 + 95 * i 計算
                y=265+95*i
                # 建立一列設定按鈕
                self.setting_button(y,title+'　›',action)
                # 在指定位置顯示hint
                self.txt(44,y+48,hint,11,COLORS['muted'],width=305)
        # 當 self.settings_tab == 'media' 成立時處理下列分支
        elif self.settings_tab == 'media':
            # 顯示圖庫分類、預覽和收藏
            self.draw_media_settings()
        # 當 self.settings_tab == 'speech' 成立時處理下列分支
        elif self.settings_tab == 'speech':
            # 顯示句子的狀態覆寫設定
            self.draw_speech_settings()
        else:
            # 顯示外觀設定
            self.draw_display_settings()

    # 顯示外觀設定。
    def draw_display_settings(self):
        """v0.5 原有的設定項目（全部保留）＋ v0.6 新增的主題 / 暗化 / 全部還原。"""
        # demo：依 self.settings['show_demo'] 選擇對應值
        demo = '開啟' if self.settings['show_demo'] else '關閉'
        # 建立一列設定按鈕
        self.setting_button(200, f'示範資料：{demo}', 'toggle_demo')
        # dev：依 self.settings['show_dev_buttons'] 選擇對應值
        dev = '顯示' if self.settings['show_dev_buttons'] else '隱藏'
        # 建立一列設定按鈕
        self.setting_button(250, f'測試按鈕：{dev}', 'toggle_dev')
        # 建立按鈕「字體縮小 −」
        self.setting_button(300, '字體縮小 −', 'font_down', left=35, right=190)
        # 建立按鈕「字體放大 ＋」
        self.setting_button(300, '字體放大 ＋', 'font_up', left=200, right=355)
        # 在指定位置顯示f"目前字體：{self.settings['font_family']} / {self.settings['font_scale']:…
        self.txt(38, 350, f"目前字體：{self.settings['font_family']} / {self.settings['font_scale']:.1f} 倍",
                 11, COLORS['muted'])
        # 建立按鈕「修改字體名稱」
        self.setting_button(372, '修改字體名稱', 'choose_font')
        # 【v0.6 新增】配色主題：點一下換下一套
        # 建立一列設定按鈕
        self.setting_button(422, f"配色主題：{self.settings['theme']}  ⟳", 'theme_next')
        # 【v0.6 新增】主背景暗化程度
        # dim：轉成整數
        dim = int(self.settings['background_dim'] * 100)
        # 建立按鈕「背景暗化 −」
        self.setting_button(472, '背景暗化 −', 'dim_down', left=35, right=145)
        # 繪製矩形或圓角底板
        self.rect(152, 472, 238, 514, COLORS['background'], COLORS['border'], 8)
        # 在指定位置顯示f'{dim}%'
        self.txt(195, 493, f'{dim}%', 12, anchor='center')
        # 建立按鈕「背景暗化 ＋」
        self.setting_button(472, '背景暗化 ＋', 'dim_up', left=245, right=355)
        # 建立按鈕「開啟素材圖庫　›」
        self.setting_button(522, '開啟素材圖庫　›', 'settings_tab:media')
        # 建立按鈕「重設素材選擇」
        self.setting_button(572, '重設素材選擇', 'clear_images', left=35, right=190,
                            color=COLORS['danger'])
        # 建立按鈕「全部設定還原預設」
        self.setting_button(572, '全部設定還原預設', 'reset_all_settings', left=200, right=355,
                            color=COLORS['danger'])
        # 建立按鈕「手機測試　›」
        self.setting_button(620,'手機測試　›','phone_sheet')
        # 顯示媒體套件的可用狀態
        self.draw_package_status(664)

    # 顯示媒體套件的可用狀態。
    def draw_package_status(self, y):
        """【v0.6 新增】顯示選裝套件是否已安裝，缺套件時提示安裝指令。"""
        # 水平座標：36
        x = 36
        # 缺少的套件：空清單
        missing = []
        # 逐一取出名稱、ok、usage，來源為 package_status()
        for name, ok, usage in package_status():
            # mark：依 ok 選擇對應值
            mark = '✓' if ok else '✗'
            # 在指定位置顯示f'{mark} {name}'
            self.txt(x, y, f'{mark} {name}', 11, COLORS['ok'] if ok else COLORS['danger'], bold=True)
            # 當 not ok 成立時處理下列分支
            if not ok:
                # 缺少的套件：加入項目（usage）
                missing.append(usage)
            # 依 120 調整水平座標
            x += 120
        # 當 missing 成立時處理下列分支
        if missing:
            # 在指定位置顯示f"缺少套件（{'、'.join(missing)}）：py -m pip install pillow opencv-python"
            self.txt(36, y+22, f"缺少套件（{'、'.join(missing)}）：py -m pip install pillow opencv-python",
                     10, COLORS['muted'], width=318)

    # 建立一列設定按鈕。
    def setting_button(self, y, label, action, left=35, right=355, color=None):
        """【v0.6 修改】改用共用 button()，自動有 hover 效果。"""
        # 繪製按鈕並登記動作
        self.button((left, y, right, y+42), label, action, 12, color=color, radius=10)

    # ========================================================
    # [12] 【v0.6 新增】設定頁「媒體素材」分頁：① 選部分 → ② 選類型 → ③ 選檔案
    # ========================================================
    # 顯示圖庫分類、預覽和收藏。
    def draw_media_settings(self):
        """★ 想新增可替換的部分（例如任務卡背景），在 [02] MEDIA_SLOTS 加一筆，
        再到繪圖處呼叫 place_media 即可；這個分頁會自動多出按鈕。
        """
        # 建立按鈕「圖庫工具 ▾」
        self.button((244,98,355,137),'圖庫工具 ▾','gallery_tools',12,active=True)
        # 逐一取出索引、索引鍵、欄位設定，來源為 enumerate(MEDIA_SLOTS.items())
        for i, (key, info) in enumerate(MEDIA_SLOTS.items()):
            # 水平座標：依 35 + 108 * i 計算
            x = 35 + 108*i
            # 繪製按鈕並登記動作
            self.button((x, 209, x+102, 247), info['label'], 'media_part:'+key,
                        active=self.media_part == key)
        # 檔案路徑、媒體類型：取得指定欄位的素材路徑與類型
        path, kind = self.slot_media(self.media_part)
        # 預覽範圍：35、265、355、407
        preview = (35, 265, 355, 407)
        # 繪製矩形或圓角底板
        self.rect(*preview, COLORS['background'], radius=16)
        # 當 not self.place_media(path, kind, preview, MEDIA_SLOTS[self.media_part… 成立時處理下列分支
        if not self.place_media(path, kind, preview, MEDIA_SLOTS[self.media_part]['fit'], radius=16):
            # hint：依 path 選擇對應值
            hint = '原檔位置已變更，請重新匯入' if path else '尚未選擇素材'
            # 在指定位置顯示hint
            self.txt(195, 336, hint, 13, COLORS['muted'], anchor='center')
        # 建立按鈕「＋  匯入並套用」
        self.button((35, 416, 233, 457), '＋  匯入並套用', 'media_pick', 13, active=True)
        # 建立按鈕「還原預設」
        self.button((241, 416, 355, 457), '還原預設', 'media_reset_part', 12)
        # 累計值：計算項目數
        total = len(self.library_items)
        # 頁數：取最大值
        pages = max(1, (total+3)//4)
        # 圖庫頁碼：取最小值
        self.library_page = min(self.library_page, pages-1)
        # 在指定位置顯示f'已收藏  ·  {total}'
        self.txt(36, 482, f'已收藏  ·  {total}', 14, bold=True)
        # 當 not total 成立時處理下列分支
        if not total:
            # 顯示「匯入的素材會保存在這裡。」
            self.txt(36, 530, '匯入的素材會保存在這裡。', 12, COLORS['muted'])
        # 逐一取出這筆紀錄、media，來源為 enumerate(self.library_items[self.library_page * 4:…
        for row, media in enumerate(self.library_items[self.library_page*4:self.library_page*4+4]):
            # 垂直座標：依 516 + row * 45 計算
            y = 516 + row*45
            # 項目索引：依 self.library_page * 4 + row 計算
            idx = self.library_page*4 + row
            # 選取狀態：media == self.resolve_image_path(path)
            active = media == self.resolve_image_path(path)
            # 操作代號：依 'use_media:' + str(idx) 計算
            action = 'use_media:'+str(idx)
            # 填色：COLORS中的'highlight' if active else 'hover' if self.hover == action else 'task'
            fill = COLORS['highlight' if active else 'hover' if self.hover==action else 'task']
            # 繪製矩形或圓角底板
            self.rect(35, y, 355, y+39, fill, radius=11)
            # thumb：40、y + 4、77、y + 35
            thumb = (40, y+4, 77, y+35)
            # 當 not self.gallery_thumbnail(media, thumb) 成立時處理下列分支
            if not self.gallery_thumbnail(media, thumb):
                # 在指定位置顯示'▷'
                self.txt(58, y+20, '▷', 14, COLORS['muted'], anchor='center')
            # 縮放倍率：self.geometry_scale()中的2
            scale = self.geometry_scale()[2]
            # 顯示字型：取得指定字級和字重的快取字型
            font = self.ui_font(max(8, round(12*scale*self.settings['font_scale']*1.12)))
            # 顯示名稱：名稱
            label = media.name
            # 在 len(label) > 1 and font.measure(label) > 220 * scale 成立期間重複處理
            while len(label)>1 and font.measure(label)>220*scale:
                # 顯示名稱：依 label[:-2] + '…' 計算
                label = label[:-2]+'…'
            # 在指定位置顯示顯示名稱
            self.txt(87, y+19, label, 12, anchor='w')
            # 當 active 成立時處理下列分支
            if active:
                # 在指定位置顯示'✓'
                self.txt(338, y+19, '✓', 14, COLORS['accent'], anchor='center')
            # 將點擊範圍連到 action
            self.hitbox((35,y,355,y+39),action)
        # 當 pages > 1 成立時處理下列分支
        if pages > 1:
            # 當 self.library_page 成立時處理下列分支
            if self.library_page:
                # 建立按鈕「上一頁」
                self.button((35, 700, 118, 738), '上一頁', 'gallery_prev')
            # 在指定位置顯示f'{self.library_page + 1} / {pages}'
            self.txt(195, 719, f'{self.library_page+1} / {pages}', 12, anchor='center')
            # 當 self.library_page + 1 < pages 成立時處理下列分支
            if self.library_page+1 < pages:
                # 建立按鈕「下一頁」
                self.button((270, 700, 355, 738), '下一頁', 'gallery_next')

    # 保持比例繪製收藏縮圖。
    def gallery_thumbnail(self, path, box):
        # 當 not PIL_AVAILABLE or detect_media_kind(path) == 'video' 成立時處理下列分支
        if not PIL_AVAILABLE or detect_media_kind(path)=='video':
            # 回傳停用
            return False
        # x1、y1：將設計座標換成畫布像素
        x1, y1 = self.pos(*box[:2])
        # x2、y2：將設計座標換成畫布像素
        x2, y2 = self.pos(*box[2:])
        # 尺寸：max(1, round(x2 - x1))、max(1, round(y2 - y1))
        size = max(1, round(x2-x1)), max(1, round(y2-y1))
        # 索引鍵：'thumbnail'、str(path)、尺寸
        key = ('thumbnail', str(path), size)
        # 當 key not in self.image_cache 成立時處理下列分支
        if key not in self.image_cache:
            # 嘗試執行此區段，交由下方對應的例外處理復原
            try:
                # 在限定範圍使用 Image.open(path)，離開時自動釋放
                with Image.open(path) as im:
                    # thumb：執行 ImageOps.fit 的操作
                    thumb = ImageOps.fit(im.convert('RGBA'), size, method=Image.Resampling.LANCZOS)
                # 透明遮罩：建立或重用圓角透明遮罩
                mask = self.rounded_mask(*size, max(2, size[0]//6))
                # thumb：設定透明度通道
                thumb.putalpha(ImageChops.multiply(thumb.getchannel('A'), mask))
                # 已縮放圖片快取中的key：ImageTk：建立 Tk 圖片
                self.image_cache[key] = ImageTk.PhotoImage(thumb)
            # 處理此處列出的例外情況
            except (OSError, ValueError):
                # 回傳停用
                return False
        # 畫布圖片：已縮放圖片快取中的key
        photo = self.image_cache[key]
        # 畫布圖片參照：加入項目（photo）
        self.image_refs.append(photo)
        # self.canvas：將圖片放到畫布
        self.canvas.create_image(x1,y1,anchor='nw',image=photo)
        # 回傳啟用
        return True

    # 重新列出目前分類的素材。
    def refresh_library(self):
        # 收藏項目清單：self.library：列出保存的紀錄
        self.library_items = self.library.entries(self.media_part)
        # 圖庫頁碼：0
        self.library_page = 0

    # 顯示句子的狀態覆寫設定。
    def draw_speech_settings(self):
        # 顯示「浮動訊息」
        self.txt(36, 218, '浮動訊息', 19, bold=True)
        # 顯示「每句顯示 10 秒，再隱藏 10 秒，依序循環。」
        self.txt(36, 252, '每句顯示 10 秒。有即時任務時，和任務播報輪流顯示。', 12, COLORS['muted'], width=316)
        # 逐一取出索引、索引鍵、顯示名稱，來源為 enumerate(STATE_LABELS.items())
        for i, (key, label) in enumerate(STATE_LABELS.items()):
            # 水平座標、垂直座標：35 + i % 3 * 108、312 + i // 3 * 44
            x, y = 35+(i%3)*108, 312+(i//3)*44
            # 繪製按鈕並登記動作
            self.button((x, y, x+102, y+37), label, 'speech_scope:'+key,
                        active=self.edit_scope == key)
        scope = self.edit_scope
        override = self.settings['state_messages'].get(scope)
        lines = messages_for_state(self.settings,scope)
        title = ('共用句子' if scope=='shared' or override==[] else
                 '專屬句子' if override else '內建狀態句')
        # 在指定位置顯示f'{title}  ·  {len(lines)}'
        self.txt(36, 451, f'{title}  ·  {len(lines)}', 15, bold=True)
        for i, line in enumerate(lines[:5]):
            # 在指定位置顯示line[:15] + ('…' if len(line) > 15 else '')
            self.txt(38, 487+i*28, line[:22]+('…' if len(line)>22 else ''), 12, COLORS['muted'])
        if len(lines)>5:
            # 在指定位置顯示f'另有 {len(lines) - 4} 句'
            self.txt(38, 635, f'另有 {len(lines)-5} 句', 11, COLORS['muted'])
        # 繪製按鈕並登記動作
        self.button((35, 656, 355, 701), '編輯'+STATE_LABELS[self.edit_scope]+'句子', 'edit_speech', active=True)

    # 開啟句子編輯面板。
    def edit_speech(self):
        # 句子適用狀態：self.edit_scope
        scope = self.edit_scope
        # 浮動面板：呼叫 Sheet 取得結果
        panel=Sheet(self,STATE_LABELS[scope]+'句子',COLORS)
        # 目前內容：依 scope == 'shared' 選擇對應值
        current=messages_for_state(self.settings,scope)
        if scope!='shared':
            current=self.settings['state_messages'].get(scope,current)
        # 執行 panel.text 的操作
        panel.text('每行一句。清空後關閉共用訊息。' if scope=='shared' else '每行一句。清空後沿用共用句子。')
        # 句子編輯欄：執行 tk.Text 的操作
        editor=tk.Text(panel.body,height=9,wrap='char',bg=COLORS['task'],fg=COLORS['text'],
                       insertbackground=COLORS['text'],font=self.ui_font(16),relief='flat',padx=10,pady=10)
        # 句子編輯欄：將元件加入版面
        editor.pack(fill='x',padx=8,pady=7)
        # 句子編輯欄：插入指定內容（'1.0'）
        editor.insert('1.0','\n'.join(current))
        # 確認並儲存面板內的輸入。
        def commit(restore=False):
            # 句子清單：逐項篩選並整理資料
            lines = [line.strip() for line in editor.get('1.0','end').splitlines() if line.strip()]
            # 當 any((len(line) > 100 for line in lines)) 成立時處理下列分支
            if any(len(line)>100 for line in lines):
                # panel.status：設定值（'每句最多 100 字，請分行顯示。'）
                panel.status.set('每句最多 100 字，請分行顯示。')
                # 到此結束這次呼叫
                return
            # 變更前的值：產生互不影響的完整複本
            old = deepcopy(self.settings)
            # 當 scope == 'shared' 成立時處理下列分支
            if scope == 'shared':
                # 使用者設定中的messages：句子清單
                self.settings['messages'] = lines
            # 當 lines 成立時處理下列分支
            elif restore:
                self.settings['state_messages'].pop(scope, None)
            else:
                self.settings['state_messages'][scope] = lines
            # 當 not self.save_settings() 成立時處理下列分支
            if not self.save_settings():
                # 使用者設定：變更前的值
                self.settings = old
                # 到此結束這次呼叫
                return
            # 目前播報內容的識別值：目前無值
            self.speech_key = None
            # 釋放媒體資源
            panel.close()
            # 顯示短暫通知並排程收起
            self.show_toast('句子已儲存')
        # 建立按鈕「儲存句子」
        panel.button('儲存句子',commit,True)
        if scope in DEFAULT_STATE_MESSAGES:
            panel.button('還原此狀態的內建五句',lambda:commit(restore=True))
        # 句子編輯欄：將鍵盤焦點移到元件
        editor.focus_set()

    # 開啟檔案選擇器。
    def media_pick(self):
        """開啟檔案視窗，依 ② 選的類型過濾副檔名；選好後立即套用並存檔。"""
        # 從 tkinter 引入 filedialog
        from tkinter import filedialog
        # 媒體類型：選取的媒體類型
        kind = self.media_kind
        # all_media：' '：串接字串
        all_media = ' '.join('*'+e for info in MEDIA_KINDS.values() for e in info['exts'])
        # filename：執行 filedialog.askopenfilename 的操作
        filename = filedialog.askopenfilename(parent=self, title='匯入'+MEDIA_SLOTS[self.media_part]['label'],
            filetypes=[('所有支援的素材', all_media)]+[(info['label'], ' '.join('*'+e for e in info['exts']))
                                                   for info in MEDIA_KINDS.values()])
        # 當 filename 成立時處理下列分支
        if filename:
            # 匯入素材並套用到目前欄位
            self.apply_media(self.media_part, filename, kind)

    # 匯入素材並套用到目前欄位。
    def apply_media(self, slot, filename, kind):
        """把素材寫入設定。副檔名和選的類型不符時，自動改成正確類型並提示。"""
        # detected：由副檔名辨認媒體類型
        detected = detect_media_kind(filename)
        # 當 detected is None 成立時處理下列分支
        if detected is None:
            # 顯示短暫通知並排程收起
            self.show_toast('不支援這個副檔名，請選照片 / 影片 / GIF 檔')
            # 到此結束這次呼叫
            return
        # 來源檔案：Path(filename)：取得絕對路徑
        source = Path(filename).resolve()
        # 嘗試執行此區段，交由下方對應的例外處理復原
        try:
            # 目標檔案：self.library：複製素材到本機圖庫
            target = self.library.import_file(slot, source)
        # 處理此處列出的例外情況
        except OSError as exc:
            # 顯示短暫通知並排程收起
            self.show_toast(f'無法匯入：{exc}')
            # 到此結束這次呼叫
            return
        # 重新列出目前分類的素材
        self.refresh_library()
        # 儲存已選素材並更新預覽
        self.select_media(slot, target, detected)

    # 儲存已選素材並更新預覽。
    def select_media(self, slot, path, kind):
        # 欄位設定：MEDIA_SLOTS中的slot
        info = MEDIA_SLOTS[slot]
        # 變更前的值：取得指定欄位的素材路徑與類型
        old = self.slot_media(slot)
        # 使用者設定中的info['path_key']：執行 path.relative_to(APP_DIR).as_posix 的操作
        self.settings[info['path_key']] = path.relative_to(APP_DIR).as_posix()
        # 使用者設定中的info['type_key']：媒體類型
        self.settings[info['type_key']] = kind
        # 當 not self.save_settings() 成立時處理下列分支
        if not self.save_settings():
            # 使用者設定中的info['path_key']、使用者設定中的info['type_key']：變更前的值
            self.settings[info['path_key']], self.settings[info['type_key']] = old
            # 到此結束這次呼叫
            return
        # 選取的媒體類型：媒體類型
        self.media_kind = kind
        # 關閉來源並清理畫格快取
        self.release_sources()
        # 當 path in self.library_items 成立時處理下列分支
        if path in self.library_items:
            # 圖庫頁碼：依 self.library_items.index(path) // 4 計算
            self.library_page = self.library_items.index(path)//4
        # 媒體來源：載入或重用媒體來源
        src = self.get_source(path, kind)
        # 顯示短暫通知並排程收起
        self.show_toast('已收藏，預覽失敗：'+src.error if src.error else info['label']+'已套用')

    # 將舊版外部素材收進可攜圖庫。
    def migrate_media(self):
        # changed：停用
        changed = False
        # 逐一取出素材欄位、欄位設定，來源為 MEDIA_SLOTS.items()
        for slot, info in MEDIA_SLOTS.items():
            # 檔案路徑：解析可讀的素材路徑
            path = self.resolve_image_path(self.settings[info['path_key']])
            # 當 not path or path.is_relative_to(self.library.root) or (not detect_med… 成立時處理下列分支
            if not path or path.is_relative_to(self.library.root) or not detect_media_kind(path):
                # 跳過此項，繼續下一筆
                continue
            # 嘗試執行此區段，交由下方對應的例外處理復原
            try:
                # stored：self.library：複製素材到本機圖庫
                stored = self.library.import_file(slot, path)
            # 處理此處列出的例外情況
            except OSError:
                # 跳過此項，繼續下一筆
                continue
            # 使用者設定中的info['path_key']：執行 stored.relative_to(APP_DIR).as_posix 的操作
            self.settings[info['path_key']] = stored.relative_to(APP_DIR).as_posix()
            # 使用者設定中的info['type_key']：由副檔名辨認媒體類型
            self.settings[info['type_key']] = detect_media_kind(path)
            # changed：啟用
            changed = True
        # 當 changed 成立時處理下列分支
        if changed:
            # 儲存設定並記錄異動
            self.save_settings()

    # 還原指定素材欄位。
    def reset_media(self, slot):
        """還原某一部分為預設（清空路徑、類型回到照片）。"""
        # 欄位設定：MEDIA_SLOTS中的slot
        info = MEDIA_SLOTS[slot]
        # 使用者設定中的info['path_key']：DEFAULT_SETTINGS中的info['path_key']
        self.settings[info['path_key']] = DEFAULT_SETTINGS[info['path_key']]
        # 使用者設定中的info['type_key']：DEFAULT_SETTINGS中的info['type_key']
        self.settings[info['type_key']] = DEFAULT_SETTINGS[info['type_key']]
        # 當 slot == self.media_part 成立時處理下列分支
        if slot == self.media_part:
            # 選取的媒體類型：使用者設定中的info['type_key']
            self.media_kind = self.settings[info['type_key']]
        # 關閉來源並清理畫格快取
        self.release_sources()
        # 回傳儲存設定並記錄異動
        return self.save_settings()

    # 繪製導覽圖示。
    def nav_icon(self, name, cx, cy, color):
        """Five matching 24-unit outline icons, drawn without a symbol font."""
        # 縮放倍率：self.geometry_scale()中的2
        scale = self.geometry_scale()[2]
        # 繪製圖示的線條。
        def line(*coords):
            # points：空清單
            points = []
            # 逐一取出水平座標、垂直座標，來源為 zip(coords[::2], coords[1::2])
            for x,y in zip(coords[::2],coords[1::2]):
                # points：加入一組資料（self.pos(cx + x, cy + y)）
                points.extend(self.pos(cx+x, cy+y))
            # self.canvas：繪製線段
            self.canvas.create_line(points, fill=color, width=max(1.4,2*scale),
                                    capstyle='round', joinstyle='round')
        # 繪製圖示的圓環。
        def ring(x,y,r):
            # self.canvas：繪製橢圓
            self.canvas.create_oval(*self.pos(cx+x-r,cy+y-r), *self.pos(cx+x+r,cy+y+r),
                                    outline=color,width=max(1.4,2*scale))
        # 當 name == '首頁' 成立時處理下列分支
        if name == '首頁':
            # 繪製圖示的線條
            line(-12,-1, 0,-11, 12,-1)
            # 繪製圖示的線條
            line(-9,-2, -9,10, -3,10, -3,3, 3,3, 3,10, 9,10, 9,-2)
        # 當 name == '任務' 成立時處理下列分支
        elif name == '任務':
            # 逐一取出垂直座標，來源為 (-7, 0, 7)
            for y in (-7,0,7):
                # 繪製圖示的線條
                line(-11,y,-9,y+2,-5,y-2)
                # 繪製圖示的線條
                line(-1,y,10,y)
        # 當 name == '記憶' 成立時處理下列分支
        elif name == '記憶':
            # 繪製圖示的線條
            line(-12,-5,0,-11,12,-5,0,1,-12,-5)
            # 繪製圖示的線條
            line(-11,0,0,6,11,0)
            # 繪製圖示的線條
            line(-11,5,0,11,11,5)
        # 當 name == '審核' 成立時處理下列分支
        elif name == '審核':
            # 繪製圖示的線條
            line(0,-11,10,-7,9,2,6,7,0,11,-6,7,-9,2,-10,-7,0,-11)
            # 繪製圖示的線條
            line(-4,0,-1,3,5,-3)
        else:
            # 逐一取出垂直座標、v，來源為 ((-7, 4), (0, -5), (7, 2))
            for y, v in ((-7,4),(0,-5),(7,2)):
                # 繪製圖示的線條
                line(-11,y,v-3,y)
                # 繪製圖示的圓環
                ring(v,y,2.6)
                # 繪製圖示的線條
                line(v+3,y,11,y)

    # 繪製工具列和選取狀態。
    def draw_navigation(self):
        # 疊放陰影和卡片底色
        self.card(384, 244, 463, 763+self.world_extension(), COLORS['panel'], radius=27)
        # 逐一取出索引、名稱，來源為 enumerate(PAGE_NAMES)
        for i, name in enumerate(PAGE_NAMES):
            # 垂直座標：依 254 + i * (100 + self.world_extension() / 4) 計算
            y = 254+i*(100+self.world_extension()/4)
            # 選取狀態：self.page == name
            active = self.page == name
            # 操作代號：依 'page:' + name 計算
            action = 'page:'+name
            # 當 active or self.hover == action 成立時處理下列分支
            if active or self.hover == action:
                # 填色：COLORS中的'highlight' if active else 'hover'
                fill = COLORS['highlight' if active else 'hover']
                # 繪製矩形或圓角底板
                self.rect(390, y, 457, y+92, fill, radius=20)
            # color：COLORS中的'accent' if active else 'muted'
            color = COLORS['accent' if active else 'muted']
            # 繪製導覽圖示
            self.nav_icon(name, 423.5, y+34, color)
            # 在指定位置顯示名稱
            self.txt(423.5, y+65, name, 12, color, bold=active, anchor='center')
            # 將點擊範圍連到 action
            self.hitbox((387,y,461,y+94), action)

    # 繪製頁尾與可選測試列。
    def draw_footer(self):
        # 來源檔案：依 self.settings['show_demo'] 選擇對應值
        source = '示範模式' if self.settings['show_demo'] else ('任務資料已載入' if REAL_TASK else '服務未連線')
        # 當 self.providers 成立時處理下列分支
        if self.providers:
            # 來源檔案：f'{len(self.providers)} 個 AI 已連接'
            source=f'{len(self.providers)} 個 AI 已連接'
        # footer_y：依 self.settings['show_dev_buttons'] 選擇對應值
        footer_y=813 if self.settings['show_dev_buttons'] else self.char_box()[3]+25
        # 在指定位置顯示'Memory Hub'
        tx, ty = self.pos(24, footer_y)
        self.canvas.create_text(tx,ty,text='M e m o r y  H u b',anchor='nw',
                                fill=COLORS['text'],font=('Segoe Print',max(8,round(8*self.geometry_scale()[2])),'bold italic'))
        # 在指定位置顯示source + '   ·   ' + APP_VERSION
        self.txt(455, footer_y, source+'   ·   v'+PRODUCT, 11, COLORS['muted'], anchor='ne')
        # 當 self.settings['show_dev_buttons'] 成立時處理下列分支
        if self.settings['show_dev_buttons']:
            # 繪製矩形或圓角底板
            self.rect(17, 848, 463, 893, COLORS['panel'], radius=22)
            # 逐一取出索引、索引鍵，來源為 enumerate(('idle', 'running', 'complete', 'approval…
            for i, key in enumerate(('idle','running','complete','approval','live')):
                # 水平座標：依 21 + 110 * i 計算
                x = 21+88*i
                # 選取狀態：self.mode == key
                active = (self.preview_state or 'live') == key
                # 操作代號：依 'mode:' + key 計算
                action = 'mode:'+key
                # 當 active or self.hover == action 成立時處理下列分支
                if active or self.hover == action:
                    # 繪製矩形或圓角底板
                    self.rect(x, 852, x+86, 889, COLORS['highlight' if active else 'hover'], radius=16)
                # 在指定位置顯示STATE_LABELS中的key
                self.txt(x+43, 870, '即時' if key=='live' else STATE_LABELS[key], 12, bold=active, anchor='center')
                # 將點擊範圍連到 action
                self.hitbox((x, 849, x+86, 892), action)

    # 由點擊位置尋找最上層動作。
    def action_at(self, px, py):
        """【v0.6 新增】把滑鼠像素座標換成邏輯座標，回傳該位置的按鈕 action。"""
        # 左邊界、上邊界、縮放倍率：計算畫布原點與等比縮放倍率
        left, top, scale = self.geometry_scale()
        # 水平座標、垂直座標：(px - left) / scale、(py - top) / scale
        x, y = (px-left)/scale, (py-top)/scale
        # 由後畫的區塊先接收點擊（後畫的按鈕蓋住前面的面板）
        # 逐一取出x1、y1、x2、y2、操作代號，來源為 reversed(self.click_areas)
        for x1, y1, x2, y2, action in reversed(self.click_areas):
            # 當 x1 <= x <= x2 and y1 <= y <= y2 成立時處理下列分支
            if x1 <= x <= x2 and y1 <= y <= y2:
                # 回傳操作代號
                return action
        # 回傳目前無值
        return None

    # 處理按下滑鼠時的動作。
    def on_click(self, event):
        # 當 self.sheet 成立時處理下列分支
        if self.sheet:
            # 釋放媒體資源
            self.sheet.close()
            # 到此結束這次呼叫
            return
        # 當 self.splash 成立時處理下列分支
        if self.splash:
            # 結束開場動畫
            self.end_splash()
            # 到此結束這次呼叫
            return
        # 操作代號：由點擊位置尋找最上層動作
        action = self.action_at(event.x, event.y)
        # 當 action == 'bubble_drag' 成立時處理下列分支
        if action == 'bubble_drag':
            # 對話框拖曳起點：水平座標、垂直座標、*self.bubble_anchor
            self.bubble_drag=(event.x,event.y,*self.bubble_anchor)
            # 到此結束這次呼叫
            return
        # 當 action == 'char_drag' 成立時處理下列分支
        if action == 'char_drag':
            # 【v0.7 新增】按在人物區空白處（不是欄位按鈕）＝開始拖曳人物
            # 人物拖曳起點：水平座標、垂直座標、使用者設定中的character_offset_x、使用者設定中的character_offset_y
            self.drag_start = (event.x, event.y, self.settings['character_offset_x'],
                               self.settings['character_offset_y'])
            # 到此結束這次呼叫
            return
        # 當 action 成立時處理下列分支
        if action:
            # 分派選單或按鈕的操作
            self.run_action(action)

    # 更新拖曳中的位置。
    def on_drag(self, event):
        """【v0.7 新增】拖曳中：滑鼠位移（像素）換算成邏輯座標後加到人物位移。"""
        # 當 self.bubble_drag 成立時處理下列分支
        if self.bubble_drag:
            # 拖曳起始橫座標、拖曳起始縱座標、水平比例、垂直比例：對話框拖曳起點
            sx,sy,px,py=self.bubble_drag
            # l、t、r、b：取得人物舞台邊界
            l,t,r,b=self.char_box()
            # 縮放倍率：self.geometry_scale()中的2
            scale=self.geometry_scale()[2]
            # 使用者設定中的各人物的對話框位置中的selected_key(self.settings)：建立清單
            self.settings['speech_positions'][selected_key(self.settings)]=[
                max(0,min(1,px+(event.x-sx)/((r-l)*scale))),max(0,min(1,py+(event.y-sy)/((b-t)*scale)))]
            # 重畫目前頁面
            self.draw()
            # 到此結束這次呼叫
            return
        # 當 self.drag_start is None 成立時處理下列分支
        if self.drag_start is None:
            # 到此結束這次呼叫
            return
        # 拖曳起始橫座標、拖曳起始縱座標、原水平位移、原垂直位移：人物拖曳起點
        sx, sy, ox, oy = self.drag_start
        # 縮放倍率：self.geometry_scale()中的2
        scale = self.geometry_scale()[2]
        # 水平位移、垂直位移：(event.x - sx) / scale、(event.y - sy) / scale
        dx, dy = (event.x - sx) / scale, (event.y - sy) / scale
        # 當 not self.dragging and abs(dx) + abs(dy) < 3 成立時處理下列分支
        if not self.dragging and abs(dx) + abs(dy) < 3:
            return   # 移動太小視為單純點擊，不算拖曳
        # 人物拖曳狀態：啟用
        self.dragging = True
        # lim：CHAR_OFFSET_LIMIT
        lim = CHAR_OFFSET_LIMIT
        # 使用者設定中的character_offset_x：四捨五入
        self.settings['character_offset_x'] = round(max(-lim, min(lim, ox + dx)), 1)
        # 使用者設定中的character_offset_y：四捨五入
        self.settings['character_offset_y'] = round(max(-lim, min(lim, oy + dy)), 1)
        # 重畫目前頁面
        self.draw()

    # 記錄放開滑鼠時的最終位置。
    def on_release(self, event):
        """【v0.7 新增】放開滑鼠：結束拖曳並存檔（拖曳中不寫檔，避免一直寫硬碟）。"""
        # 當 self.bubble_drag 成立時處理下列分支
        if self.bubble_drag:
            # 對話框拖曳起點：目前無值
            self.bubble_drag=None
            # 儲存設定並記錄異動
            self.save_settings()
            # 到此結束這次呼叫
            return
        # 當 self.dragging 成立時處理下列分支
        if self.dragging:
            # 人物拖曳狀態：停用
            self.dragging = False
            # 儲存設定並記錄異動
            self.save_settings()
            self.draw()   # 用高品質縮放重畫一次
        # 人物拖曳起點：目前無值
        self.drag_start = None

    # 更新游標與懸停樣式。
    def on_motion(self, event):
        """【v0.6 新增】滑鼠移動：在按鈕上顯示手指游標，並重畫 hover 效果。"""
        # 操作代號：由點擊位置尋找最上層動作
        action = self.action_at(event.x, event.y)
        # 【v0.7 修改】人物區顯示「移動」游標，按鈕顯示手指游標
        # 游標樣式：依 action in ('char_drag', 'bubble_drag') 選擇對應值
        cursor = 'fleur' if action in ('char_drag','bubble_drag') else ('hand2' if action else '')
        # self.canvas：設定元件屬性
        self.canvas.configure(cursor=cursor)
        # 當 action != self.hover 成立時處理下列分支
        if action != self.hover:
            # 游標下的動作：操作代號
            self.hover = action
            # 重畫目前頁面
            self.draw()

    # 清除移出畫布後的懸停狀態。
    def on_leave(self, event):
        # 當 self.hover is not None 成立時處理下列分支
        if self.hover is not None:
            # 游標下的動作：目前無值
            self.hover = None
            # 重畫目前頁面
            self.draw()

    # 分派選單或按鈕的操作。
    def run_action(self, action):
        if action=='open_review':
            from review_panel import open_review
            return open_review(self.master)
        if action=='retry_memory':
            return self.retry_memory()
        # 當 action.startswith('page:') 成立時處理下列分支
        if action.startswith('page:'):
            # 目前頁面：action.split(':', 1)中的1
            self.page = action.split(':', 1)[1]
            # 當 self.page == '設定' 成立時處理下列分支
            if self.page == '設定':
                # 重新列出目前分類的素材
                self.refresh_library()
        # 當 action == 'character_menu' 成立時處理下列分支
        elif action == 'character_menu':
            # 展開人物快捷選單
            character_menu(self)
        # 當 action == 'gallery_tools' 成立時處理下列分支
        elif action == 'gallery_tools':
            # 開啟圖庫工具
            gallery_tools(self)
        # 當 action == 'install_phone' 成立時處理下列分支
        elif action == 'install_phone':
            # 執行 self.device.install_sheet 的操作
            self.device.install_sheet()
        # 當 action in ('memory_prev', 'memory_next') 成立時處理下列分支
        elif action in ('memory_prev','memory_next'):
            # 記憶頁碼：取最大值
            self.memory_page=max(0,self.memory_page+(1 if action=='memory_next' else -1))
        # 當 action.startswith('memory_detail:') 成立時處理下列分支
        elif action.startswith('memory_detail:'):
            # 項目索引：轉成整數
            idx=int(action.split(':')[1])
            # rows：journal：列出保存的紀錄
            rows=journal.entries(5,self.memory_page*5)
            # 當 idx < len(rows) 成立時處理下列分支
            if idx < len(rows):
                # 這筆紀錄：rows中的idx；浮動面板：呼叫 Sheet 取得結果
                row=rows[idx]; panel=Sheet(self,row['kind']+'紀錄',COLORS)
                # 執行 panel.text 的操作；執行 panel.text 的操作
                panel.text(row['title'],True);panel.text(row['detail'])
                # 執行 panel.text 的操作
                panel.text(datetime.fromtimestamp(row['stamp']).strftime('%Y/%m/%d %H:%M:%S'))
        # 當 action.startswith('confirm_room:') 成立時處理下列分支
        elif action.startswith('confirm_room:'):
            # ident：action.partition(':')中的2
            ident=action.partition(':')[2]
            # 聊天室：呼叫 next 取得結果
            room=next((r for r in self.rooms if r['id']==ident),None)
            # 當 room 成立時處理下列分支
            if room and not room.get('task_id'):
                # 浮動面板：呼叫 Sheet 取得結果
                panel=Sheet(self,'確認任務結果',COLORS)
                # 執行 panel.text 的操作
                panel.text(room['title'],True)
                # 顯示「請確認已看過本次結果。記憶會註明由你確認完成。」
                panel.text('請確認已看過本次結果。記憶會註明由你確認完成。')
                # 寫入使用者確認完成的任務。
                def confirm():
                    # journal：記錄真實任務狀態
                    if not journal.check():
                        panel.status.set(journal.problem)
                        return
                    journal.task(room['provider'],room.get('thread',room['id']),'complete',room['title'],True)
                    # 釋放媒體資源；顯示短暫通知並排程收起
                    panel.close(); self.show_toast('已記入任務完成紀錄')
                # 建立按鈕「確認完成並記入記憶」
                panel.button('確認完成並記入記憶',confirm,True)
        # 當 action == 'phone_sheet' 成立時處理下列分支
        elif action == 'phone_sheet':
            # 執行 self.device.phone_sheet 的操作
            self.device.phone_sheet()
        # 當 action == 'weather_sheet' 成立時處理下列分支
        elif action == 'weather_sheet':
            # 執行 self.device.weather_sheet 的操作
            self.device.weather_sheet()
        # 當 action == 'setup_ai' 成立時處理下列分支
        elif action == 'setup_ai':
            # 開啟 AI 連線導引
            show_setup(self)
        # 當 action.startswith('ai_tab:') 成立時處理下列分支
        elif action.startswith('ai_tab:'):
            # 目前 AI 分頁：action.split(':', 1)中的1
            self.task_provider=action.split(':',1)[1]
            # 聊天室頁碼：0
            self.room_page=0
        # 當 action in ('rooms_prev', 'rooms_next') 成立時處理下列分支
        elif action in ('rooms_prev','rooms_next'):
            # 聊天室頁碼：取最大值
            self.room_page=max(0,self.room_page+(1 if action=='rooms_next' else -1))
        # 當 action.startswith('mode:') 成立時處理下列分支
        elif action.startswith('mode:'):
            state = action.split(':',1)[1]
            if state in STATUS_LABELS or state=='live':
                # 顯示測試只控制立繪與台詞。即時任務進度及同步資料仍由原服務提供。
                self.preview_state = None if state=='live' else state
                self.speech_key = None
                self.page = '首頁'
                if state in DEMO_TASKS:
                    self.mode = state
                self.show_toast('已恢復即時人物' if state=='live' else '已切換人物預覽：'+STATUS_LABELS[state])
            return
        # 當 action == 'zoom_in' 成立時處理下列分支
        elif action == 'zoom_in':
            # 限制並更新人物倍率；到此結束這次呼叫
            self.adjust_zoom(0.1); return
        # 當 action == 'zoom_out' 成立時處理下列分支
        elif action == 'zoom_out':
            # 限制並更新人物倍率；到此結束這次呼叫
            self.adjust_zoom(-0.1); return
        # 當 action == 'zoom_reset' 成立時處理下列分支
        elif action == 'zoom_reset':
            # 將人物倍率還原為原始大小；到此結束這次呼叫
            self.reset_zoom(); return
        # 當 action == 'pos_reset' 成立時處理下列分支
        elif action == 'pos_reset':
            # 將人物移回中心；到此結束這次呼叫
            self.reset_position(); return     # 【v0.7 新增】人物位置回到置中
        # 當 action == 'toggle_demo' 成立時處理下列分支
        elif action == 'toggle_demo':
            # 使用者設定中的示範模式：not self.settings['show_demo']
            self.settings['show_demo'] = not self.settings['show_demo']
            # 儲存設定並記錄異動
            self.save_settings()
        # 當 action == 'toggle_dev' 成立時處理下列分支
        elif action == 'toggle_dev':
            # 使用者設定中的show_dev_buttons：not self.settings['show_dev_buttons']
            self.settings['show_dev_buttons'] = not self.settings['show_dev_buttons']
            if not self.settings['show_dev_buttons']:
                self.preview_state = None
            # 儲存設定並記錄異動
            self.save_settings()
            if self.settings['show_dev_buttons']:
                self.show_toast('測試按鈕已顯示於右欄底部')
        # 當 action == 'font_up' 成立時處理下列分支
        elif action == 'font_up':
            # 使用者設定中的font_scale：四捨五入
            self.settings['font_scale'] = round(min(1.4, self.settings['font_scale']+0.1), 1)
            # 儲存設定並記錄異動
            self.save_settings()
        # 當 action == 'font_down' 成立時處理下列分支
        elif action == 'font_down':
            # 使用者設定中的font_scale：四捨五入
            self.settings['font_scale'] = round(max(0.8, self.settings['font_scale']-0.1), 1)
            # 儲存設定並記錄異動
            self.save_settings()
        # ---- 【v0.6 新增】設定頁分頁、媒體素材、主題、暗化、還原 ----
        # 當 action.startswith('settings_tab:') 成立時處理下列分支
        elif action.startswith('settings_tab:'):
            # 目前設定頁籤：action.split(':', 1)中的1
            self.settings_tab = action.split(':', 1)[1]
            # 當 self.settings_tab == 'media' 成立時處理下列分支
            if self.settings_tab == 'media':
                # 重新列出目前分類的素材
                self.refresh_library()
        # 當 action.startswith('media_part:') 成立時處理下列分支
        elif action.startswith('media_part:'):
            # 目前圖庫分類：action.split(':', 1)中的1
            self.media_part = action.split(':', 1)[1]
            # 重新列出目前分類的素材
            self.refresh_library()
            # 切換部分時，② 自動跳到該部分目前使用的類型
            # 選取的媒體類型：使用者設定中的MEDIA_SLOTS[self.media_part]['type_key']
            self.media_kind = self.settings[MEDIA_SLOTS[self.media_part]['type_key']]
        # 當 action.startswith('media_kind:') 成立時處理下列分支
        elif action.startswith('media_kind:'):
            # 選取的媒體類型：action.split(':', 1)中的1
            self.media_kind = action.split(':', 1)[1]
        # 當 action == 'gallery_prev' 成立時處理下列分支
        elif action == 'gallery_prev':
            # 圖庫頁碼：取最大值
            self.library_page = max(0, self.library_page-1)
        # 當 action == 'gallery_next' 成立時處理下列分支
        elif action == 'gallery_next':
            # 依 1 調整圖庫頁碼
            self.library_page += 1
        # 當 action.startswith('use_media:') 成立時處理下列分支
        elif action.startswith('use_media:'):
            # 檔案路徑：收藏項目清單中的int(action.split(':')[1])
            path = self.library_items[int(action.split(':')[1])]
            # 當 path.is_file() 成立時處理下列分支
            if path.is_file():
                # 儲存已選素材並更新預覽
                self.select_media(self.media_part, path, detect_media_kind(path))
            else:
                # 重新列出目前分類的素材
                self.refresh_library()
                # 顯示短暫通知並排程收起
                self.show_toast('檔案已移動，請重新匯入')
        # 當 action.startswith('speech_scope:') 成立時處理下列分支
        elif action.startswith('speech_scope:'):
            # self.edit_scope：action.split(':')中的1
            self.edit_scope = action.split(':')[1]
        # 當 action == 'edit_speech' 成立時處理下列分支
        elif action == 'edit_speech':
            # 開啟句子編輯面板
            self.edit_speech()
        # 當 action == 'media_pick' 成立時處理下列分支
        elif action == 'media_pick':
            # 開啟檔案選擇器
            self.media_pick()
        # 當 action == 'media_reset_part' 成立時處理下列分支
        elif action == 'media_reset_part':
            # 當 not self.reset_media(self.media_part) 成立時處理下列分支
            if not self.reset_media(self.media_part):
                # 到此結束這次呼叫
                return
            # 顯示短暫通知並排程收起
            self.show_toast(f"{MEDIA_SLOTS[self.media_part]['label']}已還原預設")
        # 當 action == 'theme_next' 成立時處理下列分支
        elif action == 'theme_next':
            # names：呼叫 list 取得結果
            names = list(THEMES)
            # 索引：依 self.settings['theme'] in names 選擇對應值
            i = names.index(self.settings['theme']) if self.settings['theme'] in names else -1
            # 使用者設定中的配色主題：names中的(i + 1) % len(names)
            self.settings['theme'] = names[(i+1) % len(names)]
            # 套用主題配色
            self.apply_theme(self.settings['theme'])
            # 儲存設定並記錄異動
            self.save_settings()
        # 當 action in ('dim_up', 'dim_down') 成立時處理下列分支
        elif action in ('dim_up', 'dim_down'):
            # 調整步幅：依 action == 'dim_up' 選擇對應值
            step = 0.05 if action == 'dim_up' else -0.05
            # 使用者設定中的background_dim：四捨五入
            self.settings['background_dim'] = round(min(0.8, max(0.0, self.settings['background_dim']+step)), 2)
            # 已縮放圖片快取：清空
            self.image_cache.clear()
            # 儲存設定並記錄異動
            self.save_settings()
        # 當 action == 'reset_all_settings' 成立時處理下列分支
        elif action == 'reset_all_settings':
            # 顯示還原設定的確認面板
            self.reset_all_settings()
        # ---- 以下為 v0.5 原有 ----
        # 當 action.startswith('choose_') 成立時處理下列分支
        elif action.startswith('choose_'):
            # 依欄位開啟素材或字型選擇器
            self.select_asset(action)
        # 當 action == 'clear_images' 成立時處理下列分支
        elif action == 'clear_images':
            # 【v0.6 修改】清除三個部分的路徑，並把媒體類型一併還原
            # 逐一取出素材欄位，來源為 MEDIA_SLOTS
            for slot in MEDIA_SLOTS:
                # 當 not self.reset_media(slot) 成立時處理下列分支
                if not self.reset_media(slot):
                    # 到此結束這次呼叫
                    return
            # 顯示短暫通知並排程收起
            self.show_toast('所有自訂媒體已還原預設')
        # 重畫目前頁面
        self.draw()

    # 顯示還原設定的確認面板。
    def reset_all_settings(self):
        """【v0.6 新增】全部設定還原為 DEFAULT_SETTINGS（會先跳確認視窗）。"""
        # 浮動面板：呼叫 Sheet 取得結果
        panel=Sheet(self,'還原全部設定',COLORS)
        # 顯示「將外觀、素材選擇、浮動句子與天氣偏好還原為預設值。已收藏的媒體仍保存」
        panel.text('將外觀、素材選擇、浮動句子與天氣偏好還原為預設值。已收藏的媒體仍保存在圖庫。')
        # 執行使用者確認的還原操作。
        def reset():
            # 使用者設定：產生互不影響的完整複本
            self.settings=deepcopy(DEFAULT_SETTINGS)
            # 依 1 調整self.device.revision
            self.device.revision+=1
            # self.device.pending：停用
            self.device.pending=False
            # self.device.result：目前無值
            self.device.result=None
            # self.device.problem：''
            self.device.problem=''
            # 套用主題配色
            self.apply_theme(self.settings['theme'])
            # 選取的媒體類型：使用者設定中的MEDIA_SLOTS[self.media_part]['type_key']
            self.media_kind=self.settings[MEDIA_SLOTS[self.media_part]['type_key']]
            # 關閉來源並清理畫格快取
            self.release_sources()
            # 儲存設定並記錄異動
            self.save_settings()
            # 釋放媒體資源
            panel.close()
            # 顯示短暫通知並排程收起
            self.show_toast('已還原全部預設設定')
        # 建立按鈕「確認還原」
        panel.button('確認還原',reset,True)
        # 建立按鈕「保留目前設定」
        panel.button('保留目前設定',panel.close)

    # 依欄位開啟素材或字型選擇器。
    def select_asset(self, action):
        """設定頁選圖片與字型。Tkinter 桌面版使用作業系統原生對話框。
        【v0.6 修改】choose_character_bg / choose_system_bg
        改為切到「媒體素材」分頁並開啟檔案視窗，可接受照片 / 影片 / GIF。
        """
        # 當 action == 'choose_font' 成立時處理下列分支
        if action == 'choose_font':
            # 浮動面板：呼叫 Sheet 取得結果
            panel=Sheet(self,'修改字體',COLORS)
            # 顯示「輸入這台電腦已安裝的字型名稱。」
            panel.text('輸入這台電腦已安裝的字型名稱。')
            # 輸入欄：執行 panel.entry 的操作
            entry=panel.entry(self.settings['font_family'])
            # 確認並儲存面板內的輸入。
            def commit():
                # 名稱：entry.get()：去除前後空白
                name=entry.get().strip()
                # 當 name 成立時處理下列分支
                if name:
                    # 使用者設定中的font_family：名稱
                    self.settings['font_family']=name
                    # 儲存設定並記錄異動
                    self.save_settings()
                    # 釋放媒體資源
                    panel.close()
            # 建立按鈕「套用字體」
            panel.button('套用字體',commit,True)
            # 輸入欄：將鍵盤焦點移到元件
            entry.focus_set()
            # 到此結束這次呼叫
            return
        # mapping：建立對應表
        mapping = {
            'choose_character_bg': 'character_bg',
            'choose_system_bg': 'system_bg',
        }
        # 素材欄位：mapping：讀取對應欄位（action）
        slot = mapping.get(action)
        # 當 slot is None 成立時處理下列分支
        if slot is None:
            # 到此結束這次呼叫
            return
        # 目前頁面：'設定'
        self.page = '設定'
        # 目前設定頁籤：'media'
        self.settings_tab = 'media'
        # 目前圖庫分類：素材欄位
        self.media_part = slot
        # 重新列出目前分類的素材
        self.refresh_library()
        # 選取的媒體類型：使用者設定中的MEDIA_SLOTS[slot]['type_key']
        self.media_kind = self.settings[MEDIA_SLOTS[slot]['type_key']]
        # 開啟檔案選擇器
        self.media_pick()

    # 限制並更新人物倍率。
    def adjust_zoom(self, delta):
        # 使用者設定中的character_scale：四捨五入
        self.settings['character_scale'] = round(min(1.8, max(0.6,
                                               self.settings['character_scale']+delta)), 2)
        # 已縮放圖片快取：清空
        self.image_cache.clear()
        # 儲存設定並記錄異動
        self.save_settings()
        # 重畫目前頁面
        self.draw()

    # 將人物倍率還原為原始大小。
    def reset_zoom(self):
        # 使用者設定中的character_scale：1.0
        self.settings['character_scale'] = 1.0
        # 已縮放圖片快取：清空
        self.image_cache.clear()
        # 儲存設定並記錄異動
        self.save_settings()
        # 重畫目前頁面
        self.draw()

    # 將人物移回中心。
    def reset_position(self):
        """【v0.7 新增】人物拖曳位移歸零（回到預設置中位置）並存檔。"""
        # 使用者設定中的character_offset_x：0.0
        self.settings['character_offset_x'] = 0.0
        # 使用者設定中的character_offset_y：0.0
        self.settings['character_offset_y'] = 0.0
        # 儲存設定並記錄異動
        self.save_settings()
        # 顯示短暫通知並排程收起
        self.show_toast('人物位置已重設為置中')

    # 處理滾輪縮放。
    def on_wheel(self, event, direction=None):
        """滑鼠滾輪：只在首頁人物區生效，往上放大、往下縮小。
        【v0.6 修改】Linux 的 Button-4/5 也走這裡（direction 1＝往上、-1＝往下）。
        """
        # 左邊界、上邊界、s：計算畫布原點與等比縮放倍率
        left, top, s = self.geometry_scale()
        # 水平座標、垂直座標：(event.x - left) / s、(event.y - top) / s
        x, y = (event.x-left)/s, (event.y-top)/s
        # 當 direction is None 成立時處理下列分支
        if direction is None:
            # 尾端指向：依 event.delta > 0 選擇對應值
            direction = 1 if event.delta > 0 else -1
        # 當 not self.sheet and self.page == '首頁' and (17 <= x <= 373) and (244 <=… 成立時處理下列分支
        if not self.sheet and self.page == '首頁' and 17 <= x <= 373 and 244 <= y <= self.char_box()[3]:
            # 限制並更新人物倍率
            self.adjust_zoom(0.1 if direction > 0 else -0.1)

    # 顯示短暫通知並排程收起。
    def show_toast(self, message, ms=2800):
        """【v0.6 新增】畫面下方短暫顯示提示文字，ms 毫秒後自動消失。"""
        # 短暫提示文字：message
        self.toast = message
        # 當 self.toast_handle is not None 成立時處理下列分支
        if self.toast_handle is not None:
            # self：取消尚未執行的計時工作（self.toast_handle）
            self.after_cancel(self.toast_handle)
        # self.toast_handle：在 ms 毫秒後執行 self.clear_toast
        self.toast_handle = self.after(ms, self.clear_toast)
        # 重畫目前頁面
        self.draw()

    # 清除短暫通知。
    def clear_toast(self):
        # 短暫提示文字：''
        self.toast = ''
        # self.toast_handle：目前無值
        self.toast_handle = None
        # 重畫目前頁面
        self.draw()

    # 套用主題配色。
    def apply_theme(self, name):
        """【v0.6 新增】套用配色主題：就地更新 COLORS，所有繪圖函式立即生效。"""
        # COLORS：清空
        COLORS.clear()
        # COLORS：更新（THEMES.get(name, THEMES[DEFAULT_THEME])）
        COLORS.update(THEMES.get(name, THEMES[DEFAULT_THEME]))
        # 當 hasattr(self, 'image_cache') 成立時處理下列分支
        if hasattr(self, 'image_cache'):
            # 已縮放圖片快取：清空
            self.image_cache.clear()
        # 當 hasattr(self, 'canvas') 成立時處理下列分支
        if hasattr(self, 'canvas'):
            # self：設定元件屬性
            self.configure(bg=COLORS['outer'])

    # ========================================================
    # [09] 存檔：示範開關、縮放、字體、背景圖的設定永久保留
    # ========================================================
    # 讀取並校正使用者設定。
    def load_settings(self):
        """讀取 JSON 設定。
        【v0.6 修改】向下相容：舊設定檔缺少新欄位時用預設值；
        沒有媒體類型欄位時依檔案副檔名自動判斷；不合法的值一律退回預設。
        """
        # 使用者設定：產生互不影響的完整複本
        settings = deepcopy(DEFAULT_SETTINGS)
        # 檔案中的設定：空的對應表
        saved = {}
        # 嘗試執行此區段，交由下方對應的例外處理復原
        try:
            # 檔案中的設定：執行 json.loads 的操作
            saved = json.loads(SETTING_FILE.read_text(encoding='utf-8'))
            # 當 isinstance(saved, dict) 成立時處理下列分支
            if isinstance(saved, dict):
                # 使用者設定：更新（{k: v for k, v in saved.items() if k in D…）
                settings.update({k: v for k, v in saved.items() if k in DEFAULT_SETTINGS})
            else:
                # 檔案中的設定：空的對應表
                saved = {}
        # 處理此處列出的例外情況
        except (OSError, ValueError, TypeError):
            # 檔案中的設定：空的對應表
            saved = {}
        # 逐一取出field、low、high，來源為 [('font_scale', 0.8, 1.4), ('character_scale', 0.6,…
        for field, low, high in [('font_scale', 0.8, 1.4), ('character_scale', 0.6, 1.8),
                                 ('background_dim', 0.0, 0.8),
                                 # 【v0.7 新增】人物位移，不合法或超出範圍時修正
                                 ('character_offset_x', -CHAR_OFFSET_LIMIT, CHAR_OFFSET_LIMIT),
                                 ('character_offset_y', -CHAR_OFFSET_LIMIT, CHAR_OFFSET_LIMIT)]:
            # 嘗試執行此區段，交由下方對應的例外處理復原
            try:
                # 使用者設定中的field：取最大值
                settings[field] = max(low, min(high, float(settings[field])))
            # 處理此處列出的例外情況
            except (ValueError, TypeError):
                # 使用者設定中的field：DEFAULT_SETTINGS中的field
                settings[field] = DEFAULT_SETTINGS[field]
        # 逐一取出field，來源為 ('show_demo', 'show_dev_buttons')
        for field in ('show_demo', 'show_dev_buttons'):
            # 當 not isinstance(settings[field], bool) 成立時處理下列分支
            if not isinstance(settings[field], bool):
                # 使用者設定中的field：DEFAULT_SETTINGS中的field
                settings[field] = DEFAULT_SETTINGS[field]
        # 當 not isinstance(settings['font_family'], str) or not settings['font_fa… 成立時處理下列分支
        if not isinstance(settings['font_family'], str) or not settings['font_family'].strip():
            # 使用者設定中的font_family：DEFAULT_SETTINGS中的font_family
            settings['font_family'] = DEFAULT_SETTINGS['font_family']
        # 整理有效的非空白句子。
        def valid_lines(value):
            # 回傳逐項篩選並整理資料
            return [v.strip()[:100] for v in value if isinstance(v,str) and v.strip()]
        # 當 isinstance(settings['messages'], list) 成立時處理下列分支
        if isinstance(settings['messages'], list):
            # 使用者設定中的messages：整理有效的非空白句子
            settings['messages'] = valid_lines(settings['messages'])
        else:
            # 使用者設定中的messages：DEFAULT_SETTINGS中的messages中的:
            settings['messages'] = DEFAULT_SETTINGS['messages'][:]
        # overrides：使用者設定中的state_messages
        overrides = settings['state_messages']
        # 使用者設定中的state_messages：依 isinstance(overrides, dict) 選擇對應值
        settings['state_messages'] = ({k: valid_lines(v) for k,v in overrides.items()
                                       if k in STATE_LABELS and k != 'shared' and isinstance(v,list)}
                                      if isinstance(overrides,dict) else {})
        # 當 not isinstance(settings['theme'], str) or settings['theme'] not in TH… 成立時處理下列分支
        if not isinstance(settings['theme'],str) or settings['theme'] not in THEMES:
            # 使用者設定中的配色主題：DEFAULT_THEME
            settings['theme'] = DEFAULT_THEME
        # 從舊設定讀出原角色。衣櫃路徑僅用於識別，右欄使用預設素材。
        settings['companion_id'] = selected_key(saved or settings)
        # 當 not isinstance(settings.get('scene_id'), str) or settings['scene_id']… 成立時處理下列分支；使用者設定中的scene_id：'cafe'
        if not isinstance(settings.get('scene_id'),str) or settings['scene_id'] not in SCENES:settings['scene_id']='cafe'
        # 逐一取出索引鍵，來源為 ('speech_positions', 'character_names')
        for key in ('speech_positions','character_names'):
            # 當 not isinstance(settings.get(key), dict) 成立時處理下列分支；使用者設定中的key：空的對應表
            if not isinstance(settings.get(key),dict):settings[key]={}
        # 使用者設定中的各人物的對話框位置：逐項篩選並整理資料
        settings['speech_positions']={k:v for k,v in settings['speech_positions'].items() if isinstance(v,list) and len(v)==2 and all(isinstance(n,(float,int)) and 0<=n<=1 for n in v)}
        # 使用者設定中的人物自訂名稱：逐項篩選並整理資料
        settings['character_names']={k:v[:24] for k,v in settings['character_names'].items() if isinstance(v,str) and v.strip()}
        # 逐一取出欄位設定，來源為 MEDIA_SLOTS.values()
        for info in MEDIA_SLOTS.values():
            # 當 not isinstance(settings[info['path_key']], str) 成立時處理下列分支
            if not isinstance(settings[info['path_key']], str):
                # 使用者設定中的info['path_key']：''
                settings[info['path_key']] = ''
            # 媒體類型：使用者設定中的info['type_key']
            kind = settings[info['type_key']]
            # 當 info['type_key'] not in saved or not isinstance(kind, str) or kind no… 成立時處理下列分支
            if info['type_key'] not in saved or not isinstance(kind,str) or kind not in MEDIA_KINDS:
                # v0.5 舊設定檔沒有類型欄位 → 依副檔名判斷（例如 .gif 自動當 GIF 播放）
                # 使用者設定中的info['type_key']：detect_media_kind(settings[info['path_key']]) or 'image'
                settings[info['type_key']] = detect_media_kind(settings[info['path_key']]) or 'image'
        # 回傳使用者設定
        return settings

    # 儲存設定並記錄異動。
    def save_settings(self):
        # 嘗試執行此區段，交由下方對應的例外處理復原
        try:
            # 原子寫入 JSON 檔案
            save_json(SETTING_FILE, self.settings)
            # journal：記錄設定前後的差異
            journal.settings(self.saved_settings,self.settings)
            # 上次儲存的設定：產生互不影響的完整複本
            self.saved_settings=deepcopy(self.settings)
            # 回傳啟用
            return True
        # 處理此處列出的例外情況
        except OSError as exc:
            # messagebox：顯示錯誤視窗
            messagebox.showerror('設定未儲存', f'無法寫入設定檔。請將程式解壓縮至可寫入的資料夾。\n{exc}', parent=self)
            # 回傳停用
            return False

    # ========================================================
    # [03 補充] 未來接上 Windows AI 服務的入口（目前不連線）
    # ========================================================
    # 驗證並更新外部任務。
    def update_task_from_api(self, data):
        """例：收到 API 字典後寫入 REAL_TASK（正式整合時再加驗證）。
        data 預期含 title/status/task/progress/phase/activity。
        請注意：AI 回報「已完成」不等於人工或獨立驗收 PASS。
        """
        # 讓本函式更新模組共用的 REAL_TASK
        global REAL_TASK
        # 當 not isinstance(data, dict) 成立時處理下列分支
        if not isinstance(data, dict):
            # 拋出 TypeError('任務資料應是 dict') 說明輸入不符合要求
            raise TypeError('任務資料應是 dict')
        # required：{'title', 'status', 'task', 'progress', 'phase', 'activity'}
        required = {'title', 'status', 'task', 'progress', 'phase', 'activity'}
        # 當 not required.issubset(data) 成立時處理下列分支
        if not required.issubset(data):
            # 拋出 ValueError('任務資料欄位不足') 說明輸入不符合要求
            raise ValueError('任務資料欄位不足')
        # 任務狀態：data.get('state') or {'已完成': 'complete', '已回報完成': 'complete', '執行中': …
        state=data.get('state') or {'已完成':'complete','已回報完成':'complete','執行中':'running'}.get(data['status'],data['status'])
        # journal：記錄真實任務狀態
        journal.task(str(data.get('provider',data['title'])),data.get('task_id',data['task']),state,str(data['task']))
        # REAL_TASK：組合欄位
        REAL_TASK = dict(data,state=state)
        # self.external_task：組合欄位
        self.external_task=dict(REAL_TASK,observed=time.time())
        # 使用者設定中的示範模式：停用
        self.settings['show_demo'] = False
        # 重畫目前頁面
        self.draw()

    # 刷新時鐘。
    def tick_clock(self):
        # 重畫目前頁面
        self.draw()
        # 在 15000 毫秒後執行 self.tick_clock
        self.after(15000, self.tick_clock)

    # 推進介面動畫。
    def animate(self):
        # ★ 未來動畫狀態機：這裡可換成讀取角色影格清單。
        # 依 1 調整介面動畫計數
        self.frame_tick += 1
        # 當 self.page == '首頁' 成立時處理下列分支
        if self.page == '首頁':
            # 重畫目前頁面
            self.draw()
        # 在 250 毫秒後執行 self.animate
        self.after(250, self.animate)

    # 更新可動素材的播放畫格。
    def media_tick(self):
        """【v0.6 新增】約每 33ms 檢查一次會動的圖層（GIF / 影片），
        幀數有變才換圖，不重畫整頁，所以不會閃爍也比較省 CPU。
        """
        # 目前時間：time：讀取不受系統校時影響的計時器
        now = time.monotonic()
        # 逐一取出動畫圖層，來源為 self.live_layers
        for layer in self.live_layers:
            # 媒體來源：動畫圖層中的媒體來源
            src = layer['src']
            # 項目索引、影格：依經過時間取得目前影格
            idx, frame = src.frame_at(now)
            # 當 frame is None or idx == layer['idx'] 成立時處理下列分支
            if frame is None or idx == layer['idx']:
                # 跳過此項，繼續下一筆
                continue
            # 畫布圖片：取得已縮放的畫格
            photo = self.cached_frame(src, idx, frame, layer['params'])
            # 動畫圖層中的項目索引：項目索引
            layer['idx'] = idx
            layer['photo'] = photo          # 保留參考，避免圖片被回收而消失
            # 嘗試執行此區段，交由下方對應的例外處理復原
            try:
                # self.canvas：更新畫布物件屬性
                self.canvas.itemconfigure(layer['item'], image=photo)
            # 處理此處列出的例外情況
            except tk.TclError:
                # 此處無需額外處理
                pass
        # 在 MEDIA_TICK_MS 毫秒後執行 self.media_tick
        self.after(MEDIA_TICK_MS, self.media_tick)

    # 停止服務並關閉主視窗。
    def on_close(self):
        """【v0.6 新增】關閉視窗前釋放影片檔案，避免檔案被佔用。"""
        # 釋放媒體資源
        self.device.close()
        # 關閉來源並清理畫格快取
        self.release_sources()
        # self：銷毀主視窗
        self.destroy()


# ============================================================
# [10] 正式啟動入口：雙擊 .py 或使用 PowerShell 的 py 指令
# ============================================================
# 當 __name__ == '__main__' 成立時處理下列分支
