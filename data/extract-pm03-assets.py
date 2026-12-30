"""Copy PM03FS candidates into the workspace, split them, and export Unity images."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_LAUNCHER = Path('D:/Program Files (x86)/fhlLauncher')
SPRITE_DIRS = (
    'gui/sprites/charactericon',
    'gui/sprites/characterstandingimage',
    'gui/sprites/combatcharacterstandingimage',
    'gui/sprites/charactercardimage',
    'gui/sprites/character508',
    'gui/sprites/characterface',
    'gui/sprites/fatecharacterimage',
    'gui/sprites/albumdrawcard',
    'gui/sprites/albumpainting',
    'allassetsininitial/gui/sprites/charactericon',
    'allassetsininitial/gui/sprites/characterstandingimage',
    'allassetsininitial/gui/sprites/combatcharacterstandingimage',
    'allassetsininitial/gui/sprites/charactercardimage',
    'allassetsininitial/gui/sprites/character508',
    'allassetsininitial/gui/sprites/characterface',
    'allassetsininitial/gui/sprites/fatecharacterimage',
    'allassetsininitial/gui/sprites/albumdrawcard',
    'allassetsininitial/gui/sprites/albumpainting',
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def safe_asset_name(value, fallback):
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', '_', str(value or '')).strip(' ._')
    return (cleaned[:160] or fallback)


def load_unitypy():
    dependency = PROJECT / '.tools/unitypy'
    if str(dependency) not in sys.path:
        sys.path.insert(0, str(dependency))
    try:
        import UnityPy
    except ImportError as error:
        raise RuntimeError('当前工作区没有可用的 UnityPy') from error
    return UnityPy


def export_bundle(unity, extracted, destination, relative, source_hash):
    # Passing bytes keeps UnityPy from holding an OS file handle open while the
    # disposable extraction directory is cleaned up on Windows.
    env = unity.load(extracted.read_bytes())
    objects = list(env.objects)
    exported = []
    texture_count = 0
    sprite_count = 0
    package = safe_asset_name(Path(relative).name.removesuffix('.bundle'), 'bundle')
    prefix = destination / Path(relative).parent / package
    for index, obj in enumerate(objects):
        kind = obj.type.name
        if kind not in ('Sprite', 'Texture2D'):
            continue
        try:
            asset = obj.read()
            image = asset.image
            if image is None:
                raise ValueError('UnityPy 未提供图像')
            object_name = safe_asset_name(getattr(asset, 'm_Name', ''), f'{kind.lower()}-{index}')
            output = prefix / f'{object_name}__{kind.lower()}.png'
            output.parent.mkdir(parents=True, exist_ok=True)
            image.save(output)
            exported.append({
                'file': output.relative_to(PROJECT).as_posix(), 'name': object_name,
                'type': kind, 'width': image.width, 'height': image.height,
                'sha256': sha256(output),
            })
            if kind == 'Texture2D':
                texture_count += 1
            else:
                sprite_count += 1
        except Exception as error:
            exported.append({'name': getattr(obj, 'path_id', ''), 'type': kind,
                             'error': f'{type(error).__name__}: {error}'})
    return {
        'sourceSha256': source_hash, 'objects': len(objects),
        'spritesExported': sprite_count, 'texturesExported': texture_count,
        'images': exported,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--launcher-root', type=Path, default=DEFAULT_LAUNCHER)
    parser.add_argument('--quickbms', type=Path, default=PROJECT/'data/extraction/tools/quickbms/quickbms_4gb_files.exe')
    parser.add_argument('--bms', type=Path, default=PROJECT/'data/extraction/pm03-split.bms')
    parser.add_argument('--out', type=Path, required=True, help='项目内尚不存在的结果目录')
    parser.add_argument('--limit', type=int, help='先处理前 N 个候选作小批验证')
    parser.add_argument('--start-index', type=int, default=0, help='跳过前 N 个可处理的 PM03FS 包')
    args = parser.parse_args()

    launcher = args.launcher_root.resolve(strict=True)
    quickbms = args.quickbms.resolve(strict=True)
    bms = args.bms.resolve(strict=True)
    output = args.out.resolve()
    if not output.is_relative_to(PROJECT) or output == PROJECT:
        parser.error('--out 必须位于项目工作区')
    if output.is_relative_to(launcher):
        parser.error('--out 不得位于游戏安装目录')
    if output.exists():
        parser.error('--out 必须是一个尚不存在的目录')
    if not quickbms.is_file() or not bms.is_file():
        parser.error('缺少 QuickBMS 可执行文件或 PM03 BMS 脚本')

    bundle_root = launcher/'wcfhl/wcfhl_Data/StreamingAssets/bundles'
    candidates = []
    for rel_dir in SPRITE_DIRS:
        folder = bundle_root/Path(rel_dir)
        if not folder.is_dir():
            continue
        for source in sorted(folder.glob('*.bundle')):
            if source.name.casefold() == 'combine.bundle':
                candidates.append((source, rel_dir, 'skip_combined_package'))
                continue
            try:
                with source.open('rb') as stream:
                    signature = stream.read(8)
            except OSError as error:
                candidates.append((source, rel_dir, f'read_error:{error}'))
                continue
            status = 'candidate' if signature == b'PM03FS\x00\x00' else 'skip_encrypted_or_unknown'
            candidates.append((source, rel_dir, status))
    selected = [item for item in candidates if item[2] == 'candidate']
    if args.start_index < 0:
        parser.error('--start-index 不能小于零')
    selected = selected[args.start_index:]
    if args.limit is not None:
        if args.limit < 1:
            parser.error('--limit 必须大于零')
        selected = selected[:args.limit]
    if not selected:
        parser.error('没有符合条件的 PM03FS 小包')

    output.mkdir(parents=True)
    rows = []
    report = {
        'createdAt': datetime.now(timezone.utc).isoformat(),
        'launcherRoot': str(launcher), 'method': '公开 QuickBMS BMS + UnityPy',
        'scannedBundleCount': len(candidates),
        'candidateCount': sum(item[2] == 'candidate' for item in candidates),
        'startIndex': args.start_index, 'attemptedCount': len(selected),
        'warning': '仅处理具名单文件 PM03FS 包副本。跳过 PM03EN、未知签名和 combine.bundle。',
        'results': [],
    }
    try:
        import UnityPy  # type: ignore[no-redef]
        unity = UnityPy
    except ImportError:
        try:
            unity = load_unitypy()
        except RuntimeError as error:
            parser.error(str(error))

    for number, (source, rel_dir, _) in enumerate(selected, 1):
        relative = f'{rel_dir}/{source.name}'
        result = {'source': relative, 'status': 'error'}
        report['results'].append(result)
        try:
            with tempfile.TemporaryDirectory(prefix='pm03-copy-', dir=output) as temporary:
                work = Path(temporary)
                copied = work/source.name
                source_hash = sha256(source)
                copied.write_bytes(source.read_bytes())
                if sha256(copied) != source_hash:
                    raise ValueError('工作区副本 SHA-256 校验失败')
                if copied.read_bytes()[:8] != b'PM03FS\x00\x00':
                    raise ValueError('副本头部在复制后发生变化')
                extracted_dir = work/'split'
                extracted_dir.mkdir()
                process = subprocess.run(
                    [str(quickbms), '-o', str(bms), str(copied), str(extracted_dir)],
                    cwd=work, capture_output=True, text=True, errors='replace', timeout=90,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                )
                outputs = sorted(extracted_dir.rglob('*.bundle'))
                if process.returncode != 0 or not outputs:
                    error_text = (process.stderr+'\n'+process.stdout).strip()
                    result.update(status='split_failed', returnCode=process.returncode,
                                  message=error_text[-2400:])
                    continue
                result.update(export_bundle(unity, outputs[0], output, relative, source_hash))
                result['splitBundleCount'] = len(outputs)
                result['status'] = 'exported' if result['spritesExported'] or result['texturesExported'] else 'no_textures'
        except subprocess.TimeoutExpired:
            result.update(status='timeout', message='QuickBMS 超时，跳过此副本')
        except Exception as error:
            result.update(status='error', message=f'{type(error).__name__}: {error}')
        if number % 20 == 0:
            print(f'已尝试 {number}/{len(selected)} 个资源包')

    manifest = output/'extraction-manifest.json'
    manifest.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    summary = {}
    for result in report['results']:
        summary[result['status']] = summary.get(result['status'],0)+1
    total = sum(r.get('spritesExported',0)+r.get('texturesExported',0) for r in report['results'])
    print(f'处理完成。候选 {len(selected)} 个，状态 {summary}，导出图像 {total} 张。')
    print(f'结果位于 {output}')
    return 1 if any(r['status'] in ('timeout','error') for r in report['results']) else 0


if __name__ == '__main__':
    raise SystemExit(main())
