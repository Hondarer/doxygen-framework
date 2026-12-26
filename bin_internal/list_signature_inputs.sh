#!/bin/bash

# 省略判定の対象とする doxyfw の入力の絶対パスを、1 行に 1 つ名前順に出力する。
# 範囲はこのスクリプトだけで定義し、makefw の doxy_signature.py から参照する。
#
# ファイル追加時の列挙漏れを防ぐため、ディレクトリ単位で署名対象を定義する。
# 対象は直下の makefile、Doxyfile、doxybook2-config.json と、
# bin/、bin_internal/、templates/ 配下の全ファイル (__pycache__ だけ除外)。
# docs/、bin_test/、tests/ は生成結果に影響しないため対象外とする。

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P) || exit
doxyfw_dir=$(cd "$script_dir/.." && pwd -P) || exit

{
    for name in makefile Doxyfile doxybook2-config.json; do
        path="$doxyfw_dir/$name"
        [ -f "$path" ] && printf '%s\n' "$path"
    done
    for dir_name in bin bin_internal templates; do
        dir_path="$doxyfw_dir/$dir_name"
        if [ -d "$dir_path" ]; then
            find "$dir_path" -name __pycache__ -prune -o -type f -print
        fi
    done
} | LC_ALL=C sort
