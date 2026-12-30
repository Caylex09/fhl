"""查找并可选下载公开名士头像。仅写入新的工作区快照。"""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.error import URLError, HTTPError
from urllib.parse import quote, urlencode, urljoin, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request


DATA = Path(__file__).resolve().parent
HOME = 'https://dream.163.com/'
CDN = 'https://dream.res.netease.com/pc/zt/20220909161108/'
WIKI = 'https://wiki.biligame.com/wcfhl/'
OFFICIAL_HOST = frozenset({'dream.163.com', 'dream.res.netease.com'})
WIKI_HOST = frozenset({'wiki.biligame.com'})
IMAGE_HOST = frozenset({
    'dream.res.netease.com', 'patchwiki.biligame.com', 'wiki.biligame.com',
    'i0.hdslb.com', 'i1.hdslb.com', 'i2.hdslb.com', 'dream.fp.ps.netease.com',
})
LIMIT = 8 * 1024 * 1024
SELECTOR_NAMES = {
    'chuzhuangwang': '楚庄王', 'cr': '柴荣', 'ds': '邓绥', 'jifa': '姬发', 'lby': '刘病已',
    'liuzongyuan': '柳宗元', 'lyx': '刘禹锡', 'songci': '宋慈', 'sunquan': '孙权', 'suqin': '苏秦',
    'sy': '商鞅', 'wce': '吴承恩', 'xiean': '谢安', 'xuantaihou': '宣太后', 'yf': '岳飞',
    'yh': '元宏', 'zgl': '诸葛亮', 'zhangyi': '张仪', 'zzr': '张择端',
}
RANKS = frozenset('天地玄黄')


def require_url(url, hosts):
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or parsed.hostname not in hosts or parsed.username
            or parsed.password or parsed.port not in (443, None)):
        raise ValueError(f'不支持的公开 HTTPS 地址 {url}')
    return url


class RestrictedRedirect(HTTPRedirectHandler):
    def __init__(self, hosts):
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require_url(newurl, self.hosts)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, hosts, timeout, accept='*/*'):
    require_url(url, hosts)
    opener = build_opener(RestrictedRedirect(hosts))
    request = Request(url, headers={'User-Agent': 'FHL-Public-Archive/1.0', 'Accept': accept})
    with opener.open(request, timeout=timeout) as response:
        raw = response.read(LIMIT + 1)
        if response.status != 200 or len(raw) > LIMIT:
            raise ValueError('响应不是 HTTP 200，或超过 8 MiB')
        return raw, response.headers.get_content_type()


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save_json(path, value):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write('\n')


def write_bytes(path, value):
    with path.open('xb') as stream:
        stream.write(value)


def names_from_file(path):
    data = load_json(path)
    if isinstance(data, dict):
        data = data.get('people', data.get('candidates'))
    if not isinstance(data, list):
        raise ValueError('名录应为字符串数组，或包含 name 字段的记录数组')
    names = {x.get('name') if isinstance(x, dict) else x for x in data
             if isinstance(x, (str, dict))}
    filtered = {x.strip() for x in names if isinstance(x, str) and x.strip()}
    if not filtered or any(len(x) > 40 or re.search(r'[|\x00-\x1f]', x) for x in filtered):
        raise ValueError('名单为空或包含不合法姓名')
    return sorted(filtered)


def record(name, url, kind, status, source, **fields):
    return {'name': name, 'url': url, 'type': kind, 'status': status, 'path': '',
            'source': source, 'portraitKind': kind, **fields}


def wiki_records(names, payload):
    pages = payload.get('query', {}).get('pages')
    if 'error' in payload or not isinstance(pages, dict) or not pages:
        raise ValueError(f'BWiki 图片 API 未返回文件页 {payload.get("error", "")}')
    normalized = {row['from']: row['to'] for row in payload['query'].get('normalized', [])}
    by_title = {row['title'].casefold().removeprefix('文件:').removeprefix('file:'): row
                for row in pages.values()}
    result = []
    for name in names:
        request = f'File:{name}头像.png'
        title = normalized.get(request, request)
        key = title.casefold().removeprefix('文件:').removeprefix('file:')
        info = next(iter(by_title.get(key, {}).get('imageinfo', [])), {})
        url = info.get('url', '')
        result.append(record(name, url, 'BWiki 图鉴头像', 'available' if url else 'missing',
                             urljoin(WIKI, quote(title)), width=info.get('width'), height=info.get('height')))
    return result


