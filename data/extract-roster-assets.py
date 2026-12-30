"""Extract named portraits and standing images from readable PM03FS bundles.

This reads local image bundles into a new workspace directory. Encrypted
bundles are skipped. Optional cached website art is labelled separately.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LAUNCHER = Path("D:/Program Files (x86)/fhlLauncher")
ASSET_AREAS = {
    "avatar": ("charactericon", "头像"),
    "standing": ("characterstandingimage", "立绘"),
    "card": ("charactercardimage", "卡面"),
    "face": ("characterface", "脸部图"),
    "small": ("character508", "小立绘"),
    "combat": ("combatcharacterstandingimage", "战斗图"),
    "title": ("cardname", "题字"),
}

# Sprite names can differ from model directories or be absent from people.json.
ALIASES = {"墨翟": "modi", "潘安": "panan", "李秀宁": "lixiuning"}
EXTRA = {
    "楚庄王": ("2179", "chuzhuangwang"), "柳宗元": ("2180", "liuzongyuan"),
    "纸思": ("2512", "zhisi"), "妹至": ("2529", "meizhi"), "砚魂": ("2513", "yanhun"),
    "墨痕": ("2511", "mohen"), "笔才": ("2510", "bicai"), "鲶滚滚": ("2514", "niangungun"),
    "招财灵": ("2508", "yuanbaoguai"), "守财灵": ("2509", "baoxiang"), "因因": ("2531", "chunjieyinyin"),
}
STORY = {
    "qingniangongshuban": "公输班", "qingnianmodi": "墨翟", "shaoniancaozhi": "曹植",
    "shaonianyingzheng": "嬴政", "laonianbaiqi": "白起", "xiaoxuxiake": "徐霞客",
    "chengnianfanli": "范蠡", "chengnianwaner": "上官婉儿",
}
# PC and mobile artwork in the official site's name / img / mimg records.
OFFICIAL = {
    "孙权": ("sunquan_d876789a.png", "sunquan_486e760b.png"),
    "谢安": ("xiean_25d37255.png", "xiean_74deb673.png"),
    "楚庄王": ("chuzhuangwang_1fbd2553.png", "chuzhuangwang_fee29cf6.png"),
    "柳宗元": ("liuzongyuan_ae60d4c8.png", "liuzongyuan_0326a5cb.png"),
}
CDN = "https://dream.res.netease.com/pc/zt/20220909161108/img/"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_name(value: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", value).strip(" ._") or "image"


def load_unitypy():
    sys.path.insert(0, str(ROOT / ".tools/unitypy"))
    import UnityPy  # type: ignore
    return UnityPy


def null_string(data: bytes, offset: int) -> tuple[bytes, int]:
    end = data.find(bytes([0]), offset)
    if end < 0:
        raise ValueError("PM03FS string has no terminator")
    return data[offset:end], end + 1


def split_pm03fs(data: bytes):
    """Yield rebuilt UnityFS blocks from a PM03 container."""
    # Single files start directly with PM03FS. Only combined bundles have
    # the extra four-byte prefix before the first block.
    offset = 4 if data.startswith(b"PM03PM03FS") else 0
    while offset < len(data):
        start = offset
        signature, offset = null_string(data, offset)
        if signature != b"PM03FS":
            return
        head_start = offset
        if head_start + 43 > len(data):
            raise ValueError(f"truncated PM03FS header at {start}")
        size = struct.unpack_from(">Q", data, head_start + 22)[0]
        compressed = struct.unpack_from(">I", data, head_start + 30)[0]
        uncompressed = struct.unpack_from(">I", data, head_start + 34)[0]
        if size < 50 or start + size > len(data):
            raise ValueError(f"invalid PM03FS block size {size} at {start}")
        # Mirror the public QuickBMS recipe. The 42-byte header follows
        # PM03FS, one extra byte is skipped, and block counts are corrected.
        rebuilt = bytearray(b"UnityFS\x00" + data[head_start:head_start + 42])
        rebuilt.extend(data[head_start + 43:start + size])
        struct.pack_into(">I", rebuilt, 38, compressed - 128)
        struct.pack_into(">I", rebuilt, 42, uncompressed - 128)
        yield bytes(rebuilt)
        offset = start + size


def bundles(launcher, area, skipped):
    root = launcher / "wcfhl/wcfhl_Data"
    base = root / "StreamingAssets/bundles"
    for layer, directory in (("补丁", root / "Local/patch"), ("基础", base),
                             ("初始", base / "allassetsininitial")):
        for path in sorted((directory / "gui/sprites" / area).rglob("*.bundle")):
            source = path.relative_to(launcher).as_posix()
            try:
                with path.open("rb") as f:
                    prefix = f.read(10)
                    if not prefix.startswith((b"PM03FS", b"PM03PM03FS", b"UnityFS")):
                        reason = "PM03EN" if prefix.startswith(b"PM03EN") else "unknown"
                        skipped.append({"file": source, "reason": reason})
                        continue
                    data = prefix + f.read()
                blocks = [data] if prefix.startswith(b"UnityFS") else split_pm03fs(data)
                for index, block in enumerate(blocks):
                    yield source, layer, index, block
            except (OSError, ValueError, struct.error) as exc:
                skipped.append({"file": source, "reason": str(exc)})


def build_index(people):
    rows, slugs, numbers = {}, {}, {}
    for person in people:
        name = person["name"]
        resource = person.get("resourceDir", "")
        number, _, slug = resource.partition("_")
        if name in EXTRA:
            number, slug = EXTRA[name]
        slug = ALIASES.get(name, slug).casefold()
        if not number or not slug or number in numbers or slug in slugs or name in rows:
            raise ValueError(f"Missing or duplicate roster mapping for {name}")
        slugs[slug] = numbers[number] = name
        rows[name] = dict(name=name, rank=person["rank"], resourceDir=resource,
                          spriteId=slug, titleId=number, assets={}, variants=[])
    if "诸葛亮" in rows:
        numbers.setdefault("2169", "诸葛亮")
    return rows, slugs, numbers


def identify(kind, asset, slugs, numbers):
    key = asset.casefold()
    if kind == "title":
        return numbers.get(key), "其他题字" if key == "2169" else ""
    stem, _, suffix = key.partition("_")
    if stem in slugs:
        return slugs[stem], "" if suffix == "a" else "其他造型"
    if stem.endswith("mao") and stem[:-3] in slugs:
        return slugs[stem[:-3]], "猫版"
    if stem in STORY:
        return STORY[stem], "剧情造型"
    for prefix in ("xiyou", "zongheng"):
        if stem.startswith(prefix) and stem[len(prefix):] in slugs:
            return slugs[stem[len(prefix):]], "活动图"
    return None, None


def filename(row, kind, group, asset):
    folder = ASSET_AREAS[kind][1]
    name = safe_name(row["name"])
    if group:
        return f"附图/{group}/{folder}/{name}__{safe_name(asset)}.png"
    return f"{folder}/{name}.png"


def record(out, row, kind, group, asset, size, source, layer, block=None):
    target = filename(row, kind, group, asset)
    entry = dict(file=target, source=source, layer=layer, bundleBlock=block,
                 assetName=asset, size=list(size), sha256=sha256((out / target).read_bytes()))
    if group:
        row["variants"].append(dict(entry, kind=kind, group=group))
    else:
        row["assets"][kind] = entry


def extract(launcher, out, rows, slugs, numbers, manifest):
    unity = load_unitypy()
    skipped = manifest["skipped"]
    for kind, (area, label) in ASSET_AREAS.items():
        seen = set()
        total = 0
        for source, layer, index, block in bundles(launcher, area, skipped):
            try:
                env = unity.load(block)
                for obj in env.objects:
                    if obj.type.name != "Sprite":
                        continue
                    sprite = obj.read()
                    total += 1
                    asset = str(sprite.m_Name)
                    name, group = identify(kind, asset, slugs, numbers)
                    if name not in rows or asset.casefold() in seen:
                        continue
                    row = rows[name]
                    image = sprite.image
                    if not image or not image.getbbox():
                        raise ValueError(f"empty sprite {asset}")
                    path = out / filename(row, kind, group, asset)
                    path.parent.mkdir(exist_ok=True, parents=True)
                    if path.exists():
                        raise ValueError(f"duplicate file {path}")
                    image.save(path, compress_level=3)
                    record(out, row, kind, group, asset, image.size, source, layer, index)
                    seen.add(asset.casefold())
            except Exception as exc:
                skipped.append({"file": source, "block": index, "reason": f"{type(exc).__name__} {exc}"})
        manifest["scanned"][kind] = total
        print(f"{label}  扫描 {total}  归档 {len(seen)}  主图 {sum(kind in row['assets'] for row in rows.values())}", flush=True)


def supplement(out, people, rows, cache):
    from PIL import Image
    for person in people:
        name = person["name"]
        if name not in OFFICIAL:
            continue
        row = rows[name]
        pc, mobile = OFFICIAL[name]
        for kind, path, source, layer in (
            ("avatar", ROOT / person["avatar"], person["portraitSource"], "官网头像"),
            ("standing", cache / pc, CDN + pc, "官网电脑端"),
            ("standing", cache / mobile, CDN + mobile, "官网移动端"),
        ):
            if not path.is_file() or not source.startswith(CDN) or path.suffix.lower() != ".png":
                raise ValueError(f"Missing official PNG for {name} at {path}")
            asset = source.rsplit("/", 1)[-1].removesuffix(".png")
            group = layer if kind in row["assets"] or layer == "官网移动端" else ""
            target = out / filename(row, kind, group, asset)
            target.parent.mkdir(exist_ok=True, parents=True)
            with Image.open(path) as im:
                if im.format != "PNG" or not im.getbbox():
                    raise ValueError(f"Invalid image at {path}")
                target.write_bytes(path.read_bytes())
                record(out, row, kind, group, asset, im.size, source, layer)


LOCAL_LAYERS = {
    "初始": "StreamingAssets/bundles/allassetsininitial",
    "基础": "StreamingAssets/bundles",
    "补丁": "Local/patch",
}
MAIN_TYPES = ("avatar", "standing", "card")


def local_source(key, item):
    layer = LOCAL_LAYERS.get(item.get("layer"))
    if not layer:
        return False
    area = ASSET_AREAS[key][0]
    prefix = f"wcfhl/wcfhl_Data/{layer}/gui/sprites/{area}/"
    source = item.get("source", "")
    return source.startswith(prefix) and source.endswith(".bundle") and ".." not in source.split("/")


def surname_icon(text, target):
    from PIL import Image, ImageDraw, ImageFont
    # Render at four times the normal size to smooth the Kai script and frame.
    side = 464
    im = Image.new("RGBA", (side, side))
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle((0, 0, 463, 463), radius=62, fill="#265550")
    draw.rounded_rectangle((15, 15, 448, 448), radius=49, outline="#b9ad7d", width=5)
    font = ImageFont.truetype("simkai.ttf", 308 if len(text) == 1 else 180)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    draw.text(((side-left-right)//2, (side-top-bottom)//2), text, font=font, fill="#f6e7bd")
    im.resize((116, 116), Image.Resampling.LANCZOS).save(target)


def local_main_image(source, row, key):
    from PIL import Image
    item = row["assets"].get(key, {})
    if not local_source(key, item):
        return None
    relative = filename(row, key, "", "")
    path = (source / relative).resolve()
    if item.get("file") != relative or not path.is_relative_to(source) or not path.is_file():
        return None
    data = path.read_bytes()
    if sha256(data) != item.get("sha256"):
        return None
    with Image.open(path) as image:
        if image.format != "PNG" or list(image.size) != item["size"] or not image.getbbox():
            return None
    return data


def build_local_gallery(source, out):
    """Include only verified client triples. No network requests or public images."""
    original = json.loads((source / "extraction-manifest.json").read_text(encoding="utf-8"))
    roster = []
    for key in MAIN_TYPES:
        (out / ASSET_AREAS[key][1]).mkdir(parents=True)
    for old in original["people"]:
        row = {k: old[k] for k in ("name", "rank", "titleId", "spriteId")}
        row.update(assets={}, variants=[])
        roster.append(row)
        data = {k: local_main_image(source, old, k) for k in MAIN_TYPES}
        if all(data.values()):
            for key, payload in data.items():
                entry = old["assets"][key]
                (out / entry["file"]).write_bytes(payload)
                row["assets"][key] = entry
        else:
            name = row["name"]
            compound = ("司马", "诸葛", "欧阳", "上官", "公孙", "公输", "皇甫")
            surname = "芈" if name == "楚庄王" else name[:2] if name.startswith(compound) else name[0]
            row["surname"] = surname
            target = out / filename(row, "avatar", "", "")
            surname_icon(surname, target)
            record(out, row, "avatar", "", surname, (116, 116), "本地绘制", "姓氏头像")
    result = {"people": roster}
    (out / "名士图鉴.html").write_text(gallery_html(roster, local_only=True), encoding="utf-8")
    (out / "extraction-manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fallback = [r["name"] for r in roster if r.get("surname")]
    print(f"主图齐全 {len(roster)-len(fallback)} 位，使用姓氏头像 {len(fallback)} 位", "、".join(fallback))
    print(out)


def gallery_html(people, *, local_only=False):
    gallery = []
    for row in people:
        entries = []
        for key in ("standing", "avatar", "card", "face", "small", "combat", "title"):
            if key in row["assets"]:
                entries.append(dict(row["assets"][key], kind=key, group=""))
        entries.extend(sorted(row["variants"], key=lambda v: (v["group"], v["assetName"], v["kind"])))
        gallery.append({
            "name": row["name"], "rank": row["rank"], "slug": row["spriteId"], "id": row["titleId"],
            **({"surname": row["surname"]} if row.get("surname") else {}),
            "images": [{"label": ASSET_AREAS[a["kind"]][1], "file": a["file"], "group": a["group"],
                        "asset": a["assetName"], "layer": a["layer"], "size": a["size"]} for a in entries],
        })
    template = Path(__file__).with_name("roster-gallery.html").read_text(encoding="utf-8")
    if local_only:
        template = template.replace('<html lang="zh-CN">', '<html lang="zh-CN" class="local">')
        template = template.replace('名士图鉴 · 忘川风华录', '名士图鉴 · 忘川风华录（纯本地）')
    data = json.dumps(gallery, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("/*ROSTER*/[]", data)


def write_index(out, manifest):
    people = manifest["people"]
    (out / "名士图鉴.html").write_text(gallery_html(people), encoding="utf-8")
    lines = ["# 忘川风华录 · 名士图片", "", f"按项目现有名录整理，共 {len(people)} 位。点击图片名称可打开原尺寸 PNG。",
             "", "本地主图优先选同名的 _a 造型。附图保留其他可匹配的造型和尺寸。小立绘是游戏中的另一种尺寸。",
             "官网补图使用网易公开展示 PNG，保留官网的构图、留白和尺寸。每张图的来源与校验值见 [导出清单](extraction-manifest.json)。",
             "", "## 覆盖情况", "", "| 类型 | 客户端主图 | 官网补图 | 缺少 |", "|---|---:|---:|---:|"]
    for k, (_, label) in ASSET_AREAS.items():
        found = [r["assets"][k] for r in people if k in r["assets"]]
        official = sum(item["layer"].startswith("官网") for item in found)
        lines.append(f"| {label} | {len(found)-official} | {official} | {len(people)-len(found)} |")
    lines += ["", "## 来源说明", "", "客户端图片来自可读取的资源，按补丁、基础、初始的顺序选择。初始层图片可能与当前客户端显示不同。跳过了加密包。", ""]
    for row in people:
        urls = [f"[{ASSET_AREAS[k][1]}]({a['source']})" for k, a in row["assets"].items() if a["layer"].startswith("官网")]
        if urls:
            lines.append(f"- {row['name']} · 官网补图 " + " · ".join(urls))
    for rank in dict.fromkeys(r["rank"] for r in people):
        group = [r for r in people if r["rank"] == rank]
        lines += ["", f"## {rank}品（{len(group)} 位）", ""]
        for row in group:
            links = []
            for k, (_, label) in ASSET_AREAS.items():
                a = row["assets"].get(k)
                if a:
                    kind = label + ("（官网）" if a["layer"].startswith("官网") else "")
                    links.append(f"[{kind}]({a['file']})")
            lines.append(f"- **{row['name']}** · " + " · ".join(links))
            variants = sorted(row["variants"], key=lambda v: (v["group"], v["kind"], v["assetName"]))
            if variants:
                links = [f"[{v['group']} {ASSET_AREAS[v['kind']][1]} {v['assetName']}]({v['file']})" for v in variants]
                lines.append("  - " + " · ".join(links))
    (out / "名士名单.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "extraction-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--launcher-root", type=Path, default=DEFAULT_LAUNCHER)
    parser.add_argument("--out", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--official-cache", type=Path, help="含网易官网展示 PNG 的本地目录，不传则仅导出本地游戏资源")
    mode.add_argument("--local-from", type=Path, help="从已有导出目录生成纯本地图鉴，主图缺项时只保留姓氏头像")
    args = parser.parse_args()
    launcher = args.launcher_root.resolve()
    out = args.out.resolve()
    if not out.is_relative_to(ROOT) or out == ROOT or out.exists():
        parser.error("--out 必须是工作区内尚不存在的新目录")
    if out.is_relative_to(launcher):
        parser.error("--out 不得位于游戏安装目录")
    if args.local_from:
        build_local_gallery(args.local_from.resolve(strict=True), out)
        return
    if not (launcher / "wcfhl/wcfhl_Data/StreamingAssets/bundles/gui/sprites").is_dir():
        parser.error("未找到客户端图片目录")
    people = json.loads((ROOT / "data/people.json").read_text(encoding="utf-8"))
    rows, slugs, numbers = build_index(people)
    out.mkdir(parents=True)
    manifest = {
        "launcherRoot": str(launcher), "method": "Readable sprite bundles and optional official website PNGs",
        "roster": "data/people.json", "scanned": {}, "skipped": [], "people": list(rows.values()),
    }
    extract(launcher, out, rows, slugs, numbers, manifest)
    if args.official_cache:
        supplement(out, people, rows, args.official_cache)
    write_index(out, manifest)
    print("主图（含补图）", Counter(k for row in rows.values() for k in row["assets"]))
    print("附图", Counter(v["group"] for row in rows.values() for v in row["variants"]))
    print("跳过", Counter(s["reason"] for s in manifest["skipped"]))
    print(f"结果位于 {out}")


if __name__ == "__main__":
    main()

