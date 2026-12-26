"""Doxyfile の設定から、Doxygen が読む入力ファイルを列挙する。

Doxygen の INPUT、FILE_PATTERNS、RECURSIVE、EXCLUDE、
EXCLUDE_PATTERNS の解釈に合わせる。
see: https://www.doxygen.nl/manual/config.html#cfg_input
"""

import fnmatch
import os
import re

LIST_KEYS = ("INPUT", "FILE_PATTERNS", "RECURSIVE", "EXCLUDE", "EXCLUDE_PATTERNS")


def expand_env(value):
    # Doxyfile の $(NAME) は環境変数で置き換えられる
    return re.sub(r"\$\(([A-Za-z_][A-Za-z0-9_]*)\)", lambda m: os.environ.get(m.group(1), ""), value)


def split_values(value):
    # 二重引用符で囲まれた値は空白を含められる。それ以外は空白またはカンマで区切る
    tokens = []
    for quoted, plain in re.findall(r'"((?:[^"\\]|\\.)*)"|([^\s,"]+)', value):
        token = quoted if quoted else plain
        if token:
            tokens.append(expand_env(token))
    return tokens


def parse_doxyfile(path):
    """後勝ちで評価した LIST_KEYS の値を返す。"""
    with open(path, "r", encoding="utf-8") as handle:
        lines = handle.read().splitlines()

    logical = []
    buffer = ""
    for line in lines:
        if not buffer and line.lstrip().startswith("#"):
            continue
        if line.rstrip().endswith("\\"):
            buffer += line.rstrip()[:-1] + " "
            continue
        logical.append(buffer + line)
        buffer = ""
    if buffer:
        logical.append(buffer)

    values = {key: [] for key in LIST_KEYS}
    for line in logical:
        match = re.match(r"\s*([A-Z_][A-Z0-9_]*)\s*(\+?=)(.*)$", line)
        if not match or match.group(1) not in values:
            continue
        key, operator, value = match.groups()
        tokens = split_values(value)
        if operator == "+=":
            values[key].extend(tokens)
        else:
            values[key] = tokens
    return values


def pattern_match(file_path, patterns):
    # Doxygen はファイル名、指定どおりのパス、絶対パスのいずれかが一致すれば一致とみなす。
    # fnmatch.fnmatch は Windows で大文字小文字と区切り文字を正規化するため、
    # Doxygen の CASE_SENSE_NAMES の既定 (Windows では区別しない) と一致する。
    candidates = (os.path.basename(file_path), file_path, os.path.abspath(file_path))
    return any(fnmatch.fnmatch(name, pattern) for pattern in patterns for name in candidates)


def list_input_files(values):
    recursive = (values["RECURSIVE"] or ["NO"])[0].upper() == "YES"
    file_patterns = values["FILE_PATTERNS"]
    exclude_patterns = values["EXCLUDE_PATTERNS"]
    excludes = {os.path.normcase(os.path.realpath(entry)) for entry in values["EXCLUDE"]}

    def is_excluded(path):
        return os.path.normcase(os.path.realpath(path)) in excludes

    files = []
    for entry in values["INPUT"]:
        if is_excluded(entry):
            continue
        if os.path.isfile(entry):
            files.append(entry)
            continue
        if not os.path.isdir(entry):
            continue
        for dir_path, dir_names, file_names in os.walk(entry):
            if recursive:
                dir_names[:] = [
                    name for name in dir_names
                    if not is_excluded(os.path.join(dir_path, name))
                    and not pattern_match(os.path.join(dir_path, name).replace("\\", "/"), exclude_patterns)
                ]
            else:
                dir_names[:] = []
            for name in file_names:
                path = os.path.join(dir_path, name).replace("\\", "/")
                if file_patterns and not pattern_match(path, file_patterns):
                    continue
                if pattern_match(path, exclude_patterns) or is_excluded(path):
                    continue
                files.append(path)
    return files
