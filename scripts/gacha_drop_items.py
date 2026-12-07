#!/usr/bin/env python3
"""usage: gacha_drop_items.py <motitan-api のルート>"""
import html
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PAGES = [
    {
        "dir": "information/gacha-drop/item",
        "gacha_type": "ItemGachaTypeGem",
        "way": "gem-gacha",
        "title": ("アイテムガチャ 排出率｜モチタウン", "Gacha Drop Rates (Item) | Motitown"),
        "og_title": ("アイテムガチャ 排出率", "Gacha Drop Rates (Item)"),
        "heading": ("アイテムガチャ", "Item Gacha"),
    },
    {
        "dir": "information/gacha-drop/premium-item",
        "gacha_type": "ItemGachaTypePremiumGem",
        "way": "premium-gem-gacha",
        "title": ("プレミアムアイテムガチャ 排出率｜モチタウン", "Gacha Drop Rates (Premium Item) | Motitown"),
        "og_title": ("プレミアムアイテムガチャ 排出率", "Gacha Drop Rates (Premium Item)"),
        "heading": ("プレミアムアイテムガチャ", "Premium Item Gacha"),
    },
]

RARITY_CONST = {"RarityD": "1_D", "RarityC": "2_C", "RarityB": "3_B", "RarityA": "4_A", "RarityS": "5_S", "RarityDoubleS": "6_SS"}

GO_STRING = r'"((?:[^"\\]|\\.)*)"'

