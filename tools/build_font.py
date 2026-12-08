#!/usr/bin/env python3
"""BIZ UDPGothic をゲーム用に加工する → patch_data/fonts/

  - 半角スペース（U+0020）の幅を 0 にする。エンジンは半角スペースでしか折り返さないので、
    訳文の「改行してよい位置」に幅 0 の空白を入れて日本語を折り返せるようにする（見える空白は U+00A0）。
  - ボタンアイコンとして使われる文字（U+2100〜218F の文字様記号・ローマ数字、私用領域など）を
    cmap から外す（フォントに字形があるとアイコンの代わりに文字が出るおそれがあるため）。
  - フォント名に「SI2JP」を付ける（改変版であることを示す。OFL 1.1）。
"""
import os
import sys

from fontTools.ttLib import TTFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from si2common import ROOT, is_icon  # noqa: E402

SRC = os.path.join(ROOT, "fonts")
OUT = os.path.join(ROOT, "patch_data", "fonts")


def build(style):
    f = TTFont(os.path.join(SRC, "BIZUDPGothic-%s.ttf" % style))
    cmap_tables = [t for t in f["cmap"].tables if t.isUnicode()]
    removed = set()
    for t in cmap_tables:
        for cp in list(t.cmap):
            if is_icon(chr(cp)):
                del t.cmap[cp]
                removed.add(cp)
    sp = f.getBestCmap()[0x20]
    adv, lsb = f["hmtx"][sp]
    f["hmtx"][sp] = (0, 0)
    for rec in f["name"].names:
        if rec.nameID in (1, 3, 4, 6, 16):
            s = rec.toUnicode()
            s = s.replace("BIZ UDPGothic", "BIZ UDPGothic SI2JP").replace("BIZUDPGothic", "BIZUDPGothicSI2JP")
            rec.string = s
    if "DSIG" in f:
        del f["DSIG"]
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "BIZUDPGothicSI2JP-%s.ttf" % style)
    f.save(out)
    print("%s: 空白の幅 %d→0、アイコン文字 %d 字を除外 → %s" % (style, adv, len(removed), out))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for st in ("Regular", "Bold"):
        build(st)
