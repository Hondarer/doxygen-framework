"""make doxy の中で行う、バックスラッシュの検査 (run_doxyfw_make.sh の run_backslash_check) を検証する。"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

DOXYFW = Path(__file__).resolve().parents[1]

PART = (
    'INPUT = include \\\n'
    '         ./README.md\n'
    'USE_MDFILE_AS_MAINPAGE = ./README.md\n'
    'EXTRACT_ALL = YES\n'
    'HAVE_DOT = NO\n'
)

HEADER = """\
/**
 *  @file   sample.h
 *  @brief  検査の確認用ヘッダーです。
 */

/**
 *  @brief  区切り文字を返します。
 *  @return 区切り文字 %s を返します。
 */
char sample_separator(void);
"""


class BackslashCheckTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="doxyfw backslash ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.warn = self.root / "app" / "sample" / "doxy_public.warn"
        self.html = self.root / "pages" / "doxygen" / "sample_public" / "index.html"

    def run_make(self, text, env=None):
        prod = self.root / "app" / "sample" / "prod"
        (prod / "include").mkdir(parents=True)
        # 既定の IMAGE_PATH が指すディレクトリ。ないと、検査と関係のない警告が出る。
        (prod / "src").mkdir()
        (prod / "README.md").write_text("# Sample\n", encoding="utf-8")
        (prod / "include" / "sample.h").write_text(HEADER % text, encoding="utf-8")
        (prod / "Doxyfile.part.public").write_text(PART, encoding="utf-8")
        return subprocess.run(
            ["make", "--no-print-directory", "-C", str(DOXYFW),
             "WORKSPACE_DIR=" + self.root.as_posix(),
             "CATEGORY=sample", "SUBCATEGORY=public",
             "DOXYFW_TMP_ROOT=" + (self.root / "tmp").as_posix(),
             "DOXYFW_LOCK_ROOT=" + (self.root / "lock").as_posix()],
            env=dict(os.environ, DOXYFW_HOME=DOXYFW.as_posix(), **(env or {})),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", timeout=180,
        )

    def test_reports_finding_and_continues(self):
        result = self.run_make(r'`"\\"`')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(self.html.is_file(), result.stdout)
        lines = [line for line in self.warn.read_text(encoding="utf-8").splitlines() if "後ろの記法の表示" in line]
        self.assertEqual(len(lines), 1, result.stdout)
        self.assertIn("/app/sample/prod/include/sample.h:8: warning: ", lines[0])
        self.assertTrue(lines[0].startswith("/") or lines[0][1:3] == ":/", lines[0])
        self.assertIn("sample.h:8: warning: ", result.stdout)

    def test_no_warn_file_without_findings(self):
        result = self.run_make(r"`'\\'`")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(self.html.is_file(), result.stdout)
        self.assertFalse(self.warn.exists(), result.stdout)

    def test_checker_failure_stops_make(self):
        # 検査コマンドだけを失敗させる python3 を、PATH の先頭に置く。
        tools = self.root / "tools"
        tools.mkdir()
        python = Path(shutil.which("python3")).as_posix()
        wrapper = tools / "python3"
        wrapper.write_text(
            "#!/bin/bash\n"
            'case "$1" in */check-doxygen-backslash.py) exit 3 ;; esac\n'
            f'exec "{python}" "$@"\n', encoding="utf-8", newline="\n")
        wrapper.chmod(0o755)
        result = self.run_make("`/`", {"PATH": str(tools) + os.pathsep + os.environ["PATH"]})
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("check-doxygen-backslash.py failed (exit code 3)", result.stdout)
        self.assertFalse(self.html.exists(), result.stdout)


if __name__ == "__main__":
    unittest.main()
