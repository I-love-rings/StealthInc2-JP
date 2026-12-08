#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stealth Inc 2: A Game of Clones 日本語化 - Ollama 翻訳スクリプト（PLaMo 2 Translate 用）

work/en_strings.json（英語原文。extract_strings.py が作る）を Ollama の翻訳専用モデル
mitmul/plamo-2-translate で日本語に訳します。

出力
  work/translation_work.json      英語原文つきの作業用ファイル（公開しない）
  translation/translation_ja.json キー → 日本語 だけ（リポジトリ・配布用。英語原文を含まない）

表記揺れ対策
  1. 固有名詞フェーズ: 装備名などの「名詞だけの項目」を先に訳し、auto_glossary_ja.tsv に登録。
  2. 本文フェーズ: glossary_ja.tsv（手動・最優先）と自動用語集の英語を保護トークンにしてから訳し、
     確定済みの訳語に戻す → 同じ名詞は必ず同じ表記になる。
  3. 後処理: normalize_ja.tsv（正規表現）を全訳文に適用。
  4. レポート: consistency_report.txt（カタカナ語の揺れ、用語集の訳語が入っていない訳文、未訳）。
  manual_ja.json（キー → 訳）は常に最優先で、モデルには送りません。
  skip_keys.txt（キーの正規表現）に合う項目は訳さず英語のまま残します（スタッフ名など）。

このゲームならではの処理
  - [CS] [START] などのボタン名、ボタンアイコンの文字（U+2100〜 など）、改行は保護トークンにする。
  - 全部大文字の英文は文頭だけ大文字に直してから訳す（モデルが略語と誤解しないように）。
  - 壁の投影文字（PROJECTION_*）は '#' が行区切り。行をつないで 1 文として訳す（行分けは build_patch.py）。

使い方
  python ollama_translate.py                  # 固有名詞 → 本文 → 後処理 → レポート
  python ollama_translate.py --limit 30       # お試し
  python ollama_translate.py --only PROJECTION_ --force
  python ollama_translate.py --normalize-only # 翻訳せず後処理とレポートだけ（手修正の後など）
