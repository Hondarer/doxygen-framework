#!/usr/bin/env python3
"""Doxygen の INPUT_FILTER として、入力ファイルを変換して標準出力へ書き出す。

変換は次の 2 つ。

- PlantUML のコード フェンスを取り除く。
- C と C++ のソースで、OS だけを調べる条件の組 (#if から #endif まで) の指令を空行にし、
  Linux と Windows の両方の中身を Doxygen に渡す。

OS の条件の変換の仕様は docs/os-conditional-sources.md を正本とする。
"""

import os
import re
import sys

# 標準出力を UTF-8 に固定する
# Windows 環境では sys.stdout のエンコーディングが ANSI のため、
# この措置を行わないと文字化けしてしまう
try:
    # Python 3.7+
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    # Python 3.6 など
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# OS の条件を変換するファイルの拡張子
SOURCE_EXTENSIONS = {'.c', '.h', '.cc', '.cpp', '.cxx', '.hpp', '.hh', '.hxx'}

# OS のマクロと、そのマクロが定義される OS
OS_MACROS = {
    'PLATFORM_LINUX': frozenset({'linux'}),
    'PLATFORM_WINDOWS': frozenset({'windows'}),
}
ALL_OS = frozenset({'linux', 'windows'})

# コメント、文字列、文字定数。数値は、C++14 の桁区切りの ' を文字定数の始まりと誤らないために先に読む。
# "..." の中の \\. は改行にも一致するため、行末の \ で次の行へ続く文字列も 1 つとして扱う。
TOKEN_PATTERN = re.compile(
    r'''
      (?P<comment> /\*.*?(?:\*/|\Z) | //(?:\\\n|[^\n])* )
    | (?P<number>  (?<!\w)\.?\d(?:'?\w)* )
    | (?P<literal>
          (?<!\w)(?:u8|[uUL])?R"(?P<delimiter>[^\s()\\"]{0,16})\(.*?(?:\)(?P=delimiter)"|\Z)
        | "(?:\\.|[^"\\\n])*"?
        | '(?:\\.|[^'\\\n])*'?
      )
    ''',
    re.DOTALL | re.VERBOSE,
)

DIRECTIVE_PATTERN = re.compile(
    r'\s*#\s*(ifdef|ifndef|if|elifdef|elifndef|elif|else|endif)\b(.*)', re.DOTALL)
CONDITION_TOKEN_PATTERN = re.compile(r'\w+|&&|\|\||\S')


class NotOsCondition(Exception):
    """条件が OS のマクロ以外を調べていることを表す。"""


class Directive:
    """条件の指令 1 個。行番号は 0 始まりで、last は続きの行を含む最後の行を指す。"""

    def __init__(self, first, last, keyword, expression, shares_comment):
        self.first = first
        self.last = last
        self.keyword = keyword
        self.expression = expression
        # 前の行から続くコメントか、次の行へ続くコメントが、指令の行にある
        self.shares_comment = shares_comment


class Group:
    """条件の組 1 個。children[i] は、i 番目の分岐の中に入れ子になった組。"""

    def __init__(self, directive):
        self.directives = [directive]
        self.children = [[]]


def mask_comments_and_literals(text):
    """コメントを空白に、文字列と文字定数を引用符に置き換える。文字の位置と改行は変えない。

    コメントの中に書いた #if は、指令ではない。Doxygen コメントの @code の例を消さないために、
    指令を探す前にコメントと文字列の中身を取り除く。
    """
    def replace(match):
        if match.group('number') is not None:
            return match.group(0)
        filler = ' ' if match.group('comment') is not None else '"'
        return re.sub(r'[^\n]', filler, match.group(0))

    return TOKEN_PATTERN.sub(replace, text)


def find_comment_continuations(text):
    """前の行から続くブロック コメントで始まる行の番号の集合を返す。"""
    continued = set()
    for match in TOKEN_PATTERN.finditer(text):
        comment = match.group('comment')
        if comment is not None and comment.startswith('/*') and '\n' in comment:
            first = text.count('\n', 0, match.start())
            continued.update(range(first + 1, first + comment.count('\n') + 1))
    return continued


def find_directives(text, masked_lines):
    """コメントと文字列の外にある条件の指令を、上から順に返す。"""
    lines = text.split('\n')
    comment_continuations = find_comment_continuations(text)
    directives = []
    first = 0
    while first < len(lines):
        last = first
        logical_line = masked_lines[first]
        # 行末の \ で続く行は、C の規則と同じく 1 行として扱う
        while lines[last].endswith('\\') and last + 1 < len(lines):
            last += 1
            logical_line = logical_line[:-1] + masked_lines[last]
        match = DIRECTIVE_PATTERN.match(logical_line)
        if match:
            shares_comment = first in comment_continuations or last + 1 in comment_continuations
            directives.append(
                Directive(first, last, match.group(1), match.group(2).strip(), shares_comment))
        first = last + 1
    return directives


def build_groups(directives):
    """指令を条件の組にまとめる。対応が取れない場合は None を返す。"""
    roots = []
    stack = []
    for directive in directives:
        if directive.keyword in ('if', 'ifdef', 'ifndef'):
            group = Group(directive)
            (stack[-1].children[-1] if stack else roots).append(group)
            stack.append(group)
            continue
        if not stack:
            return None
        group = stack[-1]
        if directive.keyword != 'endif' and group.directives[-1].keyword == 'else':
            return None
        group.directives.append(directive)
        if directive.keyword == 'endif':
            stack.pop()
        else:
            group.children.append([])
    return None if stack else roots


