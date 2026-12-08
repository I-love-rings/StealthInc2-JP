# -*- coding: utf-8 -*-
"""Stealth Inc 2 日本語化の共通処理（パス・文字列の整形）。"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK = os.path.join(ROOT, "work")
TRANS = os.path.join(ROOT, "translation")
DEFAULT_GAME_DIR = r"D:\Amazon Games\Library\Stealth Inc 2 - A Game of Clones"
STR_REL = os.path.join("data", "strings", "eng_gbr.str")

# ゲームが読むフォント → 差し替えに使うフォント
FONT_MAP = {
    "Russo_One.ttf": "Bold",        # 本文・メニュー（サイズ 14〜50）
    "orbitron-black.ttf": "Bold",   # 見出し（サイズ 18〜34）
    "gothicb.ttf": "Bold",          # 壁の投影文字（サイズ 50）
    "profontwindows.ttf": "Regular",  # 等幅（サイズ 25）
}

# 文字列に変更を加えないキー
RAW_KEYS = {"ALL_CHARS_STRING", "CHARS_SPECIAL_PC"}

NBSP = "\u00a0"   # 見える空白（日本語版フォントでは普通の空白の幅）
BRK = " "         # 日本語版フォントでは幅 0。エンジンはここで折り返す


def is_icon(c):
    """ボタンアイコンとして使われる文字（フォントには入れない）"""
    o = ord(c)
    return (0xE000 <= o <= 0xF8FF or 0x2100 <= o <= 0x218F or 0x20BC <= o <= 0x20BE
            or 0x20D0 <= o <= 0x20FF or o in (0x2122, 0x2212, 0x25AF))


def game_str_path(game, prefer_backup=True):
    p = os.path.join(game, STR_REL)
    b = p + ".orig"
    if prefer_backup and os.path.exists(b):
        return b
    return p


# ------------------------------------------------------------ 折り返し
# 行頭に来てはいけない文字 / 行末に来てはいけない文字
NO_START = set("、。，．・：；？！ー―…‥’”）〕］｝〉》」』】々ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ!?.,:;)]}%" + NBSP)
NO_END = set("（〔［｛〈《「『【‘“([{")


def is_wide(c):
    o = ord(c)
    return (0x3000 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF or 0xFF01 <= o <= 0xFF60
            or 0x2010 <= o <= 0x2027 and c in "…‥―")


def _tokens(s):
    """折り返しの最小単位に分ける：全角は 1 文字ずつ、半角英数字のかたまり、アイコン、[XX] トークン"""
    return re.findall(r"\[[A-Za-z]+\]|[A-Za-z0-9'’\-\.%:/,]+|.", s, re.S)


def add_breaks(s):
    """日本語の訳文を、エンジンが折り返せる形にする。
    本当の空白は NBSP にし、改行してよい位置に幅 0 の空白（BRK）を入れる。"""
    s = s.replace(" ", NBSP)
    toks = _tokens(s)
    out = []
    for i, t in enumerate(toks):
        if i > 0:
            prev = toks[i - 1]
            if (t != "\n" and prev != "\n" and t[0] not in NO_START and prev[-1] not in NO_END
                    and not (prev == NBSP and False)):
                out.append(BRK)
        out.append(t)
    return "".join(out)


def english_breaks(s):
    """訳さない英語の文字列：見える空白（NBSP）＋折り返し位置（BRK）にする"""
    return s.replace(" ", NBSP + BRK)


def width(s):
    return sum(1.0 if is_wide(c) else 0.55 for c in s if c != BRK)


def _kind(c):
    o = ord(c)
    if 0x3041 <= o <= 0x309F:
        return "h"   # ひらがな
    if 0x30A0 <= o <= 0x30FF:
        return "k"   # カタカナ（ー を含む）
    if 0x4E00 <= o <= 0x9FFF or c in "々〆":
        return "j"   # 漢字
    if c.isascii() and (c.isalnum() or c in "'-.%:/"):
        return "a"
    return "p"       # 記号・句読点


def _break_cost(a, b):
    """a と b の間で行を分けるときの悪さ（大きいほど避ける）。None は分けてはいけない"""
    if a == NBSP or b == NBSP:
        return 0
    if b[0] in NO_START or a[-1] in NO_END:
        return None
    if a[-1] in "、。！？!?…":
        return 0
    ka, kb = _kind(a[-1]), _kind(b[0])
    if a.startswith("[") or b.startswith("["):
        return 0
    if ka == kb and ka in "kaj":
        return None if ka in "ka" else 12   # カタカナ語・英単語は切らない。漢字の熟語もなるべく
    if ka == "h" and kb in "jkap":
        return 1    # 助詞などの後ろ
    if ka == "h" and kb == "h":
        if b[0] in "すしらりるれろっょゃゅういきくけ":
            return 15   # 語の途中（〜です・〜から・〜しょう など）になりやすい
        return 4 if a[-1] in "はがをにでもへ" else 11
    if ka in "jk" and kb == "h":
        return 9    # 送り仮名・助詞の前
    return 4


def wrap_projection(s, maxw=8.0):
    """壁の投影文字（# 区切りの行）を作る。訳文に '#' があればそのまま使う。
    無ければ、全角 maxw 字ほどで、単語の途中を避けて行を分ける。ボタン名（[CS] など）は 1 行に置く。"""
    if "#" in s:
        return s
    toks = [t for t in _tokens(s.replace(" ", NBSP))]
    n = len(toks)
    if n == 0:
        return s
    INF = float("inf")
    best = [INF] * (n + 1)
    prev = [0] * (n + 1)
    best[0] = 0.0
    for j in range(1, n + 1):
        for i in range(j - 1, -1, -1):
            line = "".join(toks[i:j]).strip(NBSP)
            w = width(line)
            if w > maxw + 1.5 and j - i > 1:
                break
            if i > 0:
                c = _break_cost(toks[i - 1], toks[i])
                if c is None:
                    continue
            else:
                c = 0
            btn = any(t.startswith("[") for t in toks[i:j])
            if btn and j - i > 1:
                continue    # ボタン名は単独の行
            over = max(0.0, w - maxw)
            cost = best[i] + c + over * over * 20 + 3 + (maxw - w) * 0.3 if w <= maxw + 1.5 or j - i == 1 else INF
            if cost < best[j]:
                best[j], prev[j] = cost, i
    if best[n] == INF:
        return s.replace(" ", NBSP)
    lines, j = [], n
    while j > 0:
        i = prev[j]
        lines.append("".join(toks[i:j]).strip(NBSP))
        j = i
    return "#".join(reversed(lines))


def final_value(key, en, ja):
    """ゲームに入れる文字列。ja が None なら英語のまま（空白だけ整える）"""
    if key in RAW_KEYS:
        return en
    proj = key.startswith("PROJECTION")
    if ja is None:
        return en.replace(" ", NBSP) if proj else english_breaks(en)
    return wrap_projection(ja) if proj else add_breaks(ja)


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
