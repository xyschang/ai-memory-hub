"""六位預設角色的穩定識別及素材位置。"""
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
BASE_CHARACTERS = {'xiaozi':'小紫','arei':'阿澪','xiaolin':'小凜','ling':'零','xiaonai':'小奈','tuer':'兔兒'}
CHARACTERS = BASE_CHARACTERS


def preset_character(code, fallback=None):
    """辨識舊版服裝人物 ID，沿用同一位基礎角色的預設外觀。"""
    if isinstance(code, str):
        base, sep, variant = code.partition('-')
        if base in BASE_CHARACTERS and (not sep or len(variant)==2 and variant.isascii() and variant.isdigit()):
            return base
    return fallback


def asset_folder(code):
    return PurePosixPath('assets', code)
