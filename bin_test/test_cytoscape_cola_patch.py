#!/usr/bin/env python3
"""同梱した cytoscape-cola から独自の変更を取り消すと、上流の配布物に戻ることを確かめる。"""

import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

DOXYFW = Path(__file__).resolve().parents[1]
BUNDLED = DOXYFW / "templates/cytoscape-cola.js"
PATCH = DOXYFW / "patches/cytoscape-cola-2.5.1.patch"

# npm の cytoscape-cola 2.5.1 に含まれる cytoscape-cola.js の SHA-256。
# see: https://www.npmjs.com/package/cytoscape-cola/v/2.5.1
UPSTREAM_SHA256 = "bb820d9f649827582d005682e26a0cea915539a0dbda32a17964ad2210bbcd08"


class CytoscapeColaPatchTest(unittest.TestCase):
    def test_reversed_patch_restores_upstream_file(self):
        with tempfile.TemporaryDirectory(prefix="doxyfw cola patch ") as temp:
            target = Path(temp) / BUNDLED.name
            shutil.copyfile(BUNDLED, target)
            # core.autocrlf が true の Windows では、git apply が改行を変えることがあるため、無効にする。
            # see: https://git-scm.com/docs/git-config#Documentation/git-config.txt-coreautocrlf
            result = subprocess.run(
                ["git", "-c", "core.autocrlf=false", "apply", "--reverse", str(PATCH)],
                cwd=temp,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), UPSTREAM_SHA256)


if __name__ == "__main__":
    unittest.main()
