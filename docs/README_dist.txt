Stealth Inc 2: A Game of Clones 日本語化パッチ（非公式）
==============================================================

PC 版「Stealth Inc 2: A Game of Clones」（Amazon Games 版）を日本語で表示する非公式パッチです。
Amazon Games 版で動作を確認しています。

ゲームの英語の文章を日本語に置き換えます（ゲームの言語設定は英語のままで使います）。

■ 使い方
  1. この zip を好きな場所に全て展開します。
  2. ゲームを終了した状態で SI2JP_Patch.exe を実行し、「1」を入力して Enter。
     ゲームフォルダ（game.exe があるフォルダ）は自動で探します。
     見つからないときはパスを入力してください。
     （SI2JP_Patch.exe にゲームフォルダのパスを引数で渡すこともできます）
  3. ゲームを起動します。

  ※ ゲームを C:\Program Files などにインストールしている場合は、
     SI2JP_Patch.exe を右クリック →「管理者として実行」してください。
  ※ ゲームの言語を英語以外にしていると日本語になりません。英語にしてください。

■ 元に戻す（アンインストール）
  「アンインストール.bat」を実行するか、SI2JP_Patch.exe で「2」を選びます。
  インストール時に残した *.orig（元のファイル）を元の場所に戻します。
  Amazon Games アプリでゲームを修復・再インストールしても元に戻ります。

■ 変更するファイル（ゲームフォルダ内）
  data\strings\eng_gbr.str     英語の文章 → 日本語（元のファイルは eng_gbr.str.orig）
  data\fonts\Russo_One.ttf / orbitron-black.ttf / gothicb.ttf / profontwindows.ttf
                               日本語フォントに差し替え（元のファイルは *.orig）

■ しくみ
  ・patch_data\strings_ja.tsv は訳文（文章の識別名と日本語）だけのファイルです。
    インストーラは利用者の PC にある eng_gbr.str を読み、訳文で置き換えた日本語版を書き出します。
    ゲーム本体のファイルや英語の原文は、この zip には含まれていません。
  ・日本語フォントは BIZ UDPGothic をこのゲーム用に改変したもの（BIZ UDPGothic SI2JP）です。
    このゲームは半角スペースの位置でしか文章を折り返さないため、半角スペースの幅を 0 にして
    日本語の「改行してよい位置」に入れています（見える空白には U+00A0 を使います）。
    また、ボタンの絵に使われる記号（Ⅰ ⅱ ™ など）をフォントから外しています。

■ 注意
  ・訳文の多くは機械翻訳（PLaMo 2 Translate）をもとにしています。不自然な訳があります。
  ・スタッフクレジットは英語のままです。
  ・ゲームの更新で文章が変わった場合、訳の無い文章は英語のまま表示されます。
  ・非公式パッチです。権利者とは関係ありません。利用は自己責任でお願いします。

■ ライセンス
  ・パッチのプログラムと訳文: MIT License（LICENSE.txt）
  ・日本語フォント: BIZ UDPGothic（Copyright 2022 The BIZ UDGothic Project Authors）を改変。
    SIL Open Font License 1.1（fonts\OFL.txt）
    https://github.com/googlefonts/morisawa-biz-ud-gothic
