"""桌面人物的原畫影格。每一帧以腳底為座標基準。"""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, ImageSequence

from character_library import asset_folder

ASSETS = Path(__file__).resolve().parent / 'assets'
MOUTHS = {'arei': (69,36), 'xiaozi': (70,35), 'xiaolin': (68,32), 'ling': (70,36), 'xiaonai': (69,37), 'tuer': (71,32)}


@lru_cache(maxsize=48)
def artwork(code, filename):
    with Image.open(ASSETS.parent / asset_folder(code) / filename) as image:
        return tuple(frame.convert('RGBA') for frame in ImageSequence.Iterator(image))


@lru_cache(maxsize=360)
def actor_frame(code, pose, direction, number):
    rear = direction.startswith('back')
    if pose == 'walk':
        # 順序為腳掌落地、換重心、另一腳落地、再換重心。
        frames = artwork(code, 'walk-back.webp' if rear else 'walk.webp')
        image = frames[number % len(frames)]
    elif rear:
        image = artwork(code, 'back.png')[0]
    elif pose in ('turn', 'idle', 'talk'):
        image = artwork(code, 'idle.png')[0]
        if pose == 'talk' and number == 1:
            # 只改嘴部像素，頭、肩與腳都維持原姿勢。
            image = image.copy()
            x,y = MOUTHS[code]
            ImageDraw.Draw(image).line((x,y,x+1,y), fill='#5b3542')
    else:
        frames = artwork(code, pose+'.webp')
        image = frames[number % len(frames)]
    if pose == 'turn' and number:
        # 縮窄輪廓模擬轉過側面，腳底高度和場景站位保持一致。
        width = image.width - 12 * number
        pivot = Image.new('RGBA',image.size)
        pivot.paste(image.resize((width,image.height),Image.Resampling.NEAREST),((image.width-width)//2,0))
        image = pivot
    return ImageOps.mirror(image) if direction in ('left','back-left') else image