def evaluate_os_condition(directive):
    """指令の条件が成り立つ OS の集合を返す。OS のマクロ以外を調べる条件では NotOsCondition を送出する。"""
    if directive.keyword == 'else':
        return ALL_OS
    expression = directive.expression
    if directive.keyword in ('ifdef', 'elifdef'):
        expression = 'defined ' + expression
    elif directive.keyword in ('ifndef', 'elifndef'):
        expression = '!defined ' + expression

    tokens = CONDITION_TOKEN_PATTERN.findall(expression)
    tokens.reverse()

    def take():
        if not tokens:
            raise NotOsCondition
        return tokens.pop()

    def expect(token):
        if take() != token:
            raise NotOsCondition

    def parse_unary():
        token = take()
        if token == '!':
            return ALL_OS - parse_unary()
        if token == '(':
            result = parse_or()
            expect(')')
            return result
        if token != 'defined':
            raise NotOsCondition
        name = take()
        if name == '(':
            name = take()
            expect(')')
        if name not in OS_MACROS:
            raise NotOsCondition
        return OS_MACROS[name]

    def parse_and():
        result = parse_unary()
        while tokens and tokens[-1] == '&&':
            tokens.pop()
            result &= parse_unary()
        return result

    def parse_or():
        result = parse_and()
        while tokens and tokens[-1] == '||':
            tokens.pop()
            result |= parse_and()
        return result

    result = parse_or()
    if tokens:
        raise NotOsCondition
    return result


def select_branches(group, os_names):
    """OS ごとに選ばれる分岐を {分岐の番号: OS の集合} で返す。変換の対象でない組では None を返す。"""
    if any(directive.shares_comment for directive in group.directives):
        return None
    try:
        conditions = [evaluate_os_condition(directive) for directive in group.directives[:-1]]
    except NotOsCondition:
        return None
    selected = {}
    remaining = os_names
    for index, condition in enumerate(conditions):
        if remaining & condition:
            selected[index] = remaining & condition
        remaining -= condition
    return selected


def has_unbalanced_brackets(masked_lines, first, end, blank_lines):
    body = ''.join(masked_lines[i] for i in range(first, end) if i not in blank_lines)
    return body.count('{') != body.count('}') or body.count('(') != body.count(')')


def find_blank_lines(group, os_names, masked_lines):
    """組の中で空行にする行の番号の集合を返す。os_names は、組のある場所が有効になる OS の集合。"""
    directives = group.directives
    selected = select_branches(group, os_names)
    if selected is not None:
        blank_lines = set()
        for directive in directives:
            blank_lines.update(range(directive.first, directive.last + 1))
        unbalanced_count = 0
        for index in range(len(directives) - 1):
            first, end = directives[index].last + 1, directives[index + 1].first
            if index not in selected:
                blank_lines.update(range(first, end))
                continue
            for child in group.children[index]:
                blank_lines |= find_blank_lines(child, selected[index], masked_lines)
            unbalanced_count += has_unbalanced_brackets(masked_lines, first, end, blank_lines)
        # 両方の分岐に "if (...) {" があり、閉じる括弧が #endif の後に 1 個だけあるような組は、
        # 2 つの中身を続けると括弧の対応が崩れ、Doxygen がファイルの残りを読み誤るため変えない。
        if unbalanced_count < 2:
            return blank_lines

    blank_lines = set()
    for children in group.children:
        for child in children:
            blank_lines |= find_blank_lines(child, os_names, masked_lines)
    return blank_lines


def expand_os_conditions(text):
    """OS だけを調べる条件の組を取り除き、Linux と Windows で選ばれる分岐の中身を両方とも残す。

    Doxygen が記録する行番号を元のソースと一致させるため、行を消さずに空行へ置き換える。
    """
    masked_lines = mask_comments_and_literals(text).split('\n')
    groups = build_groups(find_directives(text, masked_lines))
    if not groups:
        return text
    blank_lines = set()
    for group in groups:
        blank_lines |= find_blank_lines(group, ALL_OS, masked_lines)
    return '\n'.join(
        '' if i in blank_lines else line for i, line in enumerate(text.split('\n')))


def main():
    path = sys.argv[1]
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    # ```plantuml と、それに対応する ``` を削除
    # Pages の Markdown でコード フェンスを利用すると、Doxygen の出力結果に
    # コード フェンスが残ってしまう。
    # PlantUML のコード フェンスだけを削除し、他のコード ブロックは残す。
    # Markdown ファイルでは通常のコード フェンス記法を使えるため、エディターでプレビューできる。
    # 一方、Doxygen に渡される際にはコード フェンスが削除されるため、HTML 出力も正常に行える。
    pattern = r'```plantuml\n(.*?)\n```'
    content = re.sub(pattern, r'\1', content, flags=re.DOTALL)

    if os.path.splitext(path)[1].lower() in SOURCE_EXTENSIONS:
        content = expand_os_conditions(content)

    print(content)


if __name__ == '__main__':
    main()
