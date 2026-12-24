"""input-filter.py が OS の条件の組と PlantUML のコード フェンスを変換することを検証する。"""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "bin_internal" / "input-filter.py"

LINUX = "defined(PLATFORM_LINUX)"
WINDOWS = "defined(PLATFORM_WINDOWS)"


class InputFilterTestCase(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory(prefix="doxyfw-input-filter-")
        self.root = Path(self._temp.name)

    def tearDown(self):
        self._temp.cleanup()

    def run_filter(self, content, name="sample.c", env=None):
        path = self.root / name
        path.write_bytes(content)
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(path)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, env=env,
        )

    def convert(self, source, name="sample.c"):
        result = self.run_filter(source.encode("utf-8"), name)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = result.stdout.decode("utf-8").replace("\r\n", "\n")
        # 内容の後に、print() が改行を 1 つ加える
        self.assertTrue(output.endswith("\n"))
        return output[:-1]

    def assert_kept(self, source, kept, name="sample.c"):
        """kept の行だけが元の位置に残り、ほかの行がすべて空行になることを確かめる。"""
        source_lines = source.split("\n")
        output_lines = self.convert(source, name).split("\n")
        self.assertEqual(len(output_lines), len(source_lines))
        for source_line, output_line in zip(source_lines, output_lines):
            self.assertIn(output_line, ("", source_line))
        self.assertEqual([line for line in output_lines if line], kept)

    def assert_unchanged(self, source, name="sample.c"):
        self.assertEqual(self.convert(source, name), source)


class BranchTest(InputFilterTestCase):
    """仕様の「条件の組と、Doxygen に渡す中身」の表の 9 行。"""

    def test_linux_and_windows(self):
        self.assert_kept(f"#if {LINUX}\nint a;\n#elif {WINDOWS}\nint b;\n#endif", ["int a;", "int b;"])

    def test_windows_and_else(self):
        self.assert_kept(f"#if {WINDOWS}\nint a;\n#else\nint b;\n#endif", ["int a;", "int b;"])

    def test_not_windows_and_else(self):
        self.assert_kept(f"#if !{WINDOWS}\nint a;\n#else\nint b;\n#endif", ["int a;", "int b;"])

    def test_windows_only(self):
        self.assert_kept("int x;\n#ifdef PLATFORM_WINDOWS\nint a;\n#endif\nint y;", ["int x;", "int a;", "int y;"])

    def test_else_after_both_os_is_removed(self):
        self.assert_kept(
            f"#if {LINUX}\nint a;\n#elif {WINDOWS}\nint b;\n#else\n#error \"unsupported\"\n#endif",
            ["int a;", "int b;"])

    def test_else_after_either_os_is_removed(self):
        self.assert_kept(f"#if {LINUX} || {WINDOWS}\nint a;\n#else\nint b;\n#endif", ["int a;"])

    def test_nested_group_uses_os_of_outer_branch(self):
        self.assert_kept(
            f"#if {LINUX}\nint a;\n#if {WINDOWS}\nint b;\n#else\nint c;\n#endif\n#endif",
            ["int a;", "int c;"])

    def test_group_mixed_with_compiler_macro_is_unchanged(self):
        self.assert_unchanged(
            f"#if {LINUX}\nint a;\n#elif {WINDOWS} && defined(COMPILER_MSVC)\nint b;\n#endif")

    def test_group_mixed_with_doxygen_macro_is_unchanged(self):
        self.assert_unchanged(
            f"#ifdef DOXYGEN\nint a;\n#elif {LINUX}\nint b;\n#elif {WINDOWS}\nint c;\n#endif")


