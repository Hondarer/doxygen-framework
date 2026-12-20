"""公開ヘッダーの説明の欠落の検出 (run_doxyfw_make.sh の run_undoc_check) を検証する。"""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

DOXYFW = Path(__file__).resolve().parents[1]

# CATEGORY 付きの実行に必要な最小の Doxyfile.part。
PART = (
    'INPUT = include \\\n'
    '         ./README.md\n'
    'USE_MDFILE_AS_MAINPAGE = ./README.md\n'
    'EXTRACT_ALL = YES\n'
    'HAVE_DOT = NO\n'
)

# 修飾マクロは、実ヘッダーと同じく DOXYGEN 定義時に空へ展開する。
HEADER = """\
/**
 *  @file   sample.h
 *  @brief  検出の確認用ヘッダーです。
 */
#ifndef SAMPLE_H
#define SAMPLE_H

#ifdef DOXYGEN
    /** @brief 公開関数の修飾マクロです。 */
    #define SAMPLE_EXPORT
    /** @brief 呼び出し規約マクロです。 */
    #define SAMPLE_API
    /** @brief 関数マクロ形式の修飾です。 */
    #define SAMPLE_PUBLIC(type) type
#endif

/**
 *  @brief  マクロ修飾の void 関数です。
 *  @param[in]  value   値です。
 */
SAMPLE_EXPORT void SAMPLE_API sample_documented(int value);

/**
 *  @brief  関数マクロ修飾の関数です。
 *  @param[in]  value   値です。
 *  @return 値を返します。
 */
SAMPLE_PUBLIC(int) sample_public(int value);

/** @brief 説明の欠けた引数と戻り値を持つ関数です。 */
SAMPLE_EXPORT int SAMPLE_API sample_missing(int missing_param);

/** @brief 列挙型です。 */
enum sample_kind
{
    SAMPLE_KIND_A, /**< 説明あり。 */
    SAMPLE_KIND_B
};

#endif /* SAMPLE_H */
"""


