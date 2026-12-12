#!/usr/bin/env python3
"""日本語のお知らせ一覧 index.html から英語一覧 en/index.html を生成する。

usage: build_list.py

- 英語版 en/{dir}/index.html があるお知らせだけをカードにする(訳していないものは載せない)
- カードのタイトルは {dir}/en.json の list_title.en(無ければ title.en)
- サムネイルは日本語版と同じ assets/notice-{N}.webp。en/assets/ に同名ファイルがあればそちら(英語版バナー)
- 先頭 2 件は loading="lazy" なし、3 件目以降は付ける(日本語版と同じ)
- 英語版の無いお知らせ(数字ディレクトリと Notification/{N})には en/{dir}/index.html として日本語ページへの転送を置く。
  BE が英語ユーザーの URL を機械的に /en/{N} に読み替えるため、404 にしないための受け皿(一覧には載せない)
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract import ROOT, JA  # noqa: E402

SITE = "https://motitown.com/notification"
CARD = re.compile(r'<a class="sd appear"[^>]*href="([^"]*)"[^>]*>.*?</a>', re.S)
HEAD = {"お知らせ｜モチタウン": "Announcements | Motitown", "お知らせ": "Announcements"}
# 一覧に載せる外部ページ(ブログ記事など)。英語版が無いのでリンク先はそのまま、タイトルだけ英語にする。
# サムネイルは en/assets/ に同名の英語版があればそちら
EXTERNAL = {
    "https://motitown.com/blog/release-13-4-0-wordbook/": "v13.4.0 Update<br/>Community Word Lists &amp; Word Flip Notes",
    "https://motitown.com/blog/release-13-4-0-talk/": "v13.4.0 Update<br/>More Natural Talk &amp; MotiBear Teacher",
    "https://motitown.com/blog/release-13-4-0-town/": "v13.4.0 Update<br/>Walkable 3D MotiTown &amp; Word Race",
    "https://motitown.com/blog/release-13-3-0/": "v13.3.0 Update<br/>Wordbook Sharing, iPad &amp; Christmas Event",
    "https://motitown.com/blog/release-13-2-0/": "v13.2.0 Update<br/>Other Meanings, Phrase Park &amp; Shop",
    "https://motitown.com/blog/release-13-1-0/": "v13.1.0 Update<br/>Word Park, Shadowing &amp; Circle",
    "https://motitown.com/blog/release-13-0-0/": "v13.0.0 Update<br/>Word Army, Text Talk &amp; 6-Language Dictionary",
    "https://motitown.com/blog/release-12-2-0/": "v12.2.0 Update<br/>Videos &amp; MotiTan Dictionary",
    "https://motitown.com/blog/release-12-1-0/": "v12.1.0 Update<br/>Wordbooks from Photos",
}


FALLBACK_MARK = "<!-- fallback: redirect to ja -->"


def is_translated(d):
    p = os.path.join(ROOT, "en", d, "index.html")
    return os.path.isfile(p) and FALLBACK_MARK not in open(p, encoding="utf-8").read(2000)


SKIP_DIRS = {"en", "assets", "scripts", "sql", "node_modules", ".git", ".claude", ".github"}


def page_dirs():
    """日本語ページ(index.html を持つディレクトリ)をルートからの相対パスで列挙する。
    お知らせ(数字・Notification/{N})だけでなく、アプリが開く information/ document/ なども含む。"""
    out = []
    for cur, dirs, files in os.walk(ROOT):
        rel = os.path.relpath(cur, ROOT).replace(os.sep, "/")
        if rel == ".":
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            continue
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")]
        # 旧来の英語版置き場(information/en/… など)は日本語ページではない
        if "/en/" in f"/{rel}/":
            continue
        if "index.html" in files:
            out.append(rel)
    return sorted(out)


def write_fallbacks():
    """英語版の無いページに、日本語ページへ転送する en/{dir}/index.html を置く。
    アプリは表示言語が英語のとき、お知らせサイトのどの URL も /en/ を付けて開くので、
    英語版の無いページでも 404 にならないようにする。"""
    n = 0
    for d in page_dirs():
        if not os.path.isfile(os.path.join(ROOT, d, "index.html")) or is_translated(d):
            continue
        write_fallback(d)
        n += 1
    return n


def write_fallback(d):
    target = f"/{d}/"
    # meta refresh はクエリを落とす。アプリが付けるクエリ(note キャンペーンの user_id など)を日本語ページへ引き継ぐため、
    # 先にスクリプトで転送する。転送先は motitown.com 配下への書き換えを受ける <a> の href から取る
    html = (f'<!DOCTYPE html>{FALLBACK_MARK}\n<html lang="ja"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
            f'<meta http-equiv="refresh" content="0; url={target}"><link rel="canonical" href="{SITE}{target}">'
            f'<title>Redirecting…</title></head><body><a href="{target}">{SITE}{target}</a>'
            f'<script>location.replace(document.querySelector("a").getAttribute("href")+location.search+location.hash)</script></body></html>\n')
    os.makedirs(os.path.join(ROOT, "en", d), exist_ok=True)
    open(os.path.join(ROOT, "en", d, "index.html"), "w", encoding="utf-8").write(html)


def sync_thumb(d, card):
    import hashlib
    m = re.search(r'<img[^>]*src="([^"]+)"', card)
    if not m:
        return
    thumb_path = os.path.join(ROOT, m.group(1))
    if not os.path.isfile(thumb_path):
        return
    en_dir = os.path.join(ROOT, "en", d)
    ja_assets = os.path.join(ROOT, d, "assets")
    names = os.listdir(en_dir) if os.path.isdir(en_dir) else []
    # 番号付きお知らせのサムネイルはヘッダー画像から作られているので、英語ヘッダーがあれば常にそこから作り直す
    # 一覧専用画像 list.* があればそれを優先(記事ヘッダーが縦長・文字入りのとき用)。無ければ英語ヘッダーから作る
    header = [n for n in names if n.startswith("list.")] or [n for n in names if n.startswith("header.")]
    if d.isdigit() and header:
        names = header[:1]
    for name in names:
        ja = os.path.join(ja_assets, name)
        if name in ("index.html", "en.json") or not os.path.isfile(ja):
            continue
        same = hashlib.md5(open(ja, "rb").read()).digest() == hashlib.md5(open(thumb_path, "rb").read()).digest()
        if not same and not (d.isdigit() and (name.startswith("header.") or name.startswith("list."))):
            continue
        try:
            from PIL import Image
        except ImportError:
            print(f"  注意: {d} のサムネイルは英語版から作り直すべきだが Pillow が無い(pip install pillow した python3 で実行する)")
            return
        im = Image.open(os.path.join(en_dir, name)).convert("RGB")
        im = im.resize((900, int(im.height * 900 / im.width)), Image.LANCZOS)
        os.makedirs(os.path.join(ROOT, "en", "assets"), exist_ok=True)
        im.save(os.path.join(ROOT, "en", "assets", os.path.basename(thumb_path)), quality=75)
        print(f"  サムネイル更新: en/assets/{os.path.basename(thumb_path)} ← en/{d}/{name}")
        return


PUBLIC_SITE = "https://motitown.com/notification"  # 2026-09-24 からのユーザー向けドメイン(SITE を同じパスで中継)


def dir_of(href):
    sites = r"(?:" + re.escape(SITE) + r"|" + re.escape(PUBLIC_SITE) + r")"
    m = re.match(sites + r"/(\d+)/?$", href) or re.match(r"/(\d+)/?$", href)
    if m:
        return m.group(1)
    m = re.match(r"(?:" + sites + r")?/(Notification/\d+)/?$", href)
    return m.group(1) if m else None


def main():
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    cards = list(CARD.finditer(idx))
    if not cards:
        print("ERROR: index.html にカードが無い")
        return 1
    kept, dropped = [], []
    for m in cards:
        if m.group(1) in EXTERNAL:
            card = m.group(0)
            ps = list(re.finditer(r"<p[^>]*>(.*?)</p>", card, re.S))
            if len(ps) < 2:
                print(f"ERROR: カードの形が想定外 {m.group(1)}")
                return 1
            card = card[: ps[1].start(1)] + EXTERNAL[m.group(1)] + card[ps[1].end(1) :]
            def ext_thumb(im):
                name = os.path.basename(im.group(1))
                local = os.path.isfile(os.path.join(ROOT, "en", "assets", name))
                return im.group(0).replace(im.group(1), ("assets/" if local else "../assets/") + name)
            card = re.sub(r'<img[^>]*src="([^"]+)"', ext_thumb, card, count=1)
            kept.append(card.replace(' loading="lazy"', ""))
            continue
        d = dir_of(m.group(1))
        if not (d and is_translated(d)):
            dropped.append(m.group(1))
            continue
        tr = json.load(open(os.path.join(ROOT, d, "en.json"), encoding="utf-8"))
        title = (tr.get("list_title") or {}).get("en") or tr["title"]["en"]
        card = m.group(0)
        card = card.replace(f'href="{m.group(1)}"', f'href="/en/{d}/"', 1)
        # タイトルは 2 つ目の <p>
        ps = list(re.finditer(r"<p[^>]*>(.*?)</p>", card, re.S))
        if len(ps) < 2:
            print(f"ERROR: カードの形が想定外 {m.group(1)}")
            return 1
        p = ps[1]
        card = card[: p.start(1)] + title + card[p.end(1) :]
        # サムネイル: 日本語版サムネイルが en/{dir}/ で差し替えた画像と同じ画像なら、英語版から作り直す
        sync_thumb(d, card)
        def thumb(im):
            name = os.path.basename(im.group(1))
            local = os.path.isfile(os.path.join(ROOT, "en", "assets", name))
            return im.group(0).replace(im.group(1), ("assets/" if local else "../assets/") + name)
        card = re.sub(r'<img[^>]*src="([^"]+)"', thumb, card, count=1)
        card = card.replace(' loading="lazy"', "")
        kept.append(card)
    if not kept:
        print("ERROR: 英語版のあるお知らせが 1 件も無い")
        return 1
    for i in range(2, len(kept)):
        kept[i] = kept[i].replace("<img ", '<img loading="lazy" ', 1)

    out = idx[: cards[0].start()] + "".join(kept) + idx[cards[-1].end() :]
    for ja, en in sorted(HEAD.items(), key=lambda kv: -len(kv[0])):
        out = out.replace(f">{ja}<", f">{en}<").replace(f'content="{ja}"', f'content="{en}"')
    out = out.replace('lang="ja"', 'lang="en"', 1)
    out = out.replace("family=Noto+Sans+JP", "family=Noto+Sans").replace('"Noto Sans JP"', '"Noto Sans"').replace("'Noto Sans JP'", "'Noto Sans'")
    out = out.replace(f'href="{SITE}/"', f'href="{SITE}/en/"').replace(f'content="{SITE}/"', f'content="{SITE}/en/"')
    out = re.sub(r'((?:href|src)=")(?!https?:|/|#|data:|\.\./|assets/)', lambda m: m.group(1) + "../", out)
    # CSS の背景画像(<img> ではなく ::before でサムネイルを出しているカード)も、英語版が en/assets/ に
    # あればそちらを、無ければ日本語版の ../assets/ を参照する
    def bg(m):
        name = m.group(2)
        local = os.path.isfile(os.path.join(ROOT, "en", "assets", name))
        return m.group(1) + ("assets/" if local else "../assets/") + name
    out = re.sub(r'(url\(["\']?)assets/([^)"\']+)', bg, out)
    os.makedirs(os.path.join(ROOT, "en"), exist_ok=True)
    open(os.path.join(ROOT, "en", "index.html"), "w", encoding="utf-8").write(out)
    body = re.sub(r"<!--.*?-->|<style.*?</style>|<script.*?</script>", "", out, flags=re.S)
    left = re.findall(r"[぀-ヿ一-鿿][^<\"]{0,30}", body)
    fb = write_fallbacks()
    print(f"en/index.html: カード {len(kept)} 件(英語版なしで除外 {len(dropped)} 件)。日本語ページへの転送 {fb} 件。残った日本語 {len(left)} 箇所" + (f" 例: {left[:5]}" if left else ""))
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
