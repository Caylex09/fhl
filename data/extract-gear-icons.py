"""Export readable local equipment emblems and their five individual item icons."""

import argparse
import hashlib
import json
import runpy
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

DATA = Path(__file__).resolve().parent
# Share the existing read-only enumerator and its patch > base > initial priority.
reader = runpy.run_path(str(DATA / "extract-roster-assets.py"))

# Entries are (emblem ID, first item ID). Names were matched against the two
# grids in guide-02/06 and the detail rows in guide-03/04/05/07/08. Each item
# also has a miniature of its set emblem at the lower left. The item numbering
# for 风荷 and 团棉 does not follow the usual ten-ID interval.
SETS = {
    "惊鸣": (188000, 186001), "正音": (188001, 186011), "流光": (188002, 186021),
    "踏破": (188003, 186031), "文曲": (188004, 186041), "灼华": (188005, 186051),
    "驭衡": (188006, 186061), "德盛": (188007, 186071), "姑射": (188008, 186081),
    "捭阖": (188009, 186091), "长振": (188010, 186101), "茂和": (188011, 186111),
    "栖云": (188012, 186121), "市隐": (188013, 186131), "物华": (188014, 186141),
    "承佑": (188015, 186151), "端华": (188016, 186161), "沧浪": (188017, 186171),
    "归云": (188018, 186181), "飞花": (188019, 186191), "离火": (188020, 186201),
    "风荷": (188021, 186206), "团棉": (188022, 186211), "乾天": (188024, 186241),
    "坤地": (188025, 186251),
}
PARTS = ("冠", "衣", "靴", "饰", "佩")


def read_icons(launcher, skipped):
    unity = reader["load_unitypy"]()
    icons = {}
    for source, layer, block, raw in reader["bundles"](launcher, "equipmenticon", skipped):
        env = unity.load(raw)
        for obj in env.objects:
            if obj.type.name != "Sprite":
                continue
            sprite = obj.read()
            key = sprite.m_Name
            if not (key.isdecimal() and len(key) == 6 and key[:3] in ("186", "188")):
                continue
            if int(key) in icons:
                continue
            # These are individual textures. Sprite.image removes transparent
            # margins, so use the original texture and check for atlas changes.
            texture = sprite.m_RD.texture.read()
            if (texture.m_Width, texture.m_Height) != (96, 96) or texture.m_Name != key:
                raise ValueError(f"请确认 {key} 的纹理尺寸和名称，可能已改用图集")
            image = texture.image.convert("RGBA")
            if image.getchannel("A").getextrema() != (0, 255):
                raise ValueError(f"请检查 {key} 透明通道")
            icons[int(key)] = image, dict(assetName=key, layer=layer, source=source, bundleBlock=block)
    return icons


def save_icons(out, groups, icons):
    entries = []
    used = set()

    def save(key, file, group, name, kind):
        if key in used:
            raise ValueError(f"图标编号重复 {key}")
        used.add(key)
        image, info = icons[key]
        path = out / file
        path.parent.mkdir(exist_ok=True, parents=True)
        image.save(path)
        entries.append(dict(**info, group=group, name=name, kind=kind, file=file,
                            size=list(image.size), sha256=hashlib.sha256(path.read_bytes()).hexdigest()))

    for group, names in groups.items():
        for name in names:
            badge, first = SETS[name]
            save(badge, f"套装图标/{name}.png", group, name, "套装")
            for i, part in enumerate(PARTS):
                save(first + i, f"部位图标/{name}/{name}·{part}.png", group, name, part)
    for key in sorted(icons.keys() - used):
        save(key, f"未定名/{key}.png", None, None, "套装" if str(key).startswith("188") else "部位")
    return entries


def preview(out, groups, icons):
    from PIL import Image, ImageDraw, ImageFont
    width, margin, cell = 850, 50, 150
    rows = sum((len(names) + 4) // 5 for names in groups.values())
    canvas = Image.new("RGB", (width, 128 + 62 * len(groups) + cell * rows + 30), "#f6f3e9")
    draw = ImageDraw.Draw(canvas)
    pine, gold, muted = "#143e3b", "#dfc691", "#526b62"
    kai = ImageFont.truetype("simkai.ttf", 46)
    label = ImageFont.truetype("msyh.ttc", 23)
    small = ImageFont.truetype("msyh.ttc", 18)
    draw.rectangle((0, 0, width, 108), fill=pine)
    draw.text((margin, 52), "灵器套装图鉴", font=kai, fill="#fff8e3", anchor="lm")
    draw.text((width-margin, 54), "忘川风华录", fill=gold, font=label, anchor="rm")
    y = 128
    for group, names in groups.items():
        draw.text((margin, y+24), group, font=label, fill=pine, anchor="lm")
        draw.line((110, y+26, width-116, y+26), fill="#c6c1ab", width=1)
        draw.text((width-margin, y+24), f"{len(names)} 套", font=small, fill=muted, anchor="rm")
        y += 62
        for i, name in enumerate(names):
            x = margin + cell * (i % 5) + cell // 2
            top = y + cell * (i // 5)
            im = icons[SETS[name][0]][0]
            canvas.paste(im, (x-48, top), im)
            draw.text((x, top+111), name, fill=pine, font=label, anchor="mm")
        y += cell * ((len(names)+4)//5)
    canvas.save(out / "套装总览.png")


def archive(out):
    for name, directory in (("-仅套装.zip", out / "套装图标"), (".zip", out)):
        target = out.with_name(out.name + name)
        with ZipFile(target, "x") as z:
            for file in sorted(directory.rglob("*")):
                if file.is_file():
                    z.write(file, file.relative_to(directory).as_posix())
        with ZipFile(target) as z:
            if z.testzip() is not None:
                raise ValueError(f"压缩包校验失败 {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launcher-root", type=Path, default=reader["DEFAULT_LAUNCHER"])
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    launcher = args.launcher_root.resolve(strict=True)
    out = args.out.resolve()
    if not out.is_relative_to(DATA.parent) or out.is_relative_to(launcher) or out.exists():
        parser.error("输出目录必须是工作区内的新目录，不能在游戏安装目录中")
    if any(out.with_name(out.name + suffix).exists() for suffix in (".zip", "-仅套装.zip")):
        parser.error("同名压缩包已存在，请更换输出目录")
    groups = json.loads((DATA / "gear.json").read_text(encoding="utf-8-sig"))["sets"]
    names = [name for items in groups.values() for name in items]
    if len(names) != len(set(names)) or set(names) != SETS.keys():
        parser.error("套装名录已变化，请先核对编号与名称")
    skipped = []
    icons = read_icons(launcher, skipped)
    expected = {key for badge, first in SETS.values() for key in (badge, *range(first, first+5))}
    if missing := expected - icons.keys():
        parser.error(f"未读到以下套装资源 {sorted(missing)}")
    out.mkdir(parents=True)
    entries = save_icons(out, groups, icons)
    preview(out, groups, icons)
    manifest = {"sets": groups, "icons": entries, "skipped": skipped}
    (out / "图标清单.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    archive(out)
    print(out)
    print(f"套装 {len(names)}，部位 {len(names)*len(PARTS)}，未定名图标 {len(icons)-len(expected)}")
    print("来源", Counter(a["layer"] for a in entries), "跳过", Counter(s["reason"] for s in skipped))


if __name__ == "__main__":
    main()
