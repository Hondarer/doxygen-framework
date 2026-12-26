#!/usr/bin/env python3
"""省略判定の対象とする doxyfw の入力の範囲を検証する。"""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

# Windows の subprocess は System32 を PATH より先に探すため、名前だけで起動すると
# WSL の bash.exe を選ぶことがある。PATH 上の bash (Git Bash など) を明示して使う。
# see: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw
BASH = shutil.which("bash") or "bash"

DOXYFW = Path(__file__).resolve().parents[1]


def list_inputs(script_path: Path) -> list[str]:
    result = subprocess.run(
        [BASH, str(script_path)],
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    return result.stdout.splitlines()


class SignatureInputsTest(unittest.TestCase):
    def test_lists_all_doxyfw_inputs_sorted(self):
        lines = list_inputs(DOXYFW / "bin_internal/list_signature_inputs.sh")
        self.assertEqual(lines, sorted(lines, key=lambda s: s.encode("utf-8")))
        for line in lines:
            path = Path(line)
            self.assertTrue(path.is_absolute() or line.startswith("/"), line)

        rel_paths = [Path(line).relative_to(DOXYFW).as_posix() for line in lines if DOXYFW in Path(line).parents]
        # ワークスペースが Windows の MSYS パスを返す環境にも対応するため、末尾要素で照合する。
        if not rel_paths:
            doxyfw_parts = DOXYFW.parts
            rel_paths = []
            for line in lines:
                parts = Path(line).parts
                idx = next(i for i in range(len(parts)) if parts[i] == doxyfw_parts[-1])
                rel_paths.append("/".join(parts[idx + 1:]))

        expected = ["makefile", "Doxyfile", "doxybook2-config.json"]
        for sub in ("bin", "bin_internal", "templates"):
            for path in (DOXYFW / sub).rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts:
                    expected.append(path.relative_to(DOXYFW).as_posix())

        self.assertEqual(sorted(rel_paths), sorted(expected))
        self.assertIn("bin/check-doxygen-backslash.py", rel_paths)
        self.assertIn("bin_internal/list_signature_inputs.sh", rel_paths)
        self.assertIn("templates/postprocess.sh", rel_paths)
        self.assertFalse(any(p.startswith(("docs/", "bin_test/", "tests/")) for p in rel_paths))
        self.assertFalse(any("__pycache__" in Path(p).parts for p in rel_paths))

    def test_added_and_excluded_files(self):
        with tempfile.TemporaryDirectory(prefix="doxyfw sig inputs ") as temp:
            root = Path(temp)
            for name in ("makefile", "Doxyfile", "doxybook2-config.json"):
                (root / name).write_text("x\n", encoding="utf-8")
            for sub in ("bin", "bin_internal", "templates", "docs", "bin_test", "tests"):
                (root / sub).mkdir()
            script = root / "bin_internal/list_signature_inputs.sh"
            shutil.copy2(DOXYFW / "bin_internal/list_signature_inputs.sh", script)
            (root / "bin/check.py").write_text("# check\n", encoding="utf-8")
            (root / "bin_internal/helper.sh").write_text("#!/bin/bash\n", encoding="utf-8")
            (root / "templates/nested").mkdir()
            (root / "templates/nested/extra.tmpl").write_text("tmpl\n", encoding="utf-8")
            (root / "bin_internal/__pycache__").mkdir()
            (root / "bin_internal/__pycache__/a.pyc").write_bytes(b"pyc")
            (root / "templates/__pycache__").mkdir()
            (root / "templates/__pycache__/b.pyc").write_bytes(b"pyc")
            (root / "docs/note.md").write_text("# doc\n", encoding="utf-8")
            (root / "bin_test/test_x.py").write_text("# test\n", encoding="utf-8")
            (root / "tests/case.txt").write_text("case\n", encoding="utf-8")

            lines = list_inputs(script)
            self.assertEqual(lines, sorted(lines, key=lambda s: s.encode("utf-8")))
            rels = [
                Path(line).as_posix().split(root.name + "/", 1)[1]
                for line in lines
            ]
            self.assertEqual(
                rels,
                [
                    "Doxyfile",
                    "bin/check.py",
                    "bin_internal/helper.sh",
                    "bin_internal/list_signature_inputs.sh",
                    "doxybook2-config.json",
                    "makefile",
                    "templates/nested/extra.tmpl",
                ],
            )


if __name__ == "__main__":
    unittest.main()
