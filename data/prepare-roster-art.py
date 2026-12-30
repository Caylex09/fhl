"""Verify client Sprite records and encode the public game's catalog images."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageFile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "data/extraction/名士图鉴-纯本地/extraction-manifest.json"
DEFAULT_OUTPUT = ROOT / "data/roster-art"
KINDS = ("avatar", "standing", "card")
MAX_INPUT_BYTES = 32 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 50_000_000
ImageFile.LOAD_TRUNCATED_IMAGES = False


def load_inputs(manifest_path: Path):
    data = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    people = data.get("people") if isinstance(data, dict) else None
    if not isinstance(people, list) or len(people) != 156:
        raise ValueError("资源清单应记录 156 位名士")

    reviewed = {}
    used_slugs = set()
    for person in people:
        name = person.get("name", "")
        slug = person.get("spriteId", "")
        assets = person.get("assets", {})
        if not isinstance(name, str) or not name or name in reviewed:
            raise ValueError(f"姓名为空或重复: {name!r}")
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9_-]+", slug) or slug in used_slugs:
            raise ValueError(f"资源标识无效或重复: {name}")
        if not isinstance(assets.get("avatar"), dict):
            raise ValueError(f"缺少游戏内头像: {name}")
        reviewed[name] = (slug, assets)
        used_slugs.add(slug)

    full_count = sum(all(isinstance(assets.get(kind), dict) for kind in KINDS) for _slug, assets in reviewed.values())
    if len(reviewed) != 156 or full_count != 152:
        raise ValueError(f"预期 156 位头像和 152 份完整三图，实际为 {len(reviewed)} 位及 {full_count} 份")
    return data, reviewed


def convert(source: Path, target: Path, expected_size, quality: int) -> int:
    if not source.is_file():
        raise ValueError(f"解码图片不存在: {source}")
    if source.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError(f"解码图片超过 {MAX_INPUT_BYTES // (1024 * 1024)} MB: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as original:
        if original.format != "PNG" or tuple(original.size) != tuple(expected_size):
            raise ValueError(f"图片格式或像素尺寸与清单不一致: {source}")
        if not original.width or not original.height or max(original.size) > 8192:
            raise ValueError(f"图片像素尺寸超出范围: {source}")
        original.load()
        original.save(target, "WEBP", quality=quality, method=1)
    with Image.open(target) as encoded:
        if encoded.format != "WEBP" or encoded.size != tuple(expected_size):
            target.unlink(missing_ok=True)
            raise ValueError(f"WebP 重新读取校验失败: {target}")
    return target.stat().st_size


def main() -> int:
    parser = argparse.ArgumentParser(description="将已核实的客户端名士图像转换为静态网页素材")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="本地解码清单")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="工作区内的输出目录")
    parser.add_argument("--quality", type=int, default=84, help="WebP 质量，60 到 100")
    args = parser.parse_args()
    if not 60 <= args.quality <= 100:
        raise ValueError("WebP 质量必须在 60 到 100 之间")

    manifest, reviewed = load_inputs(args.manifest.resolve())
    output = args.output.resolve()
    if not output.is_relative_to(ROOT):
        raise ValueError("输出目录必须位于项目工作区内")
    output.mkdir(parents=True, exist_ok=True)
    for slug, assets in reviewed.values():
        for kind in KINDS:
            if isinstance(assets.get(kind), dict):
                (output / f"{slug}-{kind}.webp").unlink(missing_ok=True)

    rows = []
    original_bytes = converted_bytes = image_count = 0
    for name, (slug, assets) in reviewed.items():
        images = {}
        for kind in KINDS:
            record = assets.get(kind)
            if not isinstance(record, dict):
                continue
            relative = Path(record.get("file", ""))
            if relative.is_absolute() or ".." in relative.parts or not relative.parts:
                raise ValueError(f"素材路径不在解码目录内: {name} {kind}")
            source = args.manifest.resolve().parent / relative
            target = output / f"{slug}-{kind}.webp"
            converted_bytes += convert(source, target, record.get("size", ()), args.quality)
            original_bytes += source.stat().st_size
            image_count += 1
            images[kind] = {
                "src": f"data/roster-art/{target.name}",
                "width": record["size"][0],
                "height": record["size"][1],
                "layer": record.get("layer", ""),
                "assetName": record.get("assetName", ""),
            }
        rows.append({"name": name, "images": images})
        if len(rows) % 12 == 0 or len(rows) == len(reviewed):
            print(f"已完成 {len(rows)}/{len(reviewed)} 位名士", flush=True)

    result = {
        "schemaVersion": 1,
        "source": "已解码的忘川风华录客户端 Sprite",
        "quality": args.quality,
        "sourceRecordCount": len(manifest["people"]),
        "completeImageSetCount": sum(all(kind in row["images"] for kind in KINDS) for row in rows),
        "totalImageCount": image_count,
        "people": rows,
    }
    (output / "catalog.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    savings = 100 * (1 - converted_bytes / original_bytes) if original_bytes else 0
    print(f"已处理 {len(rows)} 位名士、{image_count} 张图，其中完整三图 152 位")
    print(f"源图 {original_bytes:,} 字节，WebP {converted_bytes:,} 字节，减小 {savings:.1f}%")
    print(f"素材索引 {output / 'catalog.json'}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError, Image.DecompressionBombError) as error:
        sys.exit(f"素材转换失败。{error}")