def collect_wiki(names, output, timeout, records, failures):
    for start in range(0, len(names), 25):
        names_batch = names[start:start + 25]
        params = {'action': 'query', 'prop': 'imageinfo', 'iiprop': 'url|size|mime', 'iilimit': 1,
                  'format': 'json', 'titles': '|'.join(f'File:{n}头像.png' for n in names_batch)}
        url = WIKI + 'api.php?' + urlencode(params)
        try:
            raw, _ = fetch(url, WIKI_HOST, timeout, 'application/json')
            write_bytes(output / f'wiki-imageinfo-{start // 25 + 1:02}.json', raw)
            records.extend(wiki_records(names_batch, json.loads(raw)))
        except (OSError, ValueError, KeyError, TypeError) as error:
            failures.append({'source': 'BWiki', 'url': url, 'error': str(error)})
            records.extend(record(n, '', 'BWiki 图鉴头像', 'error', WIKI + quote(n), error=str(error))
                           for n in names_batch)


class ScriptTags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []

    def handle_starttag(self, tag, attrs):
        src = dict(attrs).get('src')
        if tag == 'script' and src:
            self.sources.append(urljoin(HOME, src))


def discover_official_js(home_bytes, output, timeout):
    parser = ScriptTags()
    parser.feed(home_bytes.decode('utf-8-sig'))
    boot_url = next((url for url in reversed(parser.sources)
                     if urlsplit(url).hostname == 'dream.res.netease.com'
                     and re.search(r'/js/boot_[a-z\d]+\.js$', urlsplit(url).path, re.I)), '')
    if not boot_url:
        raise ValueError('官网页面中未找到 boot 脚本。可用 --official-js-url 指定最新公开脚本')
    raw, _ = fetch(boot_url, OFFICIAL_HOST, timeout)
    write_bytes(output / 'official-boot.js', raw)
    source = raw.decode('utf-8-sig')
    selector = re.search(r'\{(\d+):["\']home["\']\}', source)
    chunk_table = re.search(r'\+\{([^{}]+)\}\[\w+\]\+["\']\.js["\']', source)
    hashes = dict(re.findall(r'(\d+):["\']([a-z\d]+)["\']', chunk_table[1], re.I)) if chunk_table else {}
    home_hash = hashes.get(selector[1]) if selector else None
    if not home_hash:
        raise ValueError('官网脚本格式已变化。可用 --official-js-url 指定最新公开脚本')
    return urljoin(boot_url, f'home_{home_hash}.js')


def official_records(script, js_url, names):
    # 只处理网页头像切换器的 png，排除同一个脚本中的立绘、音频和通用控件。
    asset_base = urljoin(js_url, '../')
    selectors = {}
    for obj in re.findall(r'\{((?:"\./[a-zA-Z0-9_/-]+\.png":"[\w+/=-]+",?){2,})\}', script):
        entries = dict(re.findall(r'"\./([^"/]+)\.png":"([\w+/=-]+)"', obj))
        if {'ava-link', 'ava-link-active'} <= entries.keys():
            selectors = {k: v for k, v in entries.items() if not k.startswith('ava-link')}
            break
    if not selectors:
        raise ValueError('官网脚本中未找到头像切换器。需要检查新版网页')
    exported = {}
    for m in re.finditer(r'(?:^|[,\{])\s*(?:"([\w+/=-]+)"|([\w$]+))\s*:'
                         r'\s*function\([^)]*\)\{\w+\.exports=\w+\.p\+"(img/[\w-]+\.png)"', script):
        exported[m[1] or m[2]] = m[3]
    entries = dict(SELECTOR_NAMES)
    ranks = {}
    for m in re.finditer(r'\bname:"([^"\n]+)",img:[^\{]{0,400}?\bid:"([\w-]+)",label:"([天地玄黄])"', script):
        entries[m[2]] = m[1]
        ranks[m[2]] = m[3]
    records = []
    for selector, key in sorted(selectors.items()):
        url = urljoin(asset_base, exported[key]) if key in exported else ''
        name = entries.get(selector, '')
        status = 'available' if name in names and url else 'needs_review'
        records.append(record(name, url, '网易官网展示头像', status, HOME, selector=selector,
                              rank=ranks.get(selector, ''), script=js_url))
    if not any(item['url'] for item in records):
        raise ValueError('找到了头像切换器，但无法确定公开图片地址。请检查新版网页')
    return records


def manual_records(path, names):
    data = load_json(path)
    if not isinstance(data, list):
        raise ValueError('人工复核清单应为包含 name、url、source 的记录数组')
    result = []
    for item in data:
        name, url, source = (item[key] for key in ('name', 'url', 'source'))
        require_url(url, IMAGE_HOST)
        if not isinstance(name, str) or not name or not isinstance(source, str) or urlsplit(source).scheme != 'https':
            raise ValueError('人工复核记录必须有姓名和 HTTPS 来源页')
        result.append(record(name, url, item.get('portraitKind', '人工核实的公开头像'),
                             'available' if name in names else 'needs_review', source))
    return result


