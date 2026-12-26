#!/usr/bin/env python3
"""Doxygen の入力ファイルのパスが ASCII だけで構成されているかを検査する。

使い方: check-input-filenames.py <Doxyfile> <Doxygen の実行基準ディレクトリ>

Doxygen の制約:
    Doxygen は INPUT_FILTER を起動する際、UTF-8 のファイル パスを連結した
    コマンド文字列を、Windows (MSVC ビルド) ではワイド文字版ではなく ANSI 版の
    _popen へそのまま渡す。C ランタイムはこのバイト列を ANSI コード ページ
    (日本語環境では CP932) として解釈するため、パスに非 ASCII 文字を含むと
    次のいずれかになる。
      - CP932 として不正なバイト列 (例: "あ", "機能仕様表") の場合は、Doxygen が
        0xC0000409 (MSYS の bash では終了コード 127) で強制終了し、
        標準出力のバッファーも失われる。
      - CP932 として解釈できるバイト列 (例: "表" は "陦ｨ" になる) の場合は、
        フィルターが文字化けしたパスを開けずに失敗し、Doxygen は空の入力として
        警告なしに処理を続ける。生成物からそのファイルの内容が欠落する。
    see: https://github.com/doxygen/doxygen/blob/Release_1_18_0/src/util.cpp#L5622-L5624
    see: https://github.com/doxygen/doxygen/blob/Release_1_18_0/src/portable.cpp#L479-L486
    see: https://learn.microsoft.com/cpp/c-runtime-library/reference/popen-wpopen

    Linux では発生しないが、Linux で通る入力が Windows で失敗しないよう、
    OS を問わず同じ条件で検査する。

入力ファイルの列挙は doxygen_input_files.py で行う。
"""

import os
import sys

# 埋め込み版 Python (._pth) はスクリプトのディレクトリを sys.path に入れないため、明示的に追加する。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from doxygen_input_files import list_input_files, parse_doxyfile


def reconfigure_stream(stream):
    # Windows の標準エラー出力は ANSI になるため、日本語のパスで UnicodeEncodeError にならないよう固定する
    try:
        stream.reconfigure(encoding="utf-8")
    except AttributeError:
        pass


def main(argv):
    reconfigure_stream(sys.stdout)
    reconfigure_stream(sys.stderr)
    if len(argv) != 3:
        print("usage: check-input-filenames.py <Doxyfile> <run-dir>", file=sys.stderr)
        return 2

    values = parse_doxyfile(argv[1])
    os.chdir(argv[2])

    # Doxygen はフィルターへ絶対パスを渡すため、実行基準ディレクトリ側の非 ASCII も対象とする。
    # 8.3 形式の短い名前では非 ASCII が隠れるため、realpath で長い形式にそろえて判定する。
    offending = sorted({
        os.path.realpath(path).replace("\\", "/")
        for path in list_input_files(values)
        if not os.path.realpath(path).isascii()
    })
    if not offending:
        return 0

    print("ERROR: Doxygen input paths must contain only ASCII characters.", file=sys.stderr)
    print("Doxygen passes input paths to INPUT_FILTER through the ANSI code page on Windows,", file=sys.stderr)
    print("so a non-ASCII path crashes Doxygen or silently drops the file content.", file=sys.stderr)
    print("Rename or exclude the following files:", file=sys.stderr)
    for path in offending:
        print("  " + path, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