HEAD = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta property="og:title" content="{og_title}">
<meta property="og:type" content="article">
<link rel="icon" type="image/png" href="/favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;700;800&display=swap" rel="stylesheet">
<style>
html,body{{margin:0;padding:0;background:#fff;}}

.drop{{box-sizing:border-box;width:100%;max-width:900px;margin:0 auto;padding:28px 5% 48px;background:#fff;font-family:'Noto Sans JP',sans-serif;color:#003d3b;text-align:left;}}
.drop h2{{margin:0 0 18px;font-size:28px;font-weight:800;line-height:1.3;color:#013649;}}
.drop .panel{{background:#e0f3fd;border-radius:18px;padding:16px 22px 20px;margin:0 0 18px;}}
.drop h3{{margin:0 0 14px;font-size:22px;font-weight:800;line-height:1.3;color:#0082c1;}}
.drop ul{{display:grid;grid-template-columns:1fr 1fr;gap:8px 28px;margin:0;padding:0;list-style:none;}}
.drop li{{margin:0;font-size:18px;font-weight:700;line-height:1.45;color:#003d3b;}}
@media (max-width:560px){{
  .drop{{padding:20px 16px 36px;}}
  .drop h2{{font-size:22px;}}
  .drop h3{{font-size:18px;}}
  .drop li{{font-size:15px;}}
  .drop ul{{gap:6px 14px;}}
}}

</style>
</head>
<body>
<main class="drop">
"""

TAIL = """</main>
</body>
</html>
"""


def go_unquote(s):
    return json.loads('"' + s + '"')


def read_items(api_root):
    src = open(os.path.join(api_root, "tools/generate_sql/internal/characterdef/item_entries.go"), encoding="utf-8").read()
    items = {}
    for line in src.splitlines():
        line = line.strip()
        if line.startswith("Item{"):
            fields = dict((k, go_unquote(v)) for k, v in re.findall(r"\b(Type|Name|NameEN|Rarity): " + GO_STRING, line))
            item_id = int(re.match(r"Item\{ID: (\d+),", line).group(1))
            ways_m = re.search(r"Ways: ways\{([^}]*)\}", line)
            items[item_id] = {
                "id": item_id,
                "name": fields.get("Name", ""),
                "name_en": fields.get("NameEN", ""),
                "rarity": fields.get("Rarity", ""),
                "ways": [go_unquote(w) for w in re.findall(GO_STRING, ways_m.group(1))] if ways_m else [],
                "reserved": re.search(r"\bReserved: true\b", line) is not None,
            }
        elif line.startswith("AddItemWay{"):
            m = re.match(r"AddItemWay\{ItemID: (\d+), Way: " + GO_STRING, line)
            items[int(m.group(1))]["ways"].append(go_unquote(m.group(2)))
    return items


def read_possibilities(api_root, gacha_type):
    src = open(os.path.join(api_root, "domain/character/item_gacha.go"), encoding="utf-8").read()
    body = re.search(r"func NewItemGachaPossibilities\(.*?\n}\n", src, re.S).group(0)
    case = re.search(r"case " + gacha_type + r":(.*?)(?:\n\tcase |\n\tdefault:)", body, re.S).group(1)
    pairs = re.findall(r"\{Possibility: ([\d.]+), Value: (\w+)\}", case)
    return [(float(p), RARITY_CONST[v]) for p, v in pairs]


def tiers_for(page, items, possibilities):
    pool = sorted((it for it in items.values() if page["way"] in it["ways"] and not it["reserved"]), key=lambda it: it["id"])
    by_rarity = {}
    for it in pool:
        by_rarity.setdefault(it["rarity"], []).append(it)
    unknown = sorted(set(by_rarity) - {r for _, r in possibilities})
    if unknown:
        raise SystemExit(f"ERROR: {page['dir']}: 抽選の確率に無いレアリティのアイテムがある: {unknown}")
    if abs(sum(p for p, _ in possibilities) - 100) > 1e-9:
        raise SystemExit(f"ERROR: {page['dir']}: 確率の合計が 100 でない: {possibilities}")
    total = {}
    for p, rarity in possibilities:
        if not by_rarity.get(rarity):
            if rarity != "6_SS":
                raise SystemExit(f"ERROR: {page['dir']}: {rarity} のアイテムが無い")
            rarity = "1_D"
        total[rarity] = total.get(rarity, 0) + p
    return [(total[r], by_rarity[r]) for _, r in possibilities if r in total], len(pool)


def percent(p):
    return f"{p:g}%"


def write_page(page, tiers):
    lines = [HEAD.format(title=page["title"][0], og_title=page["og_title"][0]), f"<h2>{page['heading'][0]}</h2>\n"]
    segs = [{"tag": "h2", "ja": page["heading"][0], "en": page["heading"][1]}]
    seen = set()
    for p, its in tiers:
        lines.append(f"<section class=\"panel\">\n<h3>合計確率 : {percent(p)}</h3>\n<ul>\n")
        h3 = f"合計確率 : {percent(p)}"
        if h3 not in seen:
            seen.add(h3)
            segs.append({"tag": "h3", "ja": h3, "en": f"Total drop rate: {percent(p)}"})
        for it in its:
            if not it["name_en"]:
                raise SystemExit(f"ERROR: {page['dir']}: character_items.id {it['id']} の NameEN が空")
            lines.append(f"<li>{html.escape(it['name'], quote=False)}</li>\n")
            if it["name"] not in seen:
                seen.add(it["name"])
                segs.append({"tag": "li", "ja": html.escape(it["name"], quote=False), "en": html.escape(it["name_en"], quote=False)})
        lines.append("</ul>\n</section>\n")
    lines.append(TAIL)
    d = os.path.join(ROOT, page["dir"])
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write("".join(lines))
    segs.append({"tag": "attr:content", "ja": page["og_title"][0], "en": page["og_title"][1]})
    en = {"title": {"ja": page["title"][0], "en": page["title"][1]}, "segments": segs}
    with open(os.path.join(d, "en.json"), "w", encoding="utf-8") as f:
        json.dump(en, f, ensure_ascii=False, indent=1)
        f.write("\n")


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    api_root = sys.argv[1]
    items = read_items(api_root)
    for page in PAGES:
        tiers, count = tiers_for(page, items, read_possibilities(api_root, page["gacha_type"]))
        write_page(page, tiers)
        print(f"{page['dir']}: {count} 点 / " + " ".join(f"{percent(p)}={len(its)}" for p, its in tiers))
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts/en/build.py"), page["dir"]], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