def image_extension(raw, mime):
    if not (mime.startswith('image/') or mime == 'application/octet-stream'):
        raise ValueError(f'响应类型不是图片 ({mime})')
    if raw.startswith(b'\x89PNG\r\n\x1a\n') and raw[12:16] == b'IHDR':
        return '.png'
    if raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9'):
        return '.jpg'
    if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP' and raw[12:16] in (b'VP8 ', b'VP8L', b'VP8X'):
        return '.webp'
    raise ValueError('无法验证 PNG、JPEG 或 WebP 文件签名')


def download_images(records, output, timeout, failures):
    images = output / 'images'
    images.mkdir()
    saved = {}
    for item in records:
        if item['status'] != 'available':
            continue
        url = item['url']
        try:
            if url not in saved:
                raw, mime = fetch(url, IMAGE_HOST, timeout, 'image/png,image/jpeg,image/webp')
                suffix = image_extension(raw, mime)
                digest = sha256(raw).hexdigest()
                filename = images / (digest + suffix)
                if not filename.exists():
                    write_bytes(filename, raw)
                saved[url] = (filename.relative_to(output).as_posix(), digest, len(raw))
            path, digest, size = saved[url]
            item.update(status='downloaded', path=path, sha256=digest, size=size)
        except (OSError, ValueError) as error:
            code = error.code if isinstance(error, HTTPError) else None
            reason = str(error)
            item.update(status='error', httpStatus=code, error=reason)
            failures.append({'source': item['source'], 'url': url, 'error': reason})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path, help='项目内的新建目录或空目录')
    parser.add_argument('--names-json', type=Path, default=DATA / 'people.json', help='名录或候选名单 JSON')
    parser.add_argument('--include-names-json', action='append', type=Path, default=[], help='额外加入一个已核对的名录或候选 JSON，可重复')
    parser.add_argument('--skip-wiki', action='store_true', help='跳过 BWiki 图片 API')
    parser.add_argument('--skip-official', action='store_true', help='跳过网易官网头像')
    official = parser.add_mutually_exclusive_group()
    official.add_argument('--official-js-file', type=Path, help='现有 home 静态脚本快照，默认使用本项目的旧快照')
    official.add_argument('--official-js-url', help='当前网易 CDN 上公开的 home 脚本 URL')
    official.add_argument('--official-home', type=Path, help='用官网首页 HTML 快照查找站点当前使用的脚本')
    official.add_argument('--refresh-official', action='store_true', help='直接从官网首页查找最新公开脚本')
    parser.add_argument('--manual-json', type=Path, help='人工已核实的公开头像 JSON 清单')
    parser.add_argument('--download', action='store_true', help='下载已对应角色的 PNG、JPEG 或 WebP')
    parser.add_argument('--timeout', type=float, default=15, help='单次公开请求超时秒数，默认 15')
    args = parser.parse_args(argv)
    output = args.out.resolve()
    if not output.is_relative_to(DATA.parent) or output == DATA.parent:
        parser.error('--out 必须位于当前项目内')
    if not 0 < args.timeout <= 120:
        parser.error('--timeout 须大于 0 且不超过 120')
    try:
        names = set(names_from_file(args.names_json))
        for path in args.include_names_json:
            names.update(names_from_file(path))
        names = sorted(names)
        manual = manual_records(args.manual_json, names) if args.manual_json else []
        output.mkdir(parents=True, exist_ok=True)
        if any(output.iterdir()):
            parser.error('--out 必须为空，原快照保留不变')
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    records, failures = list(manual), []
    if not args.skip_wiki:
        collect_wiki(names, output, args.timeout, records, failures)
    if not args.skip_official:
        js_url = args.official_js_url or CDN + 'js/home_a87428f2.js'
        try:
            if args.official_home or args.refresh_official:
                raw = args.official_home.read_bytes() if args.official_home else fetch(HOME, OFFICIAL_HOST, args.timeout)[0]
                write_bytes(output / 'official-site.html', raw)
                js_url = discover_official_js(raw, output, args.timeout)
            if args.official_js_url or args.official_home or args.refresh_official:
                raw, _ = fetch(js_url, OFFICIAL_HOST, args.timeout)
            else:
                raw = (args.official_js_file or DATA / 'extraction' / 'official-home.js').read_bytes()
            write_bytes(output / 'official-home.js', raw)
            records.extend(official_records(raw.decode('utf-8-sig'), js_url, set(names)))
        except (URLError, OSError, ValueError) as error:
            failures.append({'source': '网易官网', 'url': js_url, 'error': str(error)})
    if args.download:
        download_images(records, output, args.timeout, failures)
    save_json(output / 'portrait-candidates.json', records)
    totals = {status: sum(x['status'] == status for x in records)
              for status in sorted({x['status'] for x in records})}
    save_json(output / 'portrait-fetch-report.json', {'fetchedAt': datetime.now(timezone.utc).isoformat(),
                                                     'nameCount': len(names), 'counts': totals, 'failures': failures})
    print(f'头像快照已写入 {output}。候选记录 {len(records)}，来源或下载错误 {len(failures)}。')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
