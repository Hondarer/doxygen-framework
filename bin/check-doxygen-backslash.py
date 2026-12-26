#!/usr/bin/env python3
"""
Doxygen コメント内の、バックスラッシュのために表示が崩れる記載の検出ツール

機能:
  - Doxygen コメント (/** ... */, /*! ... */, ///, //!) の本文とコード スパンを走査
  - バックスラッシュの直後の引用符 (\\") を検出し、行番号つきで報告
  - 末尾のバックスラッシュが奇数個のコード スパンを検出し、行番号つきで報告
  - 対象のパスを指定した場合は、検出すると終了コード 1 を返す
  - --doxyfile を指定した場合は、Doxygen が読むファイルを検査し、Doxygen の警告と同じ形式で出力して、
    検出しても終了コード 0 を返す (make doxy から使う)

背景:
  Doxygen 1.12.0 以降では、コード スパンの末尾へ内部コマンド \\endiskip を挿入する。
  コード スパンの末尾が奇数個のバックスラッシュだと、直後の \\endiskip の先頭の \\ と
  結合してエスケープされたバックスラッシュと文字列 endiskip として出力へ漏れる。

  Doxygen は、引用符から次の引用符までをひとまとまりの引用文として読むが、直前がバックスラッシュの
  引用符は、引用文の終わりと見なさないことがある。その場合は、さらに後ろの引用符までを取り込み、
  間にあるコード スパンやコマンドが文字のまま表示される。後ろに引用符がなければ正しく表示されるが、
  リンクなどから変換した HTML の引用符でも崩れるため、後ろの記載によらず報告する。
  see: https://github.com/doxygen/doxygen/blob/Release_1_17_0/src/markdown.cpp (processQuoted、escapeSpecialChars)
  see: https://github.com/doxygen/doxygen/blob/Release_1_17_0/src/doctokenizer.l (WORD1)
"""

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin_internal"))

from doxygen_input_files import list_input_files, parse_doxyfile


sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")


SOURCE_EXTENSIONS = {
    ".c",
    ".cc",
    ".cpp",
    ".cxx",
    ".h",
    ".hh",
    ".hpp",
}

SKIP_DIRS = {
    ".git",
    ".vs",
    "bin",
    "Debug",
    "Release",
    "node_modules",
    "obj",
    "pages",
}

# 中の記載がそのまま扱われ、\" を書いても表示が崩れないコマンドと、その終わりのコマンド。
# Doxygen 1.17.0 の表示で確かめた。
VERBATIM_COMMANDS = {
    "startuml": "enduml",
    **{
        name: "end" + name for name in (
            "code", "verbatim", "mermaid", "dot", "msc",
            "htmlonly", "latexonly", "xmlonly", "docbookonly", "manonly", "rtfonly",
        )
    },
}
VERBATIM_PAIRS = [
    *((rf"{start}(?![A-Za-z0-9_])", rf"{end}(?![A-Za-z0-9_])") for start, end in VERBATIM_COMMANDS.items()),
    (r"f\[", r"f\]"),
    (r"f\{", r"f\}"),
]
# 行の先頭から始まり、後の行で終わるブロック。
BLOCK_START_RES = [
    (re.compile(rf"^\s*[@\\]{start}"), re.compile(rf"[@\\]{end}")) for start, end in VERBATIM_PAIRS
]
FENCE_RE = re.compile(r"^\s*(~~~+|```+)")
# 段落の中のコード スパン、または始まりと終わりがそろったコマンド。
# コード スパンの中に書いたコマンドの名前を始まりと見なさないよう、コード スパンを先に調べる。
IN_PARAGRAPH = r"(?:(?!\n[ \t]*\n).)*?"
SPAN_OR_VERBATIM_RE = re.compile(
    rf"(?P<span>(?<!`)(?P<ticks>`+)(?!`){IN_PARAGRAPH}(?<!`)(?P=ticks)(?!`))|"
    + "|".join(
        rf"[@\\]{start}{IN_PARAGRAPH}[@\\]{end}"
        for start, end in [*VERBATIM_PAIRS, (r"f\$", r"f\$"), (r"f\(", r"f\)")]
    ),
    re.DOTALL,
)