class ConditionTest(InputFilterTestCase):
    def test_ifndef_and_else(self):
        self.assert_kept("#ifndef PLATFORM_LINUX\nint a;\n#else\nint b;\n#endif", ["int a;", "int b;"])

    def test_elifdef_and_elifndef(self):
        self.assert_kept(
            "#ifdef PLATFORM_LINUX\nint a;\n#elifdef PLATFORM_WINDOWS\nint b;\n#endif", ["int a;", "int b;"])
        self.assert_kept(
            "#ifdef PLATFORM_LINUX\nint a;\n#elifndef PLATFORM_LINUX\nint b;\n#endif", ["int a;", "int b;"])

    def test_contradictory_condition_keeps_nothing(self):
        self.assert_kept(f"#if {LINUX} && {WINDOWS}\nint a;\n#endif\nint b;", ["int b;"])

    def test_operator_precedence_and_parentheses(self):
        # && は || より先に結び付くため、括弧の有無で選ばれる OS が変わる
        self.assert_kept(
            f"#if {LINUX} || {LINUX} && {WINDOWS}\nint a;\n#else\nint b;\n#endif", ["int a;", "int b;"])
        self.assert_kept(
            f"#if ({LINUX} || {LINUX}) && {WINDOWS}\nint a;\n#else\nint b;\n#endif", ["int b;"])
        self.assert_kept(f"#if !({LINUX} || {WINDOWS})\nint a;\n#else\nint b;\n#endif", ["int b;"])

    def test_repeated_condition_selects_first_branch(self):
        self.assert_kept(f"#if {LINUX}\nint a;\n#elif {LINUX}\nint b;\n#endif", ["int a;"])

    def test_conditions_other_than_os_macros_are_unchanged(self):
        for condition in (
            "PLATFORM_LINUX", "defined(_WIN32)", "defined(__linux__)", f"{LINUX} || defined(DEBUG)",
            f"{LINUX} && 1", f"{LINUX} {WINDOWS}", "defined(PLATFORM_LINUX", "defined", "",
        ):
            with self.subTest(condition=condition):
                self.assert_unchanged(f"#if {condition}\nint a;\n#else\nint b;\n#endif")

    def test_os_group_in_other_group_is_converted(self):
        self.assert_kept(
            f"#if defined(DEBUG)\n#if {LINUX}\nint a;\n#elif {WINDOWS}\nint b;\n#endif\n#endif",
            ["#if defined(DEBUG)", "int a;", "int b;", "#endif"])

    def test_other_group_in_os_group_is_kept(self):
        self.assert_kept(
            f"#if {LINUX}\n#if defined(DEBUG)\nint a;\n#else\nint b;\n#endif\n#elif {WINDOWS}\nint c;\n#endif",
            ["#if defined(DEBUG)", "int a;", "#else", "int b;", "#endif", "int c;"])


class DirectiveFormatTest(InputFilterTestCase):
    def test_line_numbers_are_kept(self):
        source = (
            "#include <a.h>\n\n#if defined(PLATFORM_LINUX)\nstatic int open_stream(void);\n"
            "#elif defined(PLATFORM_WINDOWS)\nstatic int open_handle(void);\n#else\n#error \"unsupported\"\n"
            "#endif /* PLATFORM_ */\nint last;\n")
        self.assertEqual(
            self.convert(source),
            "#include <a.h>\n\n\nstatic int open_stream(void);\n\nstatic int open_handle(void);\n\n\n\nint last;\n")

    def test_continued_directive(self):
        self.assert_kept(f"#if {LINUX} || \\\n    {WINDOWS}\nint a;\n#else\nint b;\n#endif", ["int a;"])

    def test_comments_on_directives(self):
        self.assert_kept(
            f"#if {WINDOWS} /* Windows */\nint a;\n#else /* !PLATFORM_WINDOWS */\nint b;\n#endif // {LINUX}",
            ["int a;", "int b;"])

    def test_spaces_and_defined_without_parentheses(self):
        self.assert_kept(
            "    #  if defined PLATFORM_LINUX\nint a;\n    #\telif ! defined PLATFORM_LINUX\nint b;\n  # endif",
            ["int a;", "int b;"])

    def test_three_level_nesting(self):
        self.assert_kept(
            f"#if {LINUX} || {WINDOWS}\n#if {LINUX}\nint a;\n#ifdef PLATFORM_WINDOWS\nint b;\n#else\nint c;\n"
            f"#endif\n#else\nint d;\n#endif\n#endif",
            ["int a;", "int c;", "int d;"])


