"""Preview and apply reviewed changes without replacing records missing from a source."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from roster_exports import DATA, RANKS, export_roster, image_extension, write_json

ROOT = DATA.parent
FILES = ('people.json', 'official-people.json', 'catalog.js')
BILI = 'https://www.bilibili.com/video/'
HISTORY = 'https://m.3839.com/gamehistorylog/107046.htm'
ORIGINS = {'official', 'wiki', 'archive', 'update'}


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def optional(path, fallback):
    return load(path) if path.is_file() else fallback


def public_url(url):
    u = urlsplit(url)
    if u.scheme != 'https' or not u.hostname or u.username or u.password:
        raise ValueError(f'请使用公开 HTTPS 来源 {url!r}')
    return url


def history_candidates(path):
    class Sections(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tag, self.version, self.sections = '', '', []
            self.buf = []

        def handle_starttag(self, tag, attrs):
            if tag in ('dt', 'dd'):
                self.tag, self.buf = tag, []
            elif tag == 'br' and self.tag:
                self.buf.append('\n')

        def handle_data(self, data):
            if self.tag:
                self.buf.append(data)

        def handle_endtag(self, tag):
            if tag == 'dt' and self.tag == tag:
                match = re.search(r'\b\d{4}-\d{2}-\d{2}\b', ''.join(self.buf))
                self.version = match[0] if match else ''
            if tag == 'dd' and self.tag == tag:
                self.sections.append((self.version, ''.join(self.buf)))
            if self.tag == tag:
                self.tag = ''

    parser = Sections()
    parser.feed(path.read_text(encoding='utf-8-sig', errors='replace'))
    heading = re.compile(r'全新\s*(?:([天地玄黄])品)?\s*名士\s*(?:[·•・：:]\s*([\u3400-\u9fff、]{2,18})(?=\s*(?:[】\n]|$))|[「【\[]([\u3400-\u9fff、]{2,18})[」】\]])')
    for version, section in parser.sections:
        for rank, left, right in heading.findall(section):
            for name in (left or right).split('、'):
                if 2 <= len(name) <= 8:
                    yield name, rank, version


def proposals(source, current, match_name, portrait_rows=()):
    result = {}
    def add(name, rank, url, kind, **metadata):
        if not name or not url:
            return
        name = match_name.get(name, name)
        if name in current and (not rank or rank == current[name]['rank']):
            return
        entry = result.setdefault(name, {'name': name, 'currentRank': current.get(name, {}).get('rank', ''), 'evidence': []})
        evidence = {'rank': rank, 'source': url, 'origin': kind, **metadata}
        if evidence not in entry['evidence']:
            entry['evidence'].append(evidence)

    for row in optional(source/'wiki-candidates.json', []):
        add(row['name'], row.get('rank',''), row['source'], 'wiki')
    for filename, bvid, ranked in [('bili-parts.json','BV1sS4y1o7rb',False), ('bili-ranks.json','BV1Ee4y1r7Am',True)]:
        for row in optional(source/filename, {}).get('data', []):
            title = row['part'].strip()
            if ranked:
                match = re.fullmatch(r'(?:限定联动|天卡降为)?([天地玄黄])卡\s*\d+[：:]?\s*([^\d：:、]+)', title)
                if not match:
                    continue
                rank, name = match.groups()
                name = re.split(r'[（(]', name, maxsplit=1)[0].strip()
            else:
                rank, name = '', re.split(r'\s+CV|\s+：|：CV', title, maxsplit=1, flags=re.I)[0].strip()
                if name == title:
                    continue
            add(name, rank, f'{BILI}{bvid}/?p={row["page"]}', 'archive')
    history = source/'3839-history.html'
    if history.is_file():
        for name, rank, version in history_candidates(history):
            add(name, rank, HISTORY, 'update', versionDate=version)
    for row in portrait_rows:
        if row.get('type')=='网易官网展示头像' and row.get('name') and row.get('rank') in set(RANKS):
            add(row['name'], row['rank'], row['source'], 'official', selector=row.get('selector',''))
    return list(result.values())


def build_preview(args):
    snapshot = args.snapshot.resolve()
    if not snapshot.is_dir() or not snapshot.is_relative_to(ROOT) or snapshot == ROOT:
        raise ValueError('请指定当前项目内已经存在的快照目录')
    roster = {p['name']:p for p in load(DATA/'people.json')}
    aliases = {alias:p['name'] for p in roster.values() for alias in p.get('aliases',[])}
    aliases.update({'鲁班/公输班':'公输班', '元宏/拓跋宏':'元宏'})
    portrait_dir = (args.portraits or (snapshot/'portraits')).resolve()
    images = optional(portrait_dir/'portrait-candidates.json', [])
    candidates = proposals(snapshot, roster, aliases, images)
    approved = optional(snapshot/'approved-people.json', [])
    if not isinstance(approved, list):
        raise ValueError('approved-people.json 应为记录数组')
    changes = []
    reviewed = set()
    for row in approved:
        name = row['name']
        if name in reviewed:
            raise ValueError(f'人工核对清单有重复姓名 {name}')
        reviewed.add(name)
        if name in aliases and aliases[name] != name:
            raise ValueError(f'请使用名录姓名 {aliases[name]}，而非 {name}')
        rank = row['rank']
        origin = row['origin']
        if rank not in set(RANKS) or origin not in ORIGINS:
            raise ValueError(f'品级或来源类型不正确 {name}')
        public_url(row['source'])
        for field in ('rankSource','artworkSource','visualSource'):
            if row.get(field):
                public_url(row[field])
        if row.get('releaseDate'):
            date.fromisoformat(row['releaseDate'])
        if 'aliases' in row and (not isinstance(row['aliases'], list) or not all(isinstance(a, str) and a for a in row['aliases'])):
            raise ValueError(f'别名必须是字符串数组 {name}')
        if 'resourceDir' in row and not re.fullmatch(r'[\w-]+', row['resourceDir']):
            raise ValueError(f'请填写角色目录名称 {name}')
        before = roster.get(name, {})
        allowed = ('name','rank','origin','source','releaseDate','rankSource','artworkSource','visualSource','aliases','resourceDir')
        after = {**before, **{k:row[k] for k in allowed if k in row}, 'isSpirit':rank=='黄'}
        roster[name] = after
        if before != after:
            changes.append({'name':name, 'oldRank':before.get('rank',''), 'newRank':rank, 'source':row['source']})

    accepted_paths = args.avatar or []
    downloaded = [r for r in images if r.get('path') and r.get('name') and r.get('status')=='downloaded']
    staged = {}
    avatar_changes = []
    for spec in accepted_paths:
        selected_name, assignment, key = spec.partition('=')
        if not assignment:
            key = selected_name
        matches = [r for r in downloaded if r['path']==key and (not assignment or r['name']==selected_name)]
        names = {aliases.get(r['name'], r['name']) for r in matches}
        if len(names) != 1:
            raise ValueError(f'无法唯一匹配头像 {spec}。请填写姓名=图片路径')
        row = matches[0]
        path = (portrait_dir / key).resolve()
        if not path.is_relative_to((portrait_dir/'images').resolve()):
            raise ValueError(f'图片路径超出快照图片目录 {key}')
        name = aliases.get(row['name'], row['name'])
        if name not in roster:
            raise ValueError(f'请先核对名录中的角色 {name}')
        if any(change['name']==name for change in avatar_changes):
            raise ValueError(f'同一角色只能选一张头像 {name}')
        url = public_url(row['url'])
        content = path.read_bytes()
        path_hash = hashlib.sha256(content).hexdigest()
        if row.get('sha256') and path_hash != row['sha256']:
            raise ValueError(f'图片内容与快照记录不一致 {spec}')
        ext = image_extension(content)
        dest = f'data/portraits/update-{path_hash[:24]}{ext}'
        staged[dest] = path
        roster[name].update(avatar=dest,portraitKind=row.get('portraitKind') or '公开展示头像',portraitSource=url)
        if row.get('source'):
            roster[name]['portraitPage'] = public_url(row['source'])
        avatar_changes.append({'name':name,'source':url,'path':dest})

    missing_avatars = [
        {k:r[k] for k in ('name','path','url','source') if k in r}
        for r in downloaded
        if (p := roster.get(aliases.get(r['name'],r['name']))) and not p.get('avatar')
    ]

    with TemporaryDirectory(prefix='.roster-', dir=DATA) as temporary:
        out = Path(temporary)
        ranks, image_count = export_roster(roster.values(), out=out, staged_images=staged)
        write_json(snapshot/'roster-diff.json', {'candidates':candidates, 'approvedChanges':changes, 'selectedAvatars':avatar_changes, 'newAvatarCandidates':missing_avatars})
        print(f'名录 {sum(ranks.values())} 位，头像 {image_count} 张，候选变动 {len(candidates)} 条')
        print(f'差异报告 {snapshot / "roster-diff.json"}')
        if args.apply:
            if not shutil.which('node'):
                raise ValueError('发布需要 Node.js，请先确认 node 命令可用')
            subprocess.run(['node', str(DATA/'build.mjs'), str(out/'people.json'), str(out/'catalog.js')], cwd=ROOT, check=True)
            for dest, from_path in staged.items():
                target = ROOT / dest
                if target.is_file() and target.read_bytes() != from_path.read_bytes():
                    raise ValueError(f'头像目标已存在但内容不同 {target}')
            for dest, from_path in staged.items():
                if not (ROOT/dest).exists():
                    shutil.copyfile(from_path, ROOT/dest)
            for name in FILES:
                if (out/name).is_file():
                    (out/name).replace(DATA/name)
            print('已更新项目名录和图鉴')
        else:
            print('预览完成，主名录和头像保持原样')


def main():
    parser = argparse.ArgumentParser(description='比较候选来源并按复核结果更新图鉴')
    parser.add_argument('--snapshot', type=Path, required=True, help='本轮资料快照目录')
    parser.add_argument('--portraits', type=Path, help='头像快照目录，默认 <快照>/portraits')
    parser.add_argument('--avatar', action='append', help='确认采用的头像路径，或姓名=路径，可重复')
    parser.add_argument('--apply', action='store_true', help='发布已核对的记录和选中的头像')
    try:
        build_preview(parser.parse_args())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as err:
        sys.exit(f'更新失败。{err}')


if __name__ == '__main__':
    main()
