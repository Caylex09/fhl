"""抓取公开名士资料，保存供核对的独立快照。"""

import argparse
from datetime import datetime, timezone
from http.client import HTTPException
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


WIKI_ROOT = 'https://wiki.biligame.com/wcfhl/'
PROJECT_ROOT = Path(__file__).resolve().parents[1]
WIKI_API = WIKI_ROOT + 'api.php'
BILI_API = 'https://api.bilibili.com/x/player/pagelist?bvid='
HISTORY_URL = 'https://m.3839.com/gamehistorylog/107046.htm'
OFFICIAL_URL = 'https://dream.163.com/'
MAX_BYTES = 16 * 1024 * 1024
WIKI_BATCH_SIZE = 25
FETCH_ERRORS = (OSError, ValueError, HTTPException)
NON_CHARACTER_TITLES = {'添加名士', '名士', '名士谱', '名士图鉴'}
RANK = re.compile(r'^[ \t]*\|[ \t]*(?:稀有度|品级)[ \t]*=[ \t]*([天地玄黄])(?:品)?[ \t]*\r?$', re.M)
NAME = re.compile(r'^[ \t]*\|[ \t]*名士名称[ \t]*=[ \t]*([^\r\n|{}\[\]<>]+?)[ \t]*\r?$', re.M)


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def write_bytes(out, filename, content):
    with (out / filename).open('xb') as file:
        file.write(content)


def write_json(out, filename, data):
    content = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    write_bytes(out, filename, content)


def download(url):
    request = Request(url, headers={
        'User-Agent': 'FHL-Public-Reference/1.0',
        'Accept': 'application/json, text/html;q=0.9, */*;q=0.1',
    })
    with urlopen(request, timeout=20) as response:
        content = response.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise ValueError('响应超出 16 MiB 上限')
        if not content:
            raise ValueError('网站返回了空内容')
        return content


def request_bytes(url, entry):
    request_log = {'url': url, 'fetchedAt': now(), 'status': 'error'}
    entry.setdefault('requests', []).append(request_log)
    try:
        content = download(url)
    except FETCH_ERRORS as error:
        request_log['error'] = str(error)
        raise
    request_log.update(status='ok', bytes=len(content))
    return content


def parse_json(content):
    result = json.loads(content.decode('utf-8-sig'))
    if not isinstance(result, dict):
        raise ValueError('接口响应不是 JSON 对象')
    return result


def wiki_request(out, entry, filename, parameters):
    url = WIKI_API + '?' + urlencode({'action': 'query', 'format': 'json', **parameters})
    content = request_bytes(url, entry)
    write_bytes(out, filename, content)
    entry['requests'][-1]['file'] = filename
    result = parse_json(content)
    if 'error' in result:
        raise ValueError(f'BWIKI 接口错误 {result["error"]}')
    query = result.get('query')
    if not isinstance(query, dict):
        raise ValueError('BWIKI 响应缺少查询结果')
    return result, query


def wiki_members(out, entry):
    parameters = {'list': 'categorymembers', 'cmtitle': 'Category:名士',
                  'cmnamespace': '0', 'cmlimit': '500'}
    seen_tokens = set()
    members = {}
    index = 0
    while True:
        index += 1
        result, query = wiki_request(out, entry, f'wiki-category-{index:03d}.json', parameters)
        rows = query.get('categorymembers')
        if not isinstance(rows, list):
            raise ValueError('BWIKI 响应缺少名士分类条目')
        for item in rows:
            if not isinstance(item, dict):
                continue
            name, page_id = item.get('title'), item.get('pageid')
            if (item.get('ns') == 0 and type(page_id) is int and page_id > 0
                    and isinstance(name, str) and name and name not in NON_CHARACTER_TITLES):
                members[page_id] = name
        continuation = result.get('continue')
        if continuation is None:
            old = result.get('query-continue', {})
            continuation = old.get('categorymembers') if isinstance(old, dict) else None
        if continuation is None:
            break
        token = continuation.get('cmcontinue') if isinstance(continuation, dict) else None
        if not isinstance(token, str) or not token or token in seen_tokens:
            raise ValueError('BWIKI 分类分页标记无效或重复')
        seen_tokens.add(token)
        parameters = {**parameters, **{key: continuation[key] for key in ('continue', 'cmcontinue') if key in continuation}}
    if not members:
        raise ValueError('BWIKI 名士分类未返回可用条目')
    return members


def page_wikitext(page):
    revisions = page.get('revisions')
    if not isinstance(revisions, list) or not revisions or not isinstance(revisions[0], dict):
        return ''
    rev = revisions[0]
    if isinstance(rev.get('*'), str):
        return rev['*']
    slots = rev.get('slots')
    main = slots.get('main') if isinstance(slots, dict) else None
    if isinstance(main, dict):
        text = main.get('*', main.get('content'))
        if isinstance(text, str):
            return text
    return ''


def page_candidate(title, wikitext):
    wikitext = re.sub(r'<!--.*?-->', '', wikitext, flags=re.S)
    names = {m.strip() for m in NAME.findall(wikitext) if m.strip()}
    ranks = set(RANK.findall(wikitext))
    has_character_template = bool(re.search(r'\{\{\s*名士\s*[0-9]*(?=[\s|}])', wikitext))
    rank = next(iter(ranks)) if len(ranks) == 1 and (names or has_character_template) else ''
    # Page title remains the key when title and template disagree. The raw page
    # stays in the snapshot so this difference can be checked before merging.
    return {
        'name': title,
        'rank': rank,
        'source': WIKI_ROOT + quote(title.replace(' ', '_'), safe=''),
    }


