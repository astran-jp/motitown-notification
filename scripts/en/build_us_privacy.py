#!/usr/bin/env python3
"""米国版プライバシーポリシー（英語だけのページ）を作る。

usage: build_us_privacy.py        # 引数なし。リポジトリの場所は自分の位置から決める

正本は document/legal-privacy/us-privacy/en.html の 1 本だけ（1 行目に <!-- title: ... -->、以下が本文）。
次の 2 枚は生成物で、手で編集しない（中身は同じ）:
  document/legal-privacy/us-privacy/index.html
  en/document/legal-privacy/us-privacy/index.html
外枠は、生成済みの英語版モチタン プライバシーポリシー（en/document/legal-privacy/motitan/index.html・表の CSS を含む）を借りる。
先に `build_doc.py document/legal-privacy/motitan` を済ませておく。
"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
frame = open(os.path.join(ROOT, "en/document/legal-privacy/motitan/index.html"), encoding="utf-8").read()
en = open(os.path.join(ROOT, "document/legal-privacy/us-privacy/en.html"), encoding="utf-8").read()
m = re.match(r"\s*<!--\s*title:\s*(.*?)\s*-->\s*", en, re.S)
title, body = m.group(1), en[m.end():].strip()
blocks = list(re.finditer(r'<div class="richText sd"( data-s-[0-9a-f-]+="")?>', frame))
assert len(blocks) == 2, len(blocks)
start = blocks[0].start()
end = frame.index("<!-- -->", start)
end = frame.rfind("</div>", start, end)
out = (frame[:start]
       + f'<div class="richText sd"{blocks[0].group(1) or ""}><h2 id="index_txZJqCzR">{title}</h2></div>'
       + f'<div class="richText sd"{blocks[1].group(1) or ""}>{body}</div>'
       + frame[end:])
out, n = re.subn(r'<div class="lang-switch".*?</span></div>\n?', "", out, count=1, flags=re.S)
assert n == 1
out = re.sub(r"<title>.*?</title>", f"<title>{title} | Motitown</title>", out, count=1, flags=re.S)
out = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda mm: mm.group(1) + title + mm.group(2), out, count=1)
out = re.sub(r"<!-- (?:原本|移植元):.*?-->\n?", "<!-- 米国版プライバシーポリシー（英語のみ）。正本は同じフォルダの en.html。scripts/en/build_us_privacy.py が生成（手で編集しない） -->\n", out, count=1, flags=re.S)
assert "motitan" not in out.replace("motitan@astran.jp", "").lower()
dst = os.path.join(ROOT, "document/legal-privacy/us-privacy/index.html")
open(dst, "w", encoding="utf-8").write(out)
print("wrote", dst, len(out))
en_dst = os.path.join(ROOT, "en/document/legal-privacy/us-privacy/index.html")
os.makedirs(os.path.dirname(en_dst), exist_ok=True)
open(en_dst, "w", encoding="utf-8").write(out)
print("wrote", en_dst)