ODD_TRAILING_BACKSLASHES = "コード スパンの末尾のバックスラッシュが奇数個です"
QUOTE_AFTER_BACKSLASH = "コメントの \\\" は後ろの記法の表示を崩します。' を使うか、引用符を外してください"


@dataclass(frozen=True)
class Issue:
    """検出した 1 件を表します。"""

    line_number: int
    reason: str
    text: str


def is_source_file(path):
    """チェック対象のソース ファイルかどうかを返します。"""
    return path.is_file() and path.suffix in SOURCE_EXTENSIONS


def is_generated_doxybook2_dir(root_path):
    """Doxybook2 の生成物ディレクトリ配下かどうかを返します。"""
    parts = root_path.parts
    for idx, part in enumerate(parts):
        if part == "docs" and idx + 1 < len(parts) and parts[idx + 1].startswith("doxybook2"):
            return True
    return False


def filesystem_files(paths):
    """ファイル システムからチェック対象ファイルを列挙します。"""
    files = []
    for path in paths:
        if path.is_file():
            if is_source_file(path):
                files.append(path)
            continue

        if not path.is_dir():
            continue

        for root, dirs, filenames in os.walk(path):
            dirs[:] = [name for name in sorted(dirs) if name not in SKIP_DIRS]
            root_path = Path(root)
            if is_generated_doxybook2_dir(root_path):
                continue

            for filename in sorted(filenames):
                candidate = root_path / filename
                if is_source_file(candidate):
                    files.append(candidate)

    return files


def collect_files(paths):
    """チェック対象ファイルを重複なしで列挙します。"""
    return sorted(set(filesystem_files(paths)))


def strip_block_comment_line(line_text, is_first, is_last):
    """ブロック コメント内の 1 行から外枠記号を除いた本文を返します。"""
    text = line_text
    if is_first:
        if text.startswith("/**<") or text.startswith("/*!<"):
            text = text[4:]
        elif text.startswith("/**") or text.startswith("/*!"):
            text = text[3:]
    if is_last:
        if text.endswith("*/"):
            text = text[:-2]
    if not is_first:
        match = re.match(r"^[ \t]*\*(?!/)", text)
        if match:
            text = text[match.end():]
    return text


def strip_line_comment(line_text):
    """行コメント (///, //!) から先頭のコメント記号を除いた本文を返します。"""
    if line_text.startswith("///<") or line_text.startswith("//!<"):
        return line_text[4:]
    if line_text.startswith("///") or line_text.startswith("//!"):
        return line_text[3:]
    return line_text


def extract_doxygen_blocks(text):
    """C/C++ ソース文字列から Doxygen コメント ブロックの行リストを抽出します。

    各要素は (line_number, body_text) のリストです。
    文字列リテラルや非 Doxygen コメント内の `/**` 等は無視します。
    """
    blocks = []
    n = len(text)
    i = 0
    line_num = 1
    pending_line_block = []

    def flush_line_block():
        nonlocal pending_line_block
        if pending_line_block:
            blocks.append(pending_line_block)
            pending_line_block = []

    while i < n:
        ch = text[i]

        # 文字列・文字リテラルをスキップする
        if ch in ('"', "'"):
            flush_line_block()
            quote = ch
            i += 1
            while i < n:
                c = text[i]
                if c == "\\":
                    if i + 1 < n:
                        if text[i + 1] == "\n":
                            line_num += 1
                        i += 2
                    else:
                        i += 1
                    continue
                if c == "\n":
                    line_num += 1
                    i += 1
                    break
                if c == quote:
                    i += 1
                    break
                i += 1
            continue

        # 行コメントを処理する
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            end = text.find("\n", i)
            if end == -1:
                end = n
            comment_line = text[i:end]
            is_doxy_line = (
                comment_line.startswith("//!")
                or (comment_line.startswith("///") and not comment_line.startswith("////"))
            )
            if is_doxy_line:
                pending_line_block.append((line_num, strip_line_comment(comment_line)))
            else:
                flush_line_block()
            if end < n:
                line_num += 1
                i = end + 1
            else:
                i = n
            continue

        # ブロック コメントを処理する
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            flush_line_block()
            end = text.find("*/", i + 2)
            if end == -1:
                end = n
                raw_comment = text[i:end]
                next_i = n
            else:
                raw_comment = text[i : end + 2]
                next_i = end + 2

            is_doxy_block = (
                (raw_comment.startswith("/**") and raw_comment != "/**/")
                or raw_comment.startswith("/*!")
            )
            raw_lines = raw_comment.split("\n")
            if is_doxy_block:
                block = []
                for idx, raw_line in enumerate(raw_lines):
                    body = strip_block_comment_line(
                        raw_line,
                        is_first=(idx == 0),
                        is_last=(idx == len(raw_lines) - 1 and end != n),
                    )
                    block.append((line_num + idx, body))
                blocks.append(block)

            line_num += len(raw_lines) - 1
            i = next_i
            continue

        if ch == "\n":
            line_num += 1
            i += 1
            # 空行を挟むと /// ブロックは分かれるが、先頭の空白行だけでは継続を許す
            # ただし次の非空白文字が // でなければ flush する
            j = i
            while j < n and text[j] in (" ", "\t"):
                j += 1
            if j >= n or not text.startswith("//", j):
                flush_line_block()
            continue

        if ch not in (" ", "\t", "\r"):
            flush_line_block()
        i += 1

    flush_line_block()
    return blocks


