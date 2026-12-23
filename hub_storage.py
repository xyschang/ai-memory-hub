"""Portable media collection. Original names are retained under content hashes."""
import hashlib
import json
import os
import tempfile
from pathlib import Path


DEFAULT_MESSAGES = ['今天想從哪件事開始？', '記得留一點時間休息。', '有新的想法嗎？', '一步一步來就好。', '準備好了，隨時開始。']
DEFAULT_STATE_MESSAGES = json.loads(Path(__file__).with_name('mobile').joinpath('messages.json').read_text(encoding='utf-8'))


def messages_for_state(settings, state):
    """既有自訂句優先，未設定的狀態載入內建五句。空清單沿用共用句。"""
    shared = settings.get('messages', DEFAULT_MESSAGES)
    if not isinstance(shared, list):
        shared = DEFAULT_MESSAGES
    overrides = settings.get('state_messages')
    if isinstance(overrides, dict) and state in overrides and isinstance(overrides[state], list):
        return overrides[state] or shared
    return DEFAULT_STATE_MESSAGES.get(state, shared)


def bubble_text(lines, notice, elapsed):
    """即時播報與狀態句各顯示十秒，狀態句逐句循環。"""
    sentence = lines[int(elapsed//20) % len(lines)] if lines else ''
    if elapsed % 20 < 10:
        return notice or sentence
    return (sentence or notice) if notice else ''


def save_json(path, data):
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         delete=False) as stream:
            tmp = Path(stream.name)
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(path)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)


class MediaLibrary:
    def __init__(self, root):
        self.root = root

    def entries(self, slot):
        return sorted((p for p in (self.root / slot).glob('*/*') if p.is_file()),
                      key=lambda p: (p.name.casefold(), p.parent.name))

    def import_file(self, slot, source):
        folder = self.root / slot
        folder.mkdir(parents=True, exist_ok=True)
        tmp = None
        try:
            digest = hashlib.sha256()
            with source.open('rb') as src, tempfile.NamedTemporaryFile(dir=folder, delete=False) as dest:
                tmp = Path(dest.name)
                for chunk in iter(lambda: src.read(1024 * 1024), b''):
                    digest.update(chunk)
                    dest.write(chunk)
            # The format extension also determines the correct decoder.
            group = folder / (digest.hexdigest()[:32] + source.suffix.lower())
            group.mkdir(exist_ok=True)
            existing = next((p for p in sorted(group.iterdir()) if p.is_file()), None)
            if existing:
                return existing
            target = group / source.name
            tmp.replace(target)
            return target
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)