class IgnoredLineTest(InputFilterTestCase):
    def test_directive_in_block_comment(self):
        self.assert_unchanged(f"/**\n * @code\n#if {LINUX}\n a();\n#endif\n * @endcode\n */\nint f(void);")

    def test_directive_in_multi_line_string(self):
        self.assert_unchanged(f"const char *s = \"\\\n#if {LINUX}\\\n#endif\";")
        self.assert_unchanged(f"auto s = R\"(\n#if {LINUX}\nint a;\n#endif\n)\";", "sample.cc")

    def test_directive_after_continued_line(self):
        self.assert_unchanged(f"#define TEXT a \\\n#if {LINUX}\nint b;")

    def test_comment_continuing_to_next_line(self):
        self.assert_unchanged(f"#if {LINUX} /* first\n   second */\nint a;\n#endif")
        self.assert_unchanged(f"/* first\n   second */ #if {LINUX}\nint a;\n#endif")

    def test_quotes_and_comment_marks_in_literals(self):
        # 文字列の中の /* や、文字定数の " を、コメントや文字列の始まりと誤らない
        self.assert_kept(
            f"char *a = \"/*\";\nchar b = '\"';\nchar *c = \"\\\"/*\";\n#if {LINUX}\nint d;\n#endif",
            ["char *a = \"/*\";", "char b = '\"';", "char *c = \"\\\"/*\";", "int d;"])

    def test_digit_separator(self):
        self.assert_kept(
            f"int a = 1'000; /* '\n#if {LINUX}\n' */\n#if {LINUX}\nint b;\n#endif",
            ["int a = 1'000; /* '", f"#if {LINUX}", "' */", "int b;"], "sample.cc")


class SafetyTest(InputFilterTestCase):
    def test_unbalanced_brackets_in_both_branches(self):
        self.assert_unchanged(f"#if {LINUX}\nif (a) {{\n#elif {WINDOWS}\nif (b) {{\n#endif\n}}")
        self.assert_unchanged(f"#if {LINUX}\nf(a,\n#else\ng(b,\n#endif\n  c);")

    def test_brackets_in_comments_and_strings_are_ignored(self):
        self.assert_kept(
            f"#if {LINUX}\na(\"{{\"); /* ( */\n#else\nb('{{'); // (\n#endif",
            ["a(\"{\"); /* ( */", "b('{'); // ("])

    def test_unbalanced_brackets_in_one_os(self):
        # 渡す分岐が 1 つだけなら、Windows でコンパイルするときと同じ並びになる
        self.assert_kept(
            "#ifdef PLATFORM_WINDOWS\nif (a) {\n#endif\nb();\n#ifdef PLATFORM_WINDOWS\n}\n#endif",
            ["if (a) {", "b();", "}"])

    def test_nested_group_in_unbalanced_group_is_converted(self):
        self.assert_kept(
            f"#if {LINUX}\n#if {WINDOWS}\nint a;\n#endif\nif (a) {{\n#else\nif (b) {{\n#endif\n}}",
            [f"#if {LINUX}", "int a;", "if (a) {", "#else", "if (b) {", "#endif", "}"])

    def test_unmatched_directives(self):
        for source in (
            f"#if {LINUX}\nint a;",
            f"#if {LINUX}\nint a;\n#endif\n#endif",
            f"#if {LINUX}\nint a;\n#else\nint b;\n#else\nint c;\n#endif",
            f"#if {LINUX}\nint a;\n#endif\n#if {WINDOWS}\nint b;",
        ):
            with self.subTest(source=source):
                self.assert_unchanged(source)


class TargetFileTest(InputFilterTestCase):
    SOURCE = f"#if {LINUX}\nint a;\n#endif"

    def test_c_and_cpp_files_are_converted(self):
        for suffix in (".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh", ".hxx", ".H"):
            with self.subTest(suffix=suffix):
                self.assert_kept(self.SOURCE, ["int a;"], "sample" + suffix)

    def test_other_files_are_unchanged(self):
        for suffix in (".md", ".cs", ".py"):
            with self.subTest(suffix=suffix):
                self.assert_unchanged(self.SOURCE, "sample" + suffix)

    def test_plantuml_fence_is_removed(self):
        self.assertEqual(
            self.convert("a\n```plantuml\n@startuml\n@enduml\n```\n```c\nint b;\n```\n", "sample.md"),
            "a\n@startuml\n@enduml\n```c\nint b;\n```\n")


class EncodingTest(InputFilterTestCase):
    SOURCE = f"/** 日本語の説明。 */\n#if {LINUX}\nint a; /**< 表示 */\n#endif\n"
    CONVERTED = "/** 日本語の説明。 */\n\nint a; /**< 表示 */\n\n"

    def test_japanese_comments_are_kept(self):
        self.assertEqual(self.convert(self.SOURCE), self.CONVERTED)

    def test_output_is_utf8_in_other_default_encoding(self):
        # Windows の ANSI コード ページの代わりに、日本語を表せない文字コードを既定にする
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        result = self.run_filter(self.SOURCE.encode("utf-8"), env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.replace(b"\r\n", b"\n"), (self.CONVERTED + "\n").encode("utf-8"))

    def test_non_utf8_file_is_an_error(self):
        result = self.run_filter("/* 表 */\n".encode("cp932"))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
