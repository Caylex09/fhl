"""Validate assembled roster entries and write the JSON used by the site."""

import json
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent
RANKS = '天地玄黄'


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def image_extension(content):
    if content.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    if content.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    if content[:4] == b'RIFF' and content[8:12] == b'WEBP':
        return '.webp'
    raise ValueError('头像文件不是 PNG、JPEG 或 WebP')


def export_roster(records, out=DATA, root=DATA.parent, staged_images=None):
    """Export only after all roster and image inputs pass validation."""
    staged_images = staged_images or {}
    records = list(records)
    if not records or any(p.get('rank') not in set(RANKS) for p in records):
        raise ValueError('名录为空或包含无效品级')
    roster = sorted(records, key=lambda p: RANKS.index(p['rank']))
    seen = set()
    avatar_count = 0
    for i, p in enumerate(roster, 1):
        name = p['name']
        if not name or name != name.strip() or name in seen or any(c in name for c in '<>:/\\|?*"\0\n\r') or name in ('.','..'):
            raise ValueError(f'无效或重复姓名 {name!r}')
        if not p.get('source') or not p.get('origin'):
            raise ValueError(f'缺少资料来源 {name}')
        seen.add(name)
        p['index'] = i
        path = p.get('avatar')
        if not path:
            continue
        expected = (root / path).resolve()
        if not expected.is_relative_to((root / 'data/portraits').resolve()):
            raise ValueError(f'头像路径不在项目的头像目录内 {name}')
        actual = staged_images.get(path, expected)
        ext = image_extension(actual.read_bytes())
        if expected.suffix.lower() not in ({'.jpeg', '.jpg'} if ext == '.jpg' else {ext}):
            raise ValueError(f'头像内容与扩展名不一致 {name}')
        if not p.get('portraitSource') or not p.get('portraitKind'):
            raise ValueError(f'缺少头像来源 {name}')
        avatar_count += 1

    write_json(out/'people.json', roster)
    write_json(out/'official-people.json', [p for p in roster if p['origin'] == 'official'])
    return Counter(p['rank'] for p in roster), avatar_count


