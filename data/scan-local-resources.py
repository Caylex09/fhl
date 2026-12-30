"""Inventory known game paths without opening bundles or changing the installation."""

import argparse
import json
import os
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path


LAYERS = {
    'base': ('wcfhl', 'wcfhl_Data', 'StreamingAssets', 'bundles'),
    'patch': ('wcfhl', 'wcfhl_Data', 'Local', 'patch'),
}
ICON_PATH = ('gui', 'sprites', 'charactericon')
ARTWORK_PATHS = tuple(ICON_PATH[:-1] + (name,) for name in (
    'characterstandingimage', 'combatcharacterstandingimage', 'charactercardimage',
    'character508', 'characterface', 'fatecharacterimage', 'albumdrawcard', 'albumpainting',
))
LIVE2D_PATHS = (('live2d', 'character'),)
MAX_VERSION_BYTES = 4096


def is_link(info):
    attrs = getattr(info, 'st_file_attributes', 0)
    return stat.S_ISLNK(info.st_mode) or bool(attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def find_dir(root, parts, warnings):
    """Check every component before proceeding to the next one."""
    path = root
    for part in parts:
        path /= part
        try:
            info = path.lstat()
        except FileNotFoundError:
            return None
        if is_link(info) or not stat.S_ISDIR(info.st_mode):
            warnings.append(f'跳过链接、重解析点或非目录路径 {path.relative_to(root)}')
            return None
    return path


def read_version(layer, warnings):
    path = layer / 'version.txt'
    try:
        info = path.lstat()
    except FileNotFoundError:
        warnings.append('缺少 version.txt')
        return ''
    if is_link(info) or not stat.S_ISREG(info.st_mode) or info.st_size > MAX_VERSION_BYTES:
        warnings.append('已跳过非常规或过大的 version.txt')
        return ''
    with path.open('rb') as stream:
        data = stream.read(MAX_VERSION_BYTES + 1)
    if len(data) > MAX_VERSION_BYTES:
        warnings.append('version.txt 超出读取上限')
        return ''
    try:
        return data.decode('utf-8-sig').strip()
    except UnicodeError:
        warnings.append('version.txt 无法作为 UTF-8 读取')
        return ''


def dir_entries(folder, *, want_dirs, warnings):
    if folder is None:
        return []
    entries = []
    with os.scandir(folder) as listing:
        for item in listing:
            try:
                info = item.stat(follow_symlinks=False)
            except FileNotFoundError:
                warnings.append(f'扫描期间路径消失 {item.name}')
                continue
            if is_link(info):
                warnings.append(f'跳过链接或重解析点 {item.name}')
                continue
            if want_dirs and stat.S_ISDIR(info.st_mode):
                entries.append(item.name)
            elif not want_dirs and stat.S_ISREG(info.st_mode):
                entries.append(item.name)
    return sorted(entries)


def inventory_paths(layer, paths, *, want_dirs, warnings):
    listing = {}
    for prefix in ((), ('allassetsininitial',)):
        for path in paths:
            relative = prefix + path
            directory = find_dir(layer, relative, warnings)
            if directory is not None:
                listing['/'.join(relative)] = dir_entries(directory, want_dirs=want_dirs, warnings=warnings)
    return listing


def scan(root):
    scanned_at = datetime.now(timezone.utc).isoformat(timespec='seconds')
    result = {}
    for layer_name, parts in LAYERS.items():
        warnings = []
        layer = find_dir(root, parts, warnings)
        if layer is None and layer_name == 'base':
            why = '；'.join(warnings)
            raise ValueError(f'找不到可读取的基础资源目录 {root.joinpath(*parts)}' + (f'（{why}）' if why else ''))
        info = {
            'version': '',
            'character_dirs': [],
            'icon_filenames': [],
            'artwork_dirs': {},
            'live2d_character_dirs': {},
            'scanned_at': scanned_at,
            'relative_path': '/'.join(parts),
            'present': layer is not None,
            'warnings': warnings,
        }
        if layer is not None:
            char_dir = find_dir(layer, ('character',), warnings)
            icon_dir = find_dir(layer, ICON_PATH, warnings)
            info['version'] = read_version(layer, warnings)
            info['character_dirs'] = dir_entries(char_dir, want_dirs=True, warnings=warnings)
            info['icon_filenames'] = dir_entries(icon_dir, want_dirs=False, warnings=warnings)
            info['artwork_dirs'] = inventory_paths(layer, ARTWORK_PATHS, want_dirs=False, warnings=warnings)
            info['live2d_character_dirs'] = inventory_paths(layer, LIVE2D_PATHS, want_dirs=True, warnings=warnings)
        result[layer_name] = info
    return result


def validate_output(root_arg, root, output_arg):
    logical_root = Path(os.path.abspath(root_arg))
    logical_target = Path(os.path.abspath(output_arg))
    if logical_target.suffix.lower() != '.json' or ':' in logical_target.name:
        raise ValueError('--out 必须指定一个新的 .json 文件')
    if any(logical_target.is_relative_to(base) for base in (logical_root, root)):
        raise ValueError('输出必须位于游戏安装目录之外')
    # Resolve the parent even if the snapshot file has not been created yet.
    target = logical_target.parent.resolve(strict=True) / logical_target.name
    if any(target.is_relative_to(base) for base in (logical_root, root)):
        raise ValueError('输出路径指向游戏安装目录')
    try:
        target.lstat()
    except FileNotFoundError:
        return target
    raise FileExistsError(f'输出文件已存在 {target}')


def main(argv=None):
    parser = argparse.ArgumentParser(description='只读清点已安装游戏的角色、头像、立绘和 Live2D 资源文件名。')
    parser.add_argument('--launcher-root', type=Path, required=True, help='fhlLauncher 安装目录')
    parser.add_argument('--out', type=Path, required=True, help='新 JSON 快照路径，父目录需已存在')
    args = parser.parse_args(argv)
    try:
        root = args.launcher_root.resolve(strict=True)
        if not root.is_dir():
            raise ValueError(f'安装路径不是目录 {root}')
        out = validate_output(args.launcher_root, root, args.out)
        data = scan(root)
        encoded = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        with out.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(encoded)
    except (OSError, ValueError, RuntimeError) as error:
        print(f'清点失败。{error}', file=sys.stderr)
        return 1
    for name in LAYERS:
        row = data[name]
        if row['present']:
            artwork_count = sum(map(len, row['artwork_dirs'].values()))
            model_count = sum(map(len, row['live2d_character_dirs'].values()))
            description = (
                f'{len(row["character_dirs"])} 个角色目录，{len(row["icon_filenames"])} 个头像资源文件，'
                f'{artwork_count} 个立绘相关资源文件，{model_count} 个 Live2D 角色子目录'
            )
        else:
            description = '资源目录不存在或不可读取'
        print(f'{name} {row["version"] or "版本未知"}。{description}。')
        for warning in row['warnings']:
            print(f'  {warning}', file=sys.stderr)
    print(f'已保存 {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