class UndocumentedCheckTest(unittest.TestCase):
    def run_make(self, root, sub):
        env = dict(os.environ, DOXYFW_HOME=DOXYFW.as_posix())
        result = subprocess.run(
            ["make", "--no-print-directory", "-C", str(DOXYFW),
             "WORKSPACE_DIR=" + root.as_posix(),
             "CATEGORY=sample", "SUBCATEGORY=" + sub,
             "DOXYFW_TMP_ROOT=" + (root / "tmp").as_posix(),
             "DOXYFW_LOCK_ROOT=" + (root / "lock").as_posix()],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", timeout=180,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        return result

    def make_workspace(self, root):
        prod = root / "app" / "sample" / "prod"
        (prod / "include").mkdir(parents=True)
        (prod / "README.md").write_text("# Sample\n", encoding="utf-8")
        (prod / "include" / "sample.h").write_text(HEADER, encoding="utf-8")
        (prod / "Doxyfile.part.public").write_text(PART, encoding="utf-8")
        (prod / "Doxyfile.part.internal").write_text(PART, encoding="utf-8")
        return prod

    def test_public_part_reports_missing_documentation(self):
        with tempfile.TemporaryDirectory(prefix="doxyfw undoc ") as temp:
            root = Path(temp)
            self.make_workspace(root)
            self.run_make(root, "public")
            warn = root / "app" / "sample" / "doxy_public.warn"
            self.assertTrue(warn.is_file(), "doxy_public.warn が生成されていない")
            text = warn.read_text(encoding="utf-8")
            # 本当の欠落は検出する。
            self.assertIn("sample.h:", text)
            self.assertIn("SAMPLE_KIND_B", text)
            self.assertIn("sample_missing", text)
            # 修飾マクロの void 関数と関数マクロ修飾の関数は誤検出しない。
            self.assertNotIn("sample_documented", text)
            self.assertNotIn("sample_public", text)
            # 検出の警告は、通常の生成の警告と同じ形式で、絶対パスを保持する。
            for line in text.splitlines():
                if "sample.h:" in line:
                    self.assertTrue(line.startswith("/") or line[1:3] == ":/", line)

    def test_internal_part_does_not_run_check(self):
        with tempfile.TemporaryDirectory(prefix="doxyfw undoc ") as temp:
            root = Path(temp)
            self.make_workspace(root)
            self.run_make(root, "internal")
            # 内部用の生成単位では検出を行わない。EXTRACT_ALL = YES の通常の生成は欠落を警告しない。
            warn = root / "app" / "sample" / "doxy_internal.warn"
            text = warn.read_text(encoding="utf-8") if warn.exists() else ""
            self.assertNotIn("SAMPLE_KIND_B", text)
            self.assertNotIn("sample_missing", text)

    def test_check_does_not_create_extra_outputs(self):
        with tempfile.TemporaryDirectory(prefix="doxyfw undoc ") as temp:
            root = Path(temp)
            prod = self.make_workspace(root)
            self.run_make(root, "public")
            # 検出用の実行は、prod とワークスペースに追加の生成物を作らない。
            self.assertEqual(sorted(p.name for p in prod.iterdir()),
                             ["Doxyfile.part.internal", "Doxyfile.part.public", "README.md", "include"])
            self.assertTrue((root / "pages" / "doxygen" / "sample_public" / "index.html").is_file())

    def test_record_level_deduplication(self):
        import shutil
        bash = shutil.which("bash") or "bash"
        script_text = (DOXYFW / "bin_internal/run_doxyfw_make.sh").read_text(encoding="utf-8")
        start = script_text.index("capture_doxygen_warn_log() {")
        end = script_text.index("replace_warn_file() {")
        helper = script_text[start:end]

        with tempfile.TemporaryDirectory(prefix="doxyfw undoc dedup ") as temp:
            root = Path(temp)
            normal_log = root / "normal.log"
            undoc_log = root / "undoc.log"
            out_warn = root / "doxy_public.warn"

            normal_log.write_text(
                "/path space/a.h:10: warning: undocumented parameters:\r\n"
                "  parameter 'a'\r\n"
                "/path space/b.h:20: error: fatal syntax error\r\n",
                encoding="utf-8",
                newline="\n",
            )
            undoc_log.write_text(
                # 完全一致 -> 除外
                "/path space/a.h:10: warning: undocumented parameters:\r\n"
                "  parameter 'a'\r\n"
                # 先頭行が同じで続きの行が異なる -> 残す (二重 CR を含んでも空行にしない)
                "/path space/a.h:10: warning: undocumented parameters:\r\r\n"
                "  parameter 'b'\r\r\n"
                # 先頭行が異なり続きの行が同じ -> 残す
                "/path space/c.h:30: warning: other function undocumented:\r\n"
                "  parameter 'a'\r\n",
                encoding="utf-8",
                newline="\n",
            )
            driver = (
                f"{helper}\n"
                'capture_doxygen_warn_log capture "$1" "$3"\n'
                'capture_doxygen_warn_log append "$2" "$3"\n'
            )
            result = subprocess.run(
                [bash, "-c", driver, "_", str(normal_log), str(undoc_log), str(out_warn)],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                encoding="utf-8", timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            text = out_warn.read_text(encoding="utf-8")
            self.assertNotIn("\r", text)
            self.assertEqual(
                text.splitlines(),
                [
                    "/path space/a.h:10: warning: undocumented parameters:",
                    "  parameter 'a'",
                    "/path space/b.h:20: error: fatal syntax error",
                    "/path space/a.h:10: warning: undocumented parameters:",
                    "  parameter 'b'",
                    "/path space/c.h:30: warning: other function undocumented:",
                    "  parameter 'a'",
                ],
            )


if __name__ == "__main__":
    unittest.main()
