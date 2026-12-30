"""List the roster by name and copy selected existing images into plain folders."""

import argparse
import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

from roster_exports import RANKS, image_extension

ROOT = Path(__file__).resolve().parents[1]
EXTRACTION = ROOT / 'data/extraction'
ASSET_NAME = re.compile(r'([a-z0-9]+)(?:_([a-z]))?(_complete)?')
PERSON_NAME = re.compile(r'[\u3400-\u9fff]+')
ICON_DIRS = {'gui/sprites/charactericon', 'allassetsininitial/gui/sprites/charactericon'}
STANDING_DIRS = {'gui/sprites/characterstandingimage', 'allassetsininitial/gui/sprites/characterstandingimage'}
ACTIVITY = {'zonghengbaiqi': 'baiqi', 'zonghenglijing': 'lijing', 'zonghengliuxiu': 'liuxiu'}
RELATED = {'simaguang_b', 'wanganshi_d', 'wanganshi_c', 'wanganshi_e'}


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def workspace_file(path, directory):
    path = path.resolve(strict=True)
    if not path.is_relative_to(directory) or not path.is_file():
        raise ValueError(f'文件不在预期的工作区目录内 {path}')
    return path


def find_images(manifests, by_slug):
    icons, standing = defaultdict(list), defaultdict(list)
    for path in manifests:
        for bundle in read_json(path)['results']:
            source = PurePosixPath(bundle['source'])
            parent = source.parent.as_posix()
            if bundle.get('status') != 'exported' or parent not in ICON_DIRS | STANDING_DIRS:
                continue
            stem = source.name.removesuffix('.bundle').removesuffix('.png').casefold()
            match = ASSET_NAME.fullmatch(stem)
            if not match:
                continue
            slug, variant, complete = match.groups()
            name = by_slug.get(ACTIVITY.get(stem, slug) if parent in ICON_DIRS else slug)
            if name is None:
                continue
            for sprite in bundle.get('images', []):
                if sprite.get('type') != 'Sprite' or sprite.get('name', '').casefold() != stem or not sprite.get('file'):
                    continue
                key = (variant or '', stem, path.as_posix(), sprite['file'])
                if parent in ICON_DIRS and not complete:
                    label = ('活动 Q 版' if stem in ACTIVITY else '关联图标' if stem in RELATED else
                             'Q 版' if variant == 'q' else '本地头像')
                    icons[name].append(((label != '本地头像', label != 'Q 版', stem != 'wanganshi_d', *key), sprite, label))
                elif parent in STANDING_DIRS and variant != 'q':
                    standing[name].append(((not bool(complete), *key), sprite, '立绘'))
    return icons, standing


def sprite_file(sprite):
    path = workspace_file(ROOT / sprite['file'], EXTRACTION)
    data = path.read_bytes()
    if image_extension(data) != '.png' or hashlib.sha256(data).hexdigest() != sprite['sha256']:
        raise ValueError(f'本地图片与清单不符 {path}')
    return path, '.png'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, action='append', help='可重复指定提取清单，默认使用 data/extraction 下的批次清单')
    parser.add_argument('--out', type=Path, required=True, help='工作区内的新目录')
    args = parser.parse_args()
    output = args.out.resolve()
    if output == ROOT or not output.is_relative_to(ROOT) or output.exists():
        parser.error('--out 必须是工作区内尚不存在的目录')

    roster = read_json(ROOT / 'data/people.json')
    names, slugs = set(), defaultdict(list)
    for row in roster:
        name = row['name']
        if not PERSON_NAME.fullmatch(name) or name in names or row['rank'] not in RANKS:
            raise ValueError(f'名录含无效或重复的姓名或品级 {name!r}')
        names.add(name)
        slug = row.get('resourceDir', '').partition('_')[2].casefold()
        if slug:
            slugs[slug].append(name)
    by_slug = {slug: found[0] for slug, found in slugs.items() if len(found) == 1}
    inputs = args.manifest or sorted(EXTRACTION.glob('batch-*/extraction-manifest.json'))
    manifests = [workspace_file(path, EXTRACTION) for path in inputs]
    icons, standing = find_images(manifests, by_slug)

    lines = ['# 名士名单', '', '黄品和其他品级一起收录。点击姓名旁的链接可查看图片。',
             '头像优先采用已有图鉴或官网图。Q 版、活动 Q 版和关联图标单独标记。每位名士最多列一张立绘。', '']
    copies = []
    counts = Counter()
    for rank in RANKS:
        people = [p for p in roster if p['rank'] == rank]
        lines.extend([f'## {rank}品（{len(people)} 位）', ''])
        for row in people:
            name = row['name']
            links = []
            if row.get('avatar'):
                source = workspace_file(ROOT / row['avatar'], ROOT / 'data/portraits')
                ext = image_extension(source.read_bytes())
                label = '头像'
            elif icons[name]:
                _, sprite, label = min(icons[name], key=lambda option: option[0])
                source, ext = sprite_file(sprite)
            else:
                source = None
            if source:
                folder = '头像' if label in {'头像', '本地头像'} else '备选图标'
                relative = f'{folder}/{name}{ext}'
                copies.append((source, relative))
                links.append(f'[{label}]({relative})')
                counts[folder] += 1
            if standing[name]:
                _, sprite, label = min(standing[name], key=lambda option: option[0])
                source, ext = sprite_file(sprite)
                relative = f'立绘/{name}{ext}'
                copies.append((source, relative))
                links.append(f'[{label}]({relative})')
                counts['立绘'] += 1
            if links:
                counts['有图名士'] += 1
            lines.append(f'- {name} · ' + ' · '.join(links or ['暂缺图片']))
        lines.append('')

    output.mkdir(parents=True)
    for directory in ('头像', '备选图标', '立绘'):
        (output / directory).mkdir()
    for source, relative in copies:
        shutil.copyfile(source, output / relative)
    (output / '名士名单.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'名士 {len(roster)} 位，有图 {counts["有图名士"]} 位，头像 {counts["头像"]} 张，备选图标 {counts["备选图标"]} 张，立绘 {counts["立绘"]} 张。')


if __name__ == '__main__':
    main()
