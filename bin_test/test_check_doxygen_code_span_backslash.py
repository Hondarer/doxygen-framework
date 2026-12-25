#!/usr/bin/env python3

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


DOXYFW_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = DOXYFW_ROOT / "bin" / "check-doxygen-code-span-backslash.py"


class CheckDoxygenCodeSpanBackslashTest(unittest.TestCase):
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

    # バックスラッシュの直後に引用符があるコード スパンの例。Doxygen 1.17.0 の表示を確かめて決めた。
    BROKEN_QUOTES = {
        "後ろの引用符のコード スパン": (['本文 `"\\\\"` を `"/"` へ直します。'], ['`"\\\\"`']),
        "後ろの本文の引用符": (['本文 `"\\\\"` と "語" です。'], ['`"\\\\"`']),
        "同じコード スパンの後ろの引用符": (['本文 `"\\\\" + "/"` です。'], ['`"\\\\" + "/"`']),
        "エスケープした引用符": (['本文 `"a\\"b"` です。'], ['`"a\\"b"`']),
        "引用符で始まらないコード スパン": (['本文 `a\\"` と `"b"` です。'], ['`a\\"`']),
        "続けて書いたもの": (['本文 `"\\\\"` と `"\\\\"` です。'], ['`"\\\\"`']),
        "次の段落": (['本文 `"\\\\"` です。', "", '次 `"/"` です。'], ['`"\\\\"`']),
        "次の箇条書き": (['- 項目 `"\\\\"` です。', '- 項目 `"/"` です。'], ['`"\\\\"`']),
        "後ろのコマンド": (["@param[in] a 引数 `\"a\\\\\"` です。", '@return 値 `"b"` です。'], ['`"a\\\\"`']),
        "後ろのコード": (['本文 `"\\\\"` です。', "", "@code{.c}", 'f("x");', "@endcode"], ['`"\\\\"`']),
        "表の同じセル": (["| a | b |", "| --- | --- |", '| `"\\\\"` と `"/"` | x |'], ['`"\\\\"`']),
    }
    CORRECT_QUOTES = {
        "後ろに引用符がない": ['本文 `"\\\\"` と `/` です。'],
        "前だけに引用符がある": ['本文 `"/"` を `"\\\\"` へ直します。'],
        "引用符の直前がバックスラッシュではない": ['本文 `"\\x"` と `"\\\\x"` と `"/"` です。'],
        "一重の引用符": ["本文 `'\\\\'` を `'/'` へ直します。`\"/\"` です。"],
        "表のほかのセル": ["| a | b |", "| --- | --- |", '| `"\\\\"` | `"/"` |', '| `"/"` | x |'],
    }

    def test_detects_quote_after_backslash_followed_by_quote(self):
        for name, (body, spans) in self.BROKEN_QUOTES.items():
            with self.subTest(name=name):
                lines = ["/**", " *  @brief  要約。", " *", *[" *  " + line for line in body], " */", "void broken(int a);", ""]
                header = self.write_file("broken.h", "\n".join(lines))

                result = self.run_script(header)

                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                detected = [line for line in result.stdout.splitlines() if "検出: バックスラッシュの直後の引用符" in line]
                self.assertEqual([line[line.index(" (") + 2:-1] for line in detected], spans, result.stdout)
                line_number = next(index for index, line in enumerate(lines, 1) if spans[0] in line)
                self.assertTrue(detected[0].startswith(f"{header}:{line_number}:"), result.stdout)

    def test_allows_quote_after_backslash_shown_correctly(self):
        for name, body in self.CORRECT_QUOTES.items():
            with self.subTest(name=name):
                header = self.write_file("correct.h", "\n".join(
                    ["/**", " *  @brief  要約。", " *", *[" *  " + line for line in body], " */", "void correct(void);", ""]))

                result = self.run_script(header)

                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_brief_and_description_are_separate(self):
        """要約と、それより後の説明は、Doxygen が別々に処理するため、引用符が組にならない。"""
        for end_of_brief, expected in (
                ([" *"], 0), ([" *  @param[in] a 引数。"], 0), ([" *  続き。"], 1), ([" *  @ref a の続き。"], 1)):
            with self.subTest(end_of_brief=end_of_brief):
                header = self.write_file("brief.h", "\n".join(
                    ["/**", ' *  @brief  要約 `"\\\\"` です。', *end_of_brief, ' *  本文 `"/"` です。', " */", "void brief(int a);", ""]))

                result = self.run_script(header)

                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        # ピリオドと空白でも、要約が終わる。
        header = self.write_file("period.h", '/** Use `"\\\\"`. See `"/"`. */\nvoid period(void);\n')
        self.assertEqual(self.run_script(header).returncode, 0)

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
