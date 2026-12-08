#!/usr/bin/env python3
"""訳文から日本語版の文字列ファイルを作る。

  python build_patch.py              # patch_data/strings_ja.tsv と work/eng_gbr.str（確認用）を作る
  python build_patch.py --install    # 作ったものを自分のゲームに入れる（開発用。配布はインストーラ）
  python build_patch.py --uninstall  # 元に戻す

  patch_data/strings_ja.tsv   キー<TAB>ゲームに入れる日本語（折り返し用の空白を入れ済み）。英語原文は含まない。
                              インストーラはこれと利用者の eng_gbr.str から日本語版を組み立てる。
組み立て方（インストーラの Installer.cs と同じ）
  - TSV にあるキーは TSV の文字列に置き換える
  - TSV に無いキー（スタッフ名など英語のまま残すもの）は、空白を「NBSP＋幅 0 の空白」にする
    （日本語版フォントは半角スペースの幅が 0 のため。壁の投影文字は NBSP だけ）
  - ALL_CHARS_STRING と末尾の文字一覧に、新しく使う文字を足す（フォントの字形はこの一覧から作られる）
"""
import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from si2common import (DEFAULT_GAME_DIR, FONT_MAP, RAW_KEYS, ROOT, STR_REL, TRANS, WORK,  # noqa: E402
                       final_value, game_str_path, load_json)
from strfile import read_str, write_str  # noqa: E402

TSV = os.path.join(ROOT, "patch_data", "strings_ja.tsv")
FONT_DIR = os.path.join(ROOT, "patch_data", "fonts")


def esc(s):
    return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


def unesc(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            out.append({"n": "\n", "t": "\t", "r": "\r", "\\": "\\"}.get(n, n))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def write_tsv(ja_final):
    os.makedirs(os.path.dirname(TSV), exist_ok=True)
    with open(TSV, "w", encoding="utf-8", newline="\n") as f:
        f.write("# Stealth Inc 2 日本語化パッチ 訳文（キー<TAB>日本語）。tools/build_patch.py が作る。\n")
        for k in sorted(ja_final):
            f.write("%s\t%s\n" % (k, esc(ja_final[k])))


def read_tsv():
    d = {}
    with open(TSV, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            k, v = line.split("\t", 1)
            d[k] = unesc(v)
    return d


def assemble(entries, trailer, ja_final):
    """利用者の eng_gbr.str（entries, trailer）と TSV から日本語版を組み立てる"""
    out = []
    for k, v in entries:
        if k in RAW_KEYS:
            out.append((k, v))
        elif k in ja_final:
            out.append((k, ja_final[k]))
        else:
            out.append((k, final_value(k, v, None)))
    used = []
    seen = set()
    for k, v in out:
        if k in RAW_KEYS:
            continue
        for c in v:
            if c not in seen:
                seen.add(c)
                used.append(c)
    allc = dict(out)["ALL_CHARS_STRING"]
    add_all = "".join(c for c in used if c not in set(allc))
    add_tr = "".join(c for c in used if c not in set(trailer))
    out = [(k, v + add_all if k == "ALL_CHARS_STRING" else v) for k, v in out]
    return out, trailer + add_tr


def build(game):
    src = game_str_path(game)
    entries, trailer = read_str(src)
    ja = load_json(os.path.join(TRANS, "translation_ja.json"), {})
    en = dict(entries)
    ja_final = {k: final_value(k, en[k], v) for k, v in ja.items() if k in en and k not in RAW_KEYS}
    write_tsv(ja_final)
    ja_final = read_tsv()  # インストーラと同じく TSV から組み立てる
    out, tr = assemble(entries, trailer, ja_final)
    os.makedirs(WORK, exist_ok=True)
    dst = os.path.join(WORK, "eng_gbr.str")
    write_str(dst, out, tr)
    nchar = len(dict(out)["ALL_CHARS_STRING"])
    print("訳文 %d / %d 項目、文字一覧 %d 字 → %s" % (len(ja_final), len(entries) - len(RAW_KEYS), nchar, dst))
    print("TSV: " + TSV)
    return dst


def install(game, built):
    s = os.path.join(game, STR_REL)
    if not os.path.exists(s + ".orig"):
        shutil.copy2(s, s + ".orig")
    shutil.copy(built, s)
    for name, style in FONT_MAP.items():
        p = os.path.join(game, "data", "fonts", name)
        if not os.path.exists(p + ".orig"):
            shutil.copy2(p, p + ".orig")
        shutil.copy(os.path.join(FONT_DIR, "BIZUDPGothicSI2JP-%s.ttf" % style), p)
    print("ゲームに入れました: " + game)


def uninstall(game):
    files = [os.path.join(game, STR_REL)] + [os.path.join(game, "data", "fonts", n) for n in FONT_MAP]
    for p in files:
        if os.path.exists(p + ".orig"):
            os.replace(p + ".orig", p)
    print("元に戻しました: " + game)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", default=DEFAULT_GAME_DIR)
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    a = ap.parse_args()
    if a.uninstall:
        uninstall(a.game)
        return
    built = build(a.game)
    if a.install:
        install(a.game, built)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