def fetch_wiki(out, entry):
    members = wiki_members(out, entry)
    ids = list(members)
    pages = {}
    for offset in range(0, len(ids), WIKI_BATCH_SIZE):
        batch = ids[offset:offset + WIKI_BATCH_SIZE]
        filename = f'wiki-pages-{offset // WIKI_BATCH_SIZE + 1:03d}.json'
        _, query = wiki_request(out, entry, filename, {
            'prop': 'revisions', 'rvprop': 'content',
            'pageids': '|'.join(map(str, batch)),
        })
        result = query.get('pages')
        if not isinstance(result, (dict, list)):
            raise ValueError('BWIKI 响应缺少名士页面')
        for page in result.values() if isinstance(result, dict) else result:
            if isinstance(page, dict) and isinstance(page.get('pageid'), int):
                pages[page['pageid']] = page_wikitext(page)
    candidates = [page_candidate(title, pages.get(page_id, '')) for page_id, title in members.items()]
    write_json(out, 'wiki-candidates.json', candidates)
    ranked = sum(bool(person['rank']) for person in candidates)
    unread = sum(not pages.get(page_id) for page_id in ids)
    warnings = [f'{len(candidates) - ranked} 位候选的品级待核对'] if ranked < len(candidates) else []
    if unread:
        warnings.append(f'{unread} 个角色页未返回可读取的版本文本')
    return {'file': 'wiki-candidates.json', 'count': len(candidates), 'rankedCount': ranked,
            'warnings': warnings}


def fetch_bili(out, entry, bvid, filename):
    content = request_bytes(BILI_API + bvid, entry)
    result = parse_json(content)
    if result.get('code') != 0:
        raise ValueError(f'B 站接口错误 {result.get("code")} {result.get("message", "")}')
    rows = result.get('data')
    if not isinstance(rows, list) or not rows:
        raise ValueError('B 站未返回分 P 列表')
    parts = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('B 站分 P 条目无效')
        page, part = row.get('page'), row.get('part')
        if type(page) is not int or page < 1 or page in seen or not isinstance(part, str) or not part.strip():
            raise ValueError('B 站分 P 缺少有效页码或标题')
        seen.add(page)
        parts.append({'page': page, 'part': part})
    write_json(out, filename, {'code': 0, 'data': parts})
    return {'file': filename, 'count': len(parts)}


def fetch_html(out, entry, url, filename, expected):
    content = request_bytes(url, entry)
    page = content.decode('utf-8-sig', errors='replace')
    if not all(marker in page for marker in expected):
        raise ValueError('页面内容与预期不符，可能需要检查来源地址或网络状态')
    write_bytes(out, filename, content)
    return {'file': filename}


def run_source(out, sources, name, job, *args):
    entry = {'startedAt': now(), 'status': 'error'}
    sources[name] = entry
    try:
        entry.update(job(out, entry, *args), status='ok')
    except FETCH_ERRORS as error:
        entry['error'] = str(error)
        print(f'{name} 抓取失败。{error}', file=sys.stderr)
    finally:
        entry['finishedAt'] = now()


def main(argv=None):
    parser = argparse.ArgumentParser(description='抓取 BWIKI、B 站及版本历史。只写入单独的快照目录。',
                                     usage='%(prog)s --out 目录 [--official-home]', add_help=False)
    options = parser.add_argument_group('选项')
    options.add_argument('-h', '--help', action='help', help='显示帮助并退出')
    options.add_argument('--out', required=True, type=Path, metavar='目录', help='新快照目录。可以是尚未创建的目录或空目录')
    options.add_argument('--official-home', action='store_true', help='同时保存网易游戏官网的原始首页 HTML，供后续查找公开头像')
    args = parser.parse_args(argv)
    out = args.out.resolve()
    if not out.is_relative_to(PROJECT_ROOT) or out == PROJECT_ROOT:
        parser.error('输出目录必须位于项目内')
    try:
        out.mkdir(parents=True, exist_ok=True)
        if not out.is_dir() or any(out.iterdir()):
            parser.error('输出目录必须为空。请为这次抓取指定一个新的目录。')
    except OSError as error:
        parser.error(f'无法使用输出目录。{error}')

    sources = {}
    report = {'startedAt': now(), 'sources': sources}
    run_source(out, sources, 'wiki', fetch_wiki)
    run_source(out, sources, 'bili-parts', fetch_bili, 'BV1sS4y1o7rb', 'bili-parts.json')
    run_source(out, sources, 'bili-ranks', fetch_bili, 'BV1Ee4y1r7Am', 'bili-ranks.json')
    run_source(out, sources, '3839-history', fetch_html,
               HISTORY_URL, '3839-history.html', ('忘川风华录', '历史日志'))
    if args.official_home:
        run_source(out, sources, 'official-home', fetch_html,
                   OFFICIAL_URL, 'official-site.html', ('忘川风华录', '网易'))
    else:
        sources['official-home'] = {'status': 'skipped', 'reason': '未指定 --official-home'}
    statuses = {source['status'] for source in sources.values()}
    report.update(finishedAt=now(), status=('partial' if 'ok' in statuses else 'error') if 'error' in statuses else 'ok')
    write_json(out, 'fetch-report.json', report)
    print(f'抓取报告已保存到 {out / "fetch-report.json"}')
    return int('error' in statuses)


if __name__ == '__main__':
    sys.exit(main())
