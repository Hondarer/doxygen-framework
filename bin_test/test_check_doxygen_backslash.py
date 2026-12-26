#!/usr/bin/env python3

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


DOXYFW_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = DOXYFW_ROOT / "bin" / "check-doxygen-backslash.py"
QUOTE_MESSAGE = "コメントの \\\" は後ろの記法の表示を崩します。' を使うか、引用符を外してください"


class CheckDoxygenBackslashTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def write_file(self, rel_path, text):
        path = self.root / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def run_script(self, *targets) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *(str(t) for t in targets)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_detects_odd_trailing_backslashes_in_block_comment(self):
        header = self.write_file(
            "sample.h",
            "\n".join([
                "/**",
                " *  Windows では、`\\\\?\\` または `\\\\.\\` で始まるパスを扱います。",
                " *  最短の例は `a\\`、3 つ連続は `\\\\\\` です。",
                " */",
                "void sample(void);",
                "",
            ]),
        )

        result = self.run_script(header)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(f"{header}:2:", result.stdout)
        self.assertIn("`\\\\?\\`", result.stdout)
        self.assertIn("`\\\\.\\`", result.stdout)
        self.assertIn(f"{header}:3:", result.stdout)
        self.assertIn("`a\\`", result.stdout)
        self.assertIn("`\\\\\\`", result.stdout)
        self.assertIn("4 件", result.stdout)

    def test_detects_odd_trailing_backslashes_in_line_and_inline_comments(self):
        header = self.write_file(
            "inline.h",
            "\n".join([
                "/// `\\\\?\\` を含む行コメントです。",
                "void fn1(void);",
                "//! `a\\` を含む行コメントです。",
                "void fn2(void);",
                "int x; /**< 末尾コメントの `b\\` です。 */",
                "",
            ]),
        )

        result = self.run_script(header)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(f"{header}:1:", result.stdout)
        self.assertIn(f"{header}:3:", result.stdout)
        self.assertIn(f"{header}:5:", result.stdout)
        self.assertIn("3 件", result.stdout)

    def test_detects_multi_backtick_code_span_with_odd_backslash(self):
        header = self.write_file(
            "multi.h",
            "\n".join([
                "/**",
                " *  `` a\\ `` や `` `a\\ `` も検出します。",
                " */",
                "void multi(void);",
                "",
            ]),
        )

        result = self.run_script(header)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(f"{header}:2:", result.stdout)
        self.assertIn("2 件", result.stdout)

    def test_allows_even_trailing_backslashes_and_non_backslash_endings(self):
        header = self.write_file(
            "clean.h",
            "\n".join([
                "/**",
                " *  `\\\\` と `\\\\\\\\` は偶数個のため許可します。",
                " *  `/` と `\\\\` を区切りとします。",
                " *  `\\\\?\\C:\\...` と `\\\\?\\x` はバックスラッシュで終わりません。",
                " *  `\\\\.\\pipe\\name` も許可します。",
                " */",
                "void clean(void);",
                "",
            ]),
        )

        result = self.run_script(header)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK:", result.stdout)

    # バックスラッシュの直後に引用符がある例と、指摘する行 (先頭を 1 とする)。
    # 後ろに引用符がある例は、Doxygen 1.17.0 で表示が崩れることを確かめた。
    # 後ろに引用符がない例は正しく表示されるが、規則を 1 つにするために指摘する。
    DETECTED = {
        "本文": (['区切り文字 "\\\\" と `abc` と "/" です。'], [1]),
        "後ろに引用符がない本文": (['区切り文字は "\\\\" です。'], [1]),
        "コード スパン": (['区切り文字 `"\\\\"` と `"/"` です。'], [1]),
        "後ろに引用符がないコード スパン": (['区切り文字は `"\\\\"` です。'], [1]),
        "後ろのリンク": (['区切り文字 `"\\\\"` は [資料](https://example.com/) です。'], [1]),
        "エスケープした引用符": (['本文 `"a\\"b"` です。'], [1]),
        "1 行に複数": (['本文 "\\\\" と `"\\\\"` です。'], [1]),
        "複数の行": (['本文 "\\\\" です。', "", '次 "\\\\" です。'], [1, 3]),
        "引数の説明": (['@param[in] a 区切り文字。"\\\\" か "/"。'], [1]),
        "箇条書き": (["- 項目", '- 項目 "\\\\" です。'], [2]),
        "表のセル": (["| a | b |", "| --- | --- |", '| "\\\\" | x |'], [3]),
        "ブロックの後": (["@code{.c}", 'f("\\"");', "@endcode", '本文 "\\\\" です。'], [4]),
        "同じ行で終わるブロックの後": (['@code{.c} f("\\""); @endcode の "\\\\" です。'], [1]),
        "コマンドの名前を書いたコード スパンの間": (['`@code` と "\\\\" と `@endcode` です。'], [1]),
    }
    ALLOWED = {
        "一重の引用符": ["本文 `'\\\\'` と `\"/\"` です。"],
        "引用符の直前がバックスラッシュではない": ['本文 `"\\x"` と "/" です。'],
        "チルダのブロック": ["~~~", '"\\\\"', "~~~"],
        "バッククォートのブロック": ["```c", '"\\\\"', "```"],
        "PlantUML": ["@startuml", 'A -> B : "x\\"y"', "@enduml"],
        "段落の中の数式": ['値 @f$ \\"{o} @f$ と @f( \\"{o} @f) です。'],
        "行をまたぐ段落の中の数式": ['値 @f$ a \\"{o}', "b @f$ です。"],
        "数式のブロック": ["@f[", '\\"{o}', "@f]"],
        "環境を指定した数式のブロック": ["@f{equation}{", '\\"{o}', "@f}"],
        **{
            f"@{name}": [f"@{name}", 'a [label="x\\"y"];', f"@end{name}"] for name in (
                "code", "verbatim", "mermaid", "dot", "msc",
                "htmlonly", "latexonly", "xmlonly", "docbookonly", "manonly", "rtfonly",
            )
        },
    }

    def test_detects_quote_after_backslash(self):
        for name, (body, numbers) in self.DETECTED.items():
            with self.subTest(name=name):
                lines = ["/**", " *  @brief  要約。", " *", *[" *  " + line for line in body], " */", "void f(int a);", ""]
                header = self.write_file("detected.h", "\n".join(lines))

                result = self.run_script(header)

                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertEqual(
                    result.stdout.splitlines()[:-1],
                    [f"{header}:{number + 3}: 検出: {QUOTE_MESSAGE} ({body[number - 1].strip()})"
                     if "@endcode の" not in body[number - 1]
                     else f'{header}:{number + 3}: 検出: {QUOTE_MESSAGE} (の "\\\\" です。)'
                     for number in numbers])

    def test_detects_quote_after_backslash_in_brief(self):
        for text in ('/** 要約 "\\\\" です。 */\n', '/// 要約 "\\\\" です。\n', '//! 要約 "\\\\" です。\n'):
            with self.subTest(text=text):
                result = self.run_script(self.write_file("brief.h", text + "void f(void);\n"))
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_allows_quotes_shown_correctly(self):
        for name, body in self.ALLOWED.items():
            with self.subTest(name=name):
                header = self.write_file("allowed.h", "\n".join(
                    ["/**", " *  @brief  要約。", " *", *[" *  " + line for line in body], " */", "void f(void);", ""]))

                result = self.run_script(header)

                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_doxyfile_mode(self):
        """Doxygen が読むファイルだけを検査し、Doxygen の警告と同じ形式で出力する。"""
        bad = '/** 要約 "\\\\" です。 */\nvoid f(void);\n'
        self.write_file("prod/include/b.h", bad)
        self.write_file("prod/include/a.h", "/** `\\\\?\\` です。 */\nvoid g(void);\n")
        self.write_file("prod/include/excluded.h", bad)
        self.write_file("prod/include/obj/pattern.h", bad)
        self.write_file("prod/include/other.hpp", bad)
        self.write_file("prod/include/note.md", '本文 "\\\\" です。\n')
        self.write_file("prod/src/outside.c", bad)
        (self.root / "prod/include/broken.h").write_bytes(b"/** \x82\xa0 */\n")
        doxyfile = self.write_file("Doxyfile", "\n".join([
            "INPUT = include", "FILE_PATTERNS = *.h *.md", "RECURSIVE = YES",
            "EXCLUDE = include/excluded.h", "EXCLUDE_PATTERNS = */obj/*", ""]))

        result = self.run_script("--doxyfile", doxyfile, "--run-dir", self.root / "prod")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        base = os.path.abspath(self.root / "prod/include").replace("\\", "/")
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 3, result.stdout)
        self.assertEqual(lines[0], f"{base}/a.h:1: warning: コード スパンの末尾のバックスラッシュが奇数個です: `\\\\?\\`")
        self.assertEqual(lines[1], f'{base}/b.h:1: warning: {QUOTE_MESSAGE}: 要約 "\\\\" です。')
        self.assertTrue(lines[2].startswith(f"{base}/broken.h:1: warning: ファイルを読み込めないため"), lines[2])

    def test_rejects_invalid_arguments(self):
        header = self.write_file("ok.h", "/** 要約。 */\n")
        for args in ((), ("--doxyfile", header), ("--run-dir", self.root),
                     ("--doxyfile", header, "--run-dir", self.root, header)):
            with self.subTest(args=args):
                self.assertEqual(self.run_script(*args).returncode, 2)

    def test_ignores_non_doxygen_comments_strings_and_verbatim_blocks(self):
        source = self.write_file(
            "ignored.c",
            "\n".join([
                "/* 通常コメントの `\\\\?\\` は対象外です。 */",
                "// 行コメントの `a\\` も対象外です。",
                "const char *s = \"/** `\\\\?\\` */\";",
                "/**",
                " *  エスケープされた \\`a\\` はコード スパンではありません。",
                " *  @code{.unparsed}",
                " *  `\\\\?\\`",
                " *  @endcode",
                " *  @verbatim",
                " *  `a\\`",
                " *  @endverbatim",
                " */",
                "void ignored(void) {}",
                "",
            ]),
        )

        result = self.run_script(source)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK:", result.stdout)

    def test_directory_scan_skips_generated_doxybook2_and_obj_dirs(self):
        self.write_file("prod/include/ok.h", "/** `\\\\?\\C:\\...` */\nvoid ok(void);\n")
        self.write_file("docs/doxybook2_public/skip.h", "/** `\\\\?\\` */\nvoid skip1(void);\n")
        self.write_file("prod/obj/skip.c", "/** `\\\\?\\` */\nvoid skip2(void) {}\n")

        result = self.run_script(self.root)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK: 1 ファイルを検査", result.stdout)


if __name__ == "__main__":
    unittest.main()
