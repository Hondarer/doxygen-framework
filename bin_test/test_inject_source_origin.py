"""inject-source-origin.py の git-origin の付与を検証する。"""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "templates" / "inject-source-origin.py"


def _run(markdown_dir, rundir, workspace_dir):
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(markdown_dir), str(rundir), str(workspace_dir)],
        capture_output=True, text=True, encoding="utf-8", check=False)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


class InjectSourceOriginTest(unittest.TestCase):
    """ワークスペースの内と外の入力で git-origin の有無を確かめる。"""

    def test_origin_inside_workspace_gets_relative_git_origin(self):
        """ワークスペースの中の入力には、ワークスペースからの相対パスを付ける。"""
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "ws"
            rundir = workspace / "app" / "sample" / "prod"
            _write(rundir / "include" / "sample.h", "/* sample */\n")
            md = Path(tmp) / "out" / "Files" / "include" / "sample.h.md"
            _write(md, "# sample.h\n")

            result = _run(Path(tmp) / "out", rundir, workspace)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('git-origin: "app/sample/prod/include/sample.h"\n',
                          md.read_text(encoding="utf-8"))

    def test_origin_outside_workspace_has_no_git_origin(self):
        """ワークスペースの外の入力には git-origin を付けず、失敗もしない。"""
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "ws"
            workspace.mkdir()
            rundir = Path(tmp) / "elsewhere"
            _write(rundir / "include" / "sample.h", "/* sample */\n")
            md = Path(tmp) / "out" / "Files" / "include" / "sample.h.md"
            _write(md, "# sample.h\n")

            result = _run(Path(tmp) / "out", rundir, workspace)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("git-origin", md.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