"""
import argparse
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from si2common import TRANS, WORK, is_icon, load_json, save_json  # noqa: E402

DEFAULT_MODEL = "mitmul/plamo-2-translate:Q4_K_M"

TOKEN_STYLES = [  # 保護トークンの形式（失敗したら次の形式で再挑戦）
    ("[[%d]]", re.compile(r"\[\[(\d+)\]\]")),
    ("{%d}", re.compile(r"\{(\d+)\}")),
    ("<%d>", re.compile(r"<(\d+)>")),
]
BTN_RE = re.compile(r"\[[A-Za-z]+\]|\(BACK\)")

# 名詞だけの項目（固有名詞フェーズで先に訳して用語集にする）
NAME_KEY_RE = re.compile(r"^(EQUIP_(?!SUBTITLE|NONE)[A-Z]+|UI_EQUIP_(INFLATE|RECLONER|PTI))$")


# ---------------------------------------------------------------- 原文の前処理
def prepare(key, en):
    """モデルに渡す形にする（壁の文字の行をつなぐ・大文字を直す）"""
    s = en
    if key.startswith("PROJECTION"):
        s = re.sub(r"\s*#\s*", " ", s).strip()
        s = re.sub(r" {2,}", " ", s)
    letters = re.sub(r"\[[A-Za-z]+\]", "", s)
    up = sum(1 for c in letters if c.isupper())
    low = sum(1 for c in letters if c.islower())
    if up >= 3 and low == 0:
        out, cap = [], True
        for tok in re.split(r"(\[[A-Za-z]+\]|\s+)", s):
            if not tok or tok.isspace() or BTN_RE.fullmatch(tok):
                out.append(tok)
                continue
            w = tok if re.search(r"\d", tok) else tok.lower()  # 1A・X-10 などはそのまま
            if re.fullmatch(r"i('m|'ll|'ve|'d)?[.,!?…]*", w):
                w = "I" + w[1:]
            if re.fullmatch(r"pti.*", w):
                w = "PTi" + w[3:]
            if cap and w[:1].isalpha():
                w = w[0].upper() + w[1:]
                cap = False
            elif cap and w[:1].isalnum():
                cap = False
            out.append(w)
            if re.search(r"[.!?…]$", tok):
                cap = True
        s = "".join(out)
    return s


# ---------------------------------------------------------------- 保護トークン
def find_protected(text):
    spans = []
    for m in BTN_RE.finditer(text):
        spans.append((m.start(), m.end(), None))
    for i, c in enumerate(text):
        if c == "\n" or is_icon(c):
            if not any(s <= i < e for s, e, _ in spans):
                spans.append((i, i + 1, None))
    spans.sort()
    return spans


def glossary_spans(text, glossary_re, glossary_map, taken):
    out = []
    if glossary_re is None:
        return out
    for m in glossary_re.finditer(text):
        s, e = m.span()
        if any(s < te and e > ts for ts, te, _ in taken):
            continue
        out.append((s, e, glossary_map[m.group(0).lower()]))
    return out


def mask(text, style, glossary_re=None, glossary_map=None):
    fmt = TOKEN_STYLES[style][0]
    spans = find_protected(text)
    spans += glossary_spans(text, glossary_re, glossary_map, spans)
    spans.sort()
    tokens, out, last = [], [], 0
    for s, e, repl in spans:
        out.append(text[last:s])
        out.append(fmt % len(tokens))
        tokens.append(text[s:e] if repl is None else repl)
        last = e
    out.append(text[last:])
    return "".join(out), tokens


def unmask(text, tokens, style):
    rx = TOKEN_STYLES[style][1]
    found = [int(x) for x in rx.findall(text)]
    if sorted(found) != list(range(len(tokens))):
        return None
    return rx.sub(lambda m: tokens[int(m.group(1))], text)


def needs_translation(text):
    masked, _ = mask(text, 0)
    return re.search(r"[A-Za-z]{2,}", TOKEN_STYLES[0][1].sub("", masked)) is not None


# ---------------------------------------------------------------- 用語集
def load_tsv(path):
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            for line in f:
                line = line.rstrip("\r\n")
                if not line or line.startswith("#") or "\t" not in line:
                    continue
                a, b = line.split("\t", 1)
                if a.strip() and b.strip():
                    rows.append((a.strip(), b.strip()))
    return rows


def build_glossary(manual_rows, auto_rows):
    """大文字小文字を区別せず、単語単位で一致させる（キーは小文字）"""
    g = {}
    for en, ja in auto_rows:
        g[en.lower()] = ja
    for en, ja in manual_rows:  # 手動用語集が優先
        g[en.lower()] = ja
    if not g:
        return None, {}
    keys = sorted(g, key=len, reverse=True)
    rx = re.compile(r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])" % "|".join(re.escape(k) for k in keys), re.I)
    return rx, g


# ---------------------------------------------------------------- Ollama
def plamo(args, text):
    prompt = ("<|plamo:op|>dataset\ntranslation\n"
              "<|plamo:op|>input lang=English\n%s\n"
              "<|plamo:op|>output lang=Japanese\n" % text)
    body = {
        "model": args.model, "prompt": prompt, "raw": True, "stream": False,
        "options": {"temperature": 0, "repeat_penalty": 1, "seed": 0,
                    "num_ctx": args.num_ctx, "num_predict": 1024, "stop": ["<|plamo:op|>"]},
    }
    req = urllib.request.Request(args.host.rstrip("/") + "/api/generate",
                                 data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=args.timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data.get("response", "").strip("\n").strip()


def translate_one(args, en, glossary_re, glossary_map):
    for style in range(len(TOKEN_STYLES)):
        masked, tokens = mask(en, style, glossary_re, glossary_map)
        if not re.search(r"[A-Za-z]{2,}", TOKEN_STYLES[style][1].sub("", masked)):
            return unmask(masked, tokens, style)
        try:
            out = plamo(args, masked)
        except Exception as ex:
            print("  ! Ollama エラー: %s" % ex, file=sys.stderr)
            time.sleep(2)
            continue
        if not out:
            continue
        res = unmask(out, tokens, style)
        if res is not None:
            return res
    return None


# ---------------------------------------------------------------- 後処理
def to_fullwidth_kana(s):
    return re.sub(r"[｡-ﾟ]+", lambda m: unicodedata.normalize("NFKC", m.group(0)), s)


def to_halfwidth_alnum(s):
    return re.sub(r"[０-９Ａ-Ｚａ-ｚ]", lambda m: chr(ord(m.group(0)) - 0xFEE0), s)


def normalize(s, rules):
    if not s:
        return s
    parts, last, out = find_protected(s), 0, []
    for st, en, _ in parts:
        out.append(("t", s[last:st]))
        out.append(("p", s[st:en]))
        last = en
    out.append(("t", s[last:]))
    res = []
    for kind, seg in out:
        if kind == "t":
            seg = to_halfwidth_alnum(to_fullwidth_kana(seg))
            for pat, rep in rules:
                seg = pat.sub(rep, seg)
        res.append(seg)
    return "".join(res)


def load_rules(path):
    """正規表現<TAB>置換文字列（置換文字列は空でもよい）"""
    rules = []
    if not os.path.exists(path):
        return rules
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if not line or line.startswith("#") or "\t" not in line:
                continue
            pat, rep = line.split("\t", 1)
            if not pat:
                continue
            try:
                rules.append((re.compile(pat), rep.replace("\\t", "\t")))
            except re.error as ex:
                print("normalize_ja.tsv の正規表現エラー: %s (%s)" % (pat, ex), file=sys.stderr)
    return rules


def load_skip(path):
    rx = []
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    rx.append(re.compile(line))
    return rx


# ---------------------------------------------------------------- レポート
KATA_RE = re.compile(r"[ァ-ヺー・･]{3,}")


def kata_key(w):
    w = w.replace("・", "").replace("･", "").replace("ー", "")
    for a, b in (("ヴァ", "バ"), ("ヴィ", "ビ"), ("ヴェ", "ベ"), ("ヴォ", "ボ"), ("ヴ", "ブ"),
                 ("ティ", "テ"), ("ディ", "デ"), ("ウィ", "ウイ"), ("ウェ", "ウエ"), ("ッ", "")):
        w = w.replace(a, b)
    return w


def report(data, glossary_re, glossary_map, path):
    lines = []
    groups = {}
    for r in data:
        for w in KATA_RE.findall(r.get("ja") or ""):
            groups.setdefault(kata_key(w), {}).setdefault(w, []).append(r["key"])
    var = [(k, v) for k, v in groups.items() if len(v) > 1]
    lines.append("■ カタカナ語の表記揺れ候補（%d 組）" % len(var))
    lines.append("   ※ normalize_ja.tsv に「揺れた表記<TAB>正しい表記」を追加すると一括統一できます")
    for _, v in sorted(var, key=lambda x: -sum(len(k) for k in x[1].values())):
        lines.append("  " + " / ".join("%s(%d件)" % (w, len(keys)) for w, keys in
                                       sorted(v.items(), key=lambda x: -len(x[1]))))
        for w, keys in v.items():
            lines.append("      %s: %s" % (w, ", ".join(keys[:5]) + (" …" if len(keys) > 5 else "")))
    miss = []
    if glossary_re is not None:
        for r in data:
            ja = r.get("ja") or ""
            if not ja or r.get("manual") or r.get("skip"):
                continue
            for m in glossary_re.finditer(r["src"]):
                want = glossary_map[m.group(0).lower()]
                if want not in ja:
                    miss.append("  %s : 「%s」→「%s」がない : %s" % (r["key"], m.group(0), want, ja.replace("\n", " ")[:80]))
                    break
    lines.append("")
    lines.append("■ 用語集の訳語が使われていない訳文（%d 件）" % len(miss))
    lines += miss
    left = []
    for r in data:
        ja = r.get("ja") or ""
        if ja and not r.get("skip"):
            plain = BTN_RE.sub("", ja)
            if re.search(r"[A-Za-z]{4,}", plain) and not re.fullmatch(r"[\x00-\x7f ]*", plain):
                left.append("  %s : %s" % (r["key"], ja.replace("\n", " ")[:80]))
    lines.append("")
    lines.append("■ 英単語が残っている訳文（%d 件。PTi などの固有名詞なら問題なし）" % len(left))
    lines += left
    untr = [r for r in data if r["en"] and not r.get("ja") and not r.get("skip")]
    lines.append("")
    lines.append("■ 未訳（%d 件）" % len(untr))
    lines += ["  %s : %s" % (r["key"], r["en"].replace("\n", " ")[:80]) for r in untr]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return len(var), len(miss), len(untr)


def save_auto_glossary(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        f.write("# 自動用語集（固有名詞フェーズで生成）。直接編集してOK。\n")
        f.write("# 手動で確定させたい語は glossary_ja.tsv に書くと、こちらより優先されます。\n")
        for en, ja in sorted(rows.items()):
            f.write("%s\t%s\n" % (en, ja))


def export(data, path):
    """キー → 日本語 だけを書き出す（英語原文は含めない）"""
    out = {r["key"]: r["ja"] for r in data if r.get("ja") and not r.get("skip")}
    save_json(path, out)
    return len(out)


# ---------------------------------------------------------------- メイン
def main():
    ap = argparse.ArgumentParser(description="Ollama (PLaMo 2 Translate) で Stealth Inc 2 を日本語化")
    ap.add_argument("--src", default=os.path.join(WORK, "en_strings.json"))
    ap.add_argument("--work", default=os.path.join(WORK, "translation_work.json"))
    ap.add_argument("--out", default=os.path.join(TRANS, "translation_ja.json"))
    ap.add_argument("--glossary", default=os.path.join(TRANS, "glossary_ja.tsv"))
    ap.add_argument("--auto-glossary", default=os.path.join(TRANS, "auto_glossary_ja.tsv"))
    ap.add_argument("--manual", default=os.path.join(TRANS, "manual_ja.json"))
    ap.add_argument("--normalize", default=os.path.join(TRANS, "normalize_ja.tsv"))
    ap.add_argument("--skip", default=os.path.join(TRANS, "skip_keys.txt"))
    ap.add_argument("--report", default=os.path.join(TRANS, "consistency_report.txt"))
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--host", default=os.environ.get("OLLAMA_HOST", "http://localhost:11434"))
    ap.add_argument("--num-ctx", type=int, default=2048)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--only", default=None, help="このキー接頭辞の項目だけ処理（例: PROJECTION_）")
    ap.add_argument("--force", action="store_true", help="訳済み項目も再翻訳")
    ap.add_argument("--limit", type=int, default=0, help="処理する最大項目数（お試し用）")
    ap.add_argument("--skip-names", action="store_true", help="固有名詞フェーズを飛ばす")
    ap.add_argument("--normalize-only", action="store_true", help="翻訳せず後処理とレポートだけ行う")
    args = ap.parse_args()
    if not args.host.startswith("http"):
        args.host = "http://" + args.host

    src = load_json(args.src)
    if src is None:
        sys.exit("%s がありません。先に extract_strings.py を実行してください。" % args.src)
    existing = {}
    for it in load_json(args.work, []) or []:
        if it.get("ja") and it.get("mt"):
            existing[it["key"]] = it["mt"]
    manual = {k: v for k, v in (load_json(args.manual, {}) or {}).items() if not k.startswith("_") and v}
    skip_rx = load_skip(args.skip)

    data = []
    for it in src:
        r = {"id": it["id"], "key": it["key"], "en": it["en"], "src": prepare(it["key"], it["en"]),
             "mt": existing.get(it["key"], "")}
        if any(x.search(r["key"]) for x in skip_rx) or not needs_translation(r["src"]):
            r["skip"] = True
        r["ja"] = r["mt"]
        if r["key"] in manual:
            r["ja"] = manual[r["key"]]
            r["manual"] = True
            r.pop("skip", None)
        data.append(r)

    manual_gl = load_tsv(args.glossary)
    manual_gl_lower = {en.lower() for en, _ in manual_gl}
    auto_gl = dict(load_tsv(args.auto_glossary))
    rules = load_rules(args.normalize)

    def target(r):
        return (not r.get("manual") and not r.get("skip") and (args.force or not r["mt"])
                and (args.only is None or r["key"].startswith(args.only)))

    count = [0]

    def run_phase(name, rows, glossary_re, glossary_map, on_done=None):
        if args.limit:
            rows = rows[:max(0, args.limit - count[0])]
        if not rows:
            return []
        print("\n== %s: %d 件 ==" % (name, len(rows)))
        failed, t0 = [], time.time()
        for i, r in enumerate(rows, 1):
            ja = translate_one(args, r["src"], glossary_re, glossary_map)
            if ja is None:
                failed.append(r)
            else:
                r["mt"] = r["ja"] = normalize(ja, rules)
                if on_done:
                    on_done(r)
            count[0] += 1
            if i % 10 == 0 or i == len(rows):
                save_json(args.work, data)
                el = time.time() - t0
                print("  [%d/%d] 失敗 %d / 経過 %ds / 残り約 %ds" % (i, len(rows), len(failed), el, el / i * (len(rows) - i)),
                      flush=True)
        return failed

    failed = []
    if not args.normalize_only:
        print("モデル: %s / 全 %d 項目 / 訳済み %d / 訳さない %d" % (
            args.model, len(data), sum(1 for r in data if r["ja"]), sum(1 for r in data if r.get("skip"))))
        if not args.skip_names:
            names = [r for r in data if target(r) and NAME_KEY_RE.match(r["key"])]
            mre, mmap = build_glossary(manual_gl, [])

            def add_auto(r):
                en = r["src"].strip()
                if len(en) >= 3 and en.lower() not in manual_gl_lower:
                    auto_gl[en] = r["ja"].strip()
            failed += run_phase("固有名詞フェーズ", names, mre, mmap, add_auto)
            for r in data:
                en = r["src"].strip()
                if (NAME_KEY_RE.match(r["key"]) and r.get("ja") and len(en) >= 3
                        and en.lower() not in manual_gl_lower and en not in auto_gl):
                    auto_gl[en] = r["ja"].strip()
            save_auto_glossary(args.auto_glossary, auto_gl)

        gre, gmap = build_glossary(manual_gl, list(auto_gl.items()))
        body = [r for r in data if target(r) and r not in failed and not NAME_KEY_RE.match(r["key"])]
        failed += run_phase("本文フェーズ", body, gre, gmap)
    else:
        gre, gmap = build_glossary(manual_gl, list(auto_gl.items()))

    for r in data:
        if r.get("ja") and not r.get("manual"):
            r["ja"] = normalize(r["ja"], rules)
    save_json(args.work, data)
    n = export(data, args.out)

    v, m, u = report(data, gre, gmap, args.report)
    print("\n保存しました: %s（%d 項目）" % (args.out, n))
    print("表記揺れ候補 %d 組 / 用語不一致 %d 件 / 未訳 %d 件 → %s" % (v, m, u, args.report))
    if failed:
        p = os.path.join(WORK, "translation_failed.txt")
        with open(p, "w", encoding="utf-8") as f:
            for r in failed:
                f.write("%s\t%s\n" % (r["key"], r["src"].replace("\n", "\\n")))
        print("翻訳できなかった %d 件: %s（再実行で再挑戦、または manual_ja.json で補う）" % (len(failed), p))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