def filter_non_prose_lines(block):
    """コード、図、数式などの、中の記載がそのまま扱われる部分を空白に置き換えます。"""
    lines = []
    end_re = None
    fence_char = None
    fence_len = 0

    for _, text in block:
        if end_re is not None:
            if end_re.search(text):
                end_re = None
            lines.append("")
            continue

        if fence_char is not None:
            stripped = text.lstrip()
            if stripped.startswith(fence_char * fence_len) and stripped.strip(fence_char + " \t") == "":
                fence_char = None
                fence_len = 0
            lines.append("")
            continue

        for start_re, candidate_end_re in BLOCK_START_RES:
            match = start_re.match(text)
            # 同じ行で終わる場合は、後ろの本文を残すため、下の置き換えに任せる。
            if match and not candidate_end_re.search(text, match.end()):
                end_re = candidate_end_re
                break
        if end_re is not None:
            lines.append("")
            continue

        fence_match = FENCE_RE.match(text)
        if fence_match:
            fence = fence_match.group(1)
            fence_char = fence[0]
            fence_len = len(fence)
            lines.append("")
            continue

        lines.append(text)

    masked = SPAN_OR_VERBATIM_RE.sub(
        lambda match: match[0] if match["span"] else re.sub(r"[^\n]", " ", match[0]), "\n".join(lines))
    return [(line_no, text) for (line_no, _), text in zip(block, masked.split("\n"))]


def normalize_code_span_content(content, delim_len):
    """CommonMark の複数バッククォート空白除去に合わせてコード スパンの中身を返します。"""
    if (
        delim_len >= 2
        and len(content) >= 2
        and content[0] == " "
        and content[-1] == " "
        and content.strip(" ") != ""
    ):
        return content[1:-1]
    return content


def has_odd_trailing_backslashes(content):
    """文字列末尾の連続バックスラッシュが奇数個かどうかを返します。"""
    trailing = len(content) - len(content.rstrip("\\"))
    return (trailing % 2) == 1


def scan_paragraph(chars_with_lines):
    """1 つの段落 (文字と行番号の並び) から、末尾のバックスラッシュが奇数個のコード スパンを検出します。"""
    issues = []
    n = len(chars_with_lines)
    i = 0

    while i < n:
        ch, start_line = chars_with_lines[i]
        if ch == "\\":
            if i + 1 < n and chars_with_lines[i + 1][0] in ("\\", "`"):
                i += 2
            else:
                i += 1
            continue

        if ch != "`":
            i += 1
            continue

        # 開きバッククォート列の長さを数える
        j = i
        while j < n and chars_with_lines[j][0] == "`":
            j += 1
        delim_len = j - i

        # 同じ長さの閉じバッククォート列を探す
        k = j
        found_close = False
        while k < n:
            if chars_with_lines[k][0] != "`":
                k += 1
                continue
            m = k
            while m < n and chars_with_lines[m][0] == "`":
                m += 1
            if (m - k) == delim_len:
                raw_content = "".join(c for c, _ in chars_with_lines[j:k])
                content = normalize_code_span_content(raw_content, delim_len)
                span_text = ("`" * delim_len) + raw_content + ("`" * delim_len)
                if has_odd_trailing_backslashes(content):
                    issues.append(Issue(start_line, ODD_TRAILING_BACKSLASHES, span_text))
                i = m
                found_close = True
                break
            k = m

        if not found_close:
            i = j

    return issues


