# Stealth Inc 2: A Game of Clones 日本語化パッチ（非公式）

PC 版「Stealth Inc 2: A Game of Clones」（Amazon Games 版）を日本語で表示する非公式パッチと、その翻訳・ビルド用のツールです。
ゲームの英語の文章を日本語に置き換え、フォントを BIZ UDPGothic（改変版）に差し替えます。

- ダウンロード: [Releases](../../releases/latest) の `StealthInc2_JP_Patch_v*.zip`
- 利用者向けの説明: [docs/README_dist.txt](docs/README_dist.txt)（配布 zip の README.txt）

## 使い方（要約）

1. zip を好きな場所にすべて展開する
2. ゲームを終了した状態で `SI2JP_Patch.exe` を実行し、「1」を入力して Enter（ゲームフォルダは自動で探す）
3. ゲームを起動する（言語設定は英語のまま）

元に戻すときは `アンインストール.bat`（または `SI2JP_Patch.exe` で「2」）。

このリポジトリにはゲームのデータや英語の原文は含めていません。訳文はキーごとの日本語だけで、
インストーラが利用者の PC の `eng_gbr.str` と訳文から日本語版を組み立てます。

## しくみ

| 項目 | 内容 |
|---|---|
| エンジン | Curve の独自エンジン（OpenGL、FreeType）。32 ビットの `game.exe` |
| 文章 | `data\strings\<言語>_<国>.str`。キー（ASCII）と値（UTF-32LE）の表の後に、文字の一覧が付く。`ALL_CHARS_STRING` と末尾の一覧にある文字から、起動時にフォントの字形が作られる |
| 言語 | `%LOCALAPPDATA%\Curve Digital\Stealth Inc. 2\config.ini` の `language=`（ISO 639-2 の表の番号。104 = eng）。exe が英・仏・独・伊・西・露以外を英語に戻すため、日本語は英語（`eng_gbr.str`）を置き換える方式にした |
| フォント | `data\fonts` の Russo_One（本文 14〜50）、orbitron-black（見出し）、gothicb（壁の投影文字）、profontwindows（等幅）。すべて BIZ UDPGothic に差し替える（等幅のみ Regular、ほかは Bold） |
| 折り返し | エンジンは半角スペースの位置でしか折り返さない。改変フォントは半角スペースの幅を 0 にし、訳文の改行してよい位置（禁則を守る）に半角スペースを入れる。見える空白は U+00A0。訳さない英語は空白を「U+00A0＋半角スペース」にする |
| ボタンの絵 | U+2100〜218F（ℙ ⅱ など）・U+20DA〜20DD・私用領域（U+E000〜）などの文字がボタンの絵になる。BIZ UDPGothic にはローマ数字などの字形があるので、改変フォントの cmap から外す |
| 壁の投影文字 | `PROJECTION_*`。`#` が行区切り。行をつないで 1 文として訳し、全角 7 字前後で禁則を守って `#` を入れ直す |

## フォルダ構成

```
tools/
  strfile.py          .str の読み書き
  si2common.py        共通処理（パス・折り返し・壁の文字の行分け）
  extract_strings.py  eng_gbr.str → work/en_strings.json（英語原文。公開しない）
  ollama_translate.py Ollama（PLaMo 2 Translate）で翻訳 → translation/translation_ja.json
  build_font.py       BIZ UDPGothic を改変 → patch_data/fonts/
  build_patch.py      訳文 → patch_data/strings_ja.tsv と work/eng_gbr.str（--install / --uninstall は開発用）
  make_release.py     配布 zip を作る
installer/Installer.cs   配布用インストーラ（.NET Framework 4 の csc でビルド）
patch_data/              配布 zip に入れる訳文 TSV と改変フォント
translation/             訳文・用語集・手動訳・正規化ルール・訳さないキー・表記揺れレポート
fonts/                   BIZ UDPGothic（元のフォント）と OFL.txt
docs/                    配布用 README・リリースノート
.github/workflows/release.yml  v* タグで配布 zip を作って Releases に載せる
```

## ビルド手順

```powershell
cd tools
python extract_strings.py              # 英語原文の抽出（日本語化済みなら eng_gbr.str.orig から読む）
python ollama_translate.py             # 機械翻訳（--limit 20 でお試し、--normalize-only で後処理とレポートだけ）
python build_font.py                   # 改変フォント（pip install fonttools が必要）
python build_patch.py --install        # 訳文 TSV を作り、自分のゲームに入れる（--uninstall で解除）
python make_release.py --version 1.0.0 # 配布 zip
```

表記揺れ対策:

- `translation/glossary_ja.tsv`: 用語集。英語の用語を保護トークンにしてから訳し、確定訳を入れる（大文字小文字は区別しない）
- `translation/manual_ja.json`: キー → 手動訳。最優先でモデルには送らない（メニュー・HUD・エディターの短い文言など）
- `translation/normalize_ja.tsv`: 正規表現の後処理（記号・カタカナ語の統一）
- `translation/skip_keys.txt`: 訳さないキー（スタッフクレジット、壁の記号など）
- `translation/consistency_report.txt`: カタカナ語の揺れ候補・用語集の訳語が無い訳文・英単語が残る訳文・未訳

## ライセンス

- プログラムと訳文: MIT License（[LICENSE](LICENSE)）
- フォント: [BIZ UDPGothic](https://github.com/googlefonts/morisawa-biz-ud-gothic)（Copyright 2022 The BIZ UDGothic Project Authors）、SIL Open Font License 1.1（[fonts/OFL.txt](fonts/OFL.txt)）。`patch_data/fonts/` は改変版（BIZ UDPGothic SI2JP）
