#!/usr/bin/env python3
"""配布用パッチを作る。

  python make_release.py [--version 1.0.0]

前提: build_patch.py で patch_data/strings_ja.tsv、build_font.py で patch_data/fonts/ を作っておく
（どちらもリポジトリに入れておくので、GitHub Actions ではそのまま使う）。
出力: 配布用/StealthInc2_JP_Patch_v<版>/ と 同名の .zip
  SI2JP_Patch.exe            インストーラ（installer/Installer.cs を .NET Framework 4 の csc でビルド）
  アンインストール.bat
  patch_data/strings_ja.tsv  訳文（キー<TAB>日本語。英語原文は含まない）
  patch_data/fonts/          BIZ UDPGothic の改変版（空白の幅 0・アイコン文字を除外）
  README.txt / LICENSE.txt / fonts/OFL.txt
"""
import argparse
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CSC = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
EXE = "SI2JP_Patch.exe"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="1.0.0")
    a = ap.parse_args()

    name = "StealthInc2_JP_Patch_v%s" % a.version
    out = os.path.join(ROOT, "配布用", name)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(os.path.join(out, "fonts"))
    shutil.copytree(os.path.join(ROOT, "patch_data"), os.path.join(out, "patch_data"))

    exe = os.path.join(out, EXE)
    r = subprocess.run([CSC, "/nologo", "/codepage:65001", "/optimize+", "/target:exe", "/out:" + exe,
                        os.path.join(ROOT, "installer", "Installer.cs")], capture_output=True)
    if r.returncode != 0:
        sys.exit(r.stdout.decode("cp932", "replace") + r.stderr.decode("cp932", "replace"))

    with open(os.path.join(out, "アンインストール.bat"), "w", encoding="cp932", newline="\r\n") as f:
        f.write('@echo off\r\n"%~dp0' + EXE + '" /u\r\n')
    shutil.copy(os.path.join(ROOT, "docs", "README_dist.txt"), os.path.join(out, "README.txt"))
    shutil.copy(os.path.join(ROOT, "LICENSE"), os.path.join(out, "LICENSE.txt"))
    shutil.copy(os.path.join(ROOT, "fonts", "OFL.txt"), os.path.join(out, "fonts", "OFL.txt"))

    zp = out + ".zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, names in os.walk(out):
            for nm in sorted(names):
                full = os.path.join(base, nm)
                z.write(full, os.path.join(name, os.path.relpath(full, out)))
    print("作成しました: " + zp)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
