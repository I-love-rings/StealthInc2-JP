#!/usr/bin/env python3
"""ゲームの eng_gbr.str から英語原文を取り出す → work/en_strings.json（公開しない）

  python extract_strings.py [--game ゲームフォルダ]
日本語化済みなら eng_gbr.str.orig（元のファイル）から読む。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from si2common import DEFAULT_GAME_DIR, RAW_KEYS, WORK, game_str_path, save_json  # noqa: E402
from strfile import read_str  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", default=DEFAULT_GAME_DIR)
    a = ap.parse_args()
    src = game_str_path(a.game)
    entries, trailer = read_str(src)
    os.makedirs(WORK, exist_ok=True)
    rows = [{"id": i, "key": k, "en": v} for i, (k, v) in enumerate(entries) if k not in RAW_KEYS]
    save_json(os.path.join(WORK, "en_strings.json"), rows)
    print("%s から %d 項目を取り出しました（文字一覧 %d 字）" % (src, len(rows), len(trailer)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