def scan_text(text):
    """C/C++ ソース文字列を走査し、検出した問題のリストを行番号の順に返します。"""
    issues = []
    for block in extract_doxygen_blocks(text):
        paragraph_chars = []
        for line_no, line_text in filter_non_prose_lines(block):
            if '\\"' in line_text:
                issues.append(Issue(line_no, QUOTE_AFTER_BACKSLASH, line_text.strip()))
            if line_text.strip() == "":
                issues.extend(scan_paragraph(paragraph_chars))
                paragraph_chars = []
                continue
            if paragraph_chars:
                paragraph_chars.append((" ", line_no))
            paragraph_chars.extend((ch, line_no) for ch in line_text)
        issues.extend(scan_paragraph(paragraph_chars))

    return sorted(issues, key=lambda issue: issue.line_number)


def parse_args():
    """コマンド ライン引数を解析します。"""
    parser = argparse.ArgumentParser(
        description="Doxygen コメント内の、バックスラッシュのために表示が崩れる記載を検出します。"
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="チェック対象のファイルまたはディレクトリ。",
    )
    parser.add_argument(
        "--doxyfile",
        type=Path,
        help="チェック対象を決める Doxyfile。Doxygen の警告と同じ形式で出力します。",
    )
    parser.add_argument(
        "--run-dir",
        type=Path,
        help="Doxyfile の相対パスの基準のディレクトリ。",
    )
    args = parser.parse_args()
    if (args.doxyfile is None) != (args.run_dir is None):
        parser.error("--doxyfile と --run-dir は、両方を指定してください。")
    if (args.doxyfile is None) == (not args.paths):
        parser.error("対象のパスか --doxyfile の、どちらか一方を指定してください。")
    return args


def check_doxygen_inputs(doxyfile, run_dir):
    """Doxygen が読む C/C++ のファイルを検査し、Doxygen の警告と同じ形式で出力します。"""
    values = parse_doxyfile(doxyfile)
    os.chdir(run_dir)
    paths = {os.path.abspath(path) for path in list_input_files(values)}
    for path in sorted(paths):
        if not is_source_file(Path(path)):
            continue
        name = path.replace("\\", "/")
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            print(f"{name}:1: warning: ファイルを読み込めないため、バックスラッシュを検査していません: {error}")
            continue
        for issue in scan_text(text):
            print(f"{name}:{issue.line_number}: warning: {issue.reason}: {issue.text}")
    return 0


def check_paths(paths):
    """指定されたファイルとディレクトリを検査します。"""
    missing = [path for path in paths if not path.exists()]
    if missing:
        for path in missing:
            print(f"エラー: 対象が見つかりません: {path}", file=sys.stderr)
        return 1

    files = collect_files(paths)
    if not files:
        print("対象ファイルはありません。")
        return 0

    total = 0
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            print(f"警告: ファイルを読み込めません: {path} ({error})", file=sys.stderr)
            continue
        for issue in scan_text(text):
            print(f"{path}:{issue.line_number}: 検出: {issue.reason} ({issue.text})")
            total += 1

    if total == 0:
        print(f"OK: {len(files)} ファイルを検査し、バックスラッシュのために崩れる記載はありません。")
        return 0

    print(f"NG: {total} 件の該当箇所を検出しました。")
    return 1


def main():
    """エントリー ポイント。"""
    args = parse_args()
    if args.doxyfile is not None:
        return check_doxygen_inputs(args.doxyfile, args.run_dir)
    return check_paths(args.paths)


if __name__ == "__main__":
    sys.exit(main())
