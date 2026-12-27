#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import csv
import contextlib
import html
import io
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "templates" / "generate-dependency-report.py"
SPEC = importlib.util.spec_from_file_location("generate_dependency_report", SCRIPT_PATH)
generate_dependency_report = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = generate_dependency_report
SPEC.loader.exec_module(generate_dependency_report)

NORMALIZER_SCRIPT_PATH = Path(__file__).resolve().parents[1] / "templates" / "normalize-function-references.py"
NORMALIZER_SPEC = importlib.util.spec_from_file_location("normalize_function_references", NORMALIZER_SCRIPT_PATH)
normalize_function_references = importlib.util.module_from_spec(NORMALIZER_SPEC)
sys.modules[NORMALIZER_SPEC.name] = normalize_function_references
NORMALIZER_SPEC.loader.exec_module(normalize_function_references)


def write_xml(directory, name, content):
    (directory / name).write_text(content, encoding="utf-8")


def call_pairs(data):
    """マクロを隠したときの、関数の間の呼び出しの組を返す。"""
    kinds = {row["id"]: row["kind"] for row in data["elements"]}
    return {
        (edge["from"], edge["to"])
        for edge in [*data["edges"], *data["macroEdges"]]
        if kinds[edge["from"]] == kinds[edge["to"]] == "function"
    }


class GenerateDependencyReportTest(unittest.TestCase):
    def test_dependency_levels_and_classes(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "file_a.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__a_8c" kind="file">
    <compoundname>file_a.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="a_leaf" static="yes">
        <name>leaf</name>
        <location file="src/file_a.c" line="10" bodyfile="src/file_a.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="a_local" static="yes">
        <name>local_user</name>
        <references refid="a_leaf" compoundref="file__a_8c">leaf</references>
        <location file="src/file_a.c" line="20" bodyfile="src/file_a.c" bodystart="20"/>
      </memberdef>
      <memberdef kind="function" id="a_cross" static="no">
        <name>cross_user</name>
        <references refid="b_leaf" compoundref="file__b_8c">other_leaf</references>
        <location file="src/file_a.c" line="30" bodyfile="src/file_a.c" bodystart="30"/>
      </memberdef>
      <memberdef kind="function" id="a_to_lib" static="no">
        <name>app_user</name>
        <references refid="c_leaf" compoundref="file__c_8c">lib_leaf</references>
        <location file="src/file_a.c" line="40" bodyfile="src/file_a.c" bodystart="40"/>
      </memberdef>
      <memberdef kind="function" id="a_to_include" static="no">
        <name>src_to_include_user</name>
        <references refid="api_export" compoundref="api_8h">api_export</references>
        <location file="src/file_a.c" line="50" bodyfile="src/file_a.c" bodystart="50"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "file_b.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__b_8c" kind="file">
    <compoundname>file_b.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="b_leaf" static="no">
        <name>other_leaf</name>
        <location file="src/file_b.c" line="10" bodyfile="src/file_b.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "file_c.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__c_8c" kind="file">
    <compoundname>file_c.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="c_leaf" static="no">
        <name>lib_leaf</name>
        <location file="libsrc/file_c.c" line="10" bodyfile="libsrc/file_c.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="c_user" static="no">
        <name>lib_user</name>
        <references refid="d_leaf" compoundref="file__d_8c">lib_other_leaf</references>
        <location file="libsrc/file_c.c" line="20" bodyfile="libsrc/file_c.c" bodystart="20"/>
      </memberdef>
      <memberdef kind="function" id="c_to_internal" static="no">
        <name>lib_to_internal_user</name>
        <references refid="internal_static_leaf" compoundref="internal_8h">internal_static_leaf</references>
        <location file="libsrc/file_c.c" line="30" bodyfile="libsrc/file_c.c" bodystart="30"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "api_8h.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="api_8h" kind="file">
    <compoundname>api.h</compoundname>
    <sectiondef>
      <memberdef kind="function" id="api_export" static="no">
        <name>api_export</name>
        <location file="include/api.h" line="10" bodyfile="include/api.h" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="api_to_lib" static="no">
        <name>api_to_lib</name>
        <references refid="c_leaf" compoundref="file__c_8c">lib_leaf</references>
        <location file="include/api.h" line="20" bodyfile="include/api.h" bodystart="20"/>
      </memberdef>
      <memberdef kind="function" id="api_static_leaf" static="yes">
        <name>api_static_leaf</name>
        <location file="include/api.h" line="30" bodyfile="include/api.h" bodystart="30"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "internal_8h.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="internal_8h" kind="file">
    <compoundname>internal.h</compoundname>
    <sectiondef>
      <memberdef kind="function" id="internal_to_lib" static="no">
        <name>internal_to_lib</name>
        <references refid="c_leaf" compoundref="file__c_8c">lib_leaf</references>
        <location file="include_internal/internal.h" line="10" bodyfile="include_internal/internal.h" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="internal_to_include" static="no">
        <name>internal_to_include</name>
        <references refid="api_export" compoundref="api_8h">api_export</references>
        <location file="include_internal/internal.h" line="20" bodyfile="include_internal/internal.h" bodystart="20"/>
      </memberdef>
      <memberdef kind="function" id="internal_to_peer_internal" static="no">
        <name>internal_to_peer_internal</name>
        <references refid="peer_internal_leaf" compoundref="peer__internal_8h">peer_internal_leaf</references>
        <location file="include_internal/internal.h" line="30" bodyfile="include_internal/internal.h" bodystart="30"/>
      </memberdef>
      <memberdef kind="function" id="internal_static_leaf" static="yes">
        <name>internal_static_leaf</name>
        <location file="include_internal/internal.h" line="40" bodyfile="include_internal/internal.h" bodystart="40"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "peer_internal_8h.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="peer__internal_8h" kind="file">
    <compoundname>peer_internal.h</compoundname>
    <sectiondef>
      <memberdef kind="function" id="peer_internal_leaf" static="yes">
        <name>peer_internal_leaf</name>
        <location file="include_internal/peer_internal.h" line="10" bodyfile="include_internal/peer_internal.h" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "file_d.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__d_8c" kind="file">
    <compoundname>file_d.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="d_leaf" static="no">
        <name>lib_other_leaf</name>
        <location file="libsrc/file_d.c" line="10" bodyfile="libsrc/file_d.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            expected = {
                # id: (範囲, 深さ, level, 呼び出しの分類, 呼び出し種別)
                "a_leaf": ("file", 0, 0, "leaf-static", "none"),
                "a_local": ("file", 1, 1, "file-local", "same-file"),
                "a_cross": ("app", 1, 2001, "src-file-caller", "src-file-caller"),
                "a_to_lib": ("app", 1, 2001, "other-to-libsrc-caller", "other-to-libsrc-caller"),
                "a_to_include": ("app", 1, 2001, "libsrc-file-caller", "libsrc-file-caller"),
                "b_leaf": ("app", 0, 2000, "leaf-global", "none"),
                "c_leaf": ("app", 0, 2000, "leaf-global", "none"),
                "c_user": ("app", 1, 2001, "libsrc-file-caller", "libsrc-file-caller"),
                "c_to_internal": ("app", 1, 2001, "libsrc-file-caller", "libsrc-file-caller"),
                "d_leaf": ("app", 0, 2000, "leaf-global", "none"),
                "api_export": ("public", 0, 3000, "leaf-global", "none"),
                "api_static_leaf": ("public", 0, 3000, "include-static-leaf", "none"),
                "api_to_lib": ("public", 1, 3001, "libsrc-file-caller", "libsrc-file-caller"),
                "internal_static_leaf": ("app", 0, 2000, "include-internal-static-leaf", "none"),
                "internal_to_lib": ("app", 1, 2001, "libsrc-file-caller", "libsrc-file-caller"),
                "internal_to_include": ("app", 1, 2001, "libsrc-file-caller", "libsrc-file-caller"),
                "internal_to_peer_internal": ("app", 1, 2001, "libsrc-file-caller", "libsrc-file-caller"),
                "peer_internal_leaf": ("app", 0, 2000, "include-internal-static-leaf", "none"),
            }
            self.assertEqual(set(by_id), set(expected))
            for element_id, values in expected.items():
                row = by_id[element_id]
                self.assertEqual(
                    (row["scope"], row["depth"], row["level"], row["callClass"], row["callKind"]),
                    values,
                    msg=element_id,
                )
                self.assertEqual(row["kind"], "function")
            self.assertEqual(by_id["c_to_internal"]["area"], "libsrc")
            self.assertEqual(by_id["a_to_include"]["area"], "src")
            self.assertEqual(by_id["internal_to_lib"]["area"], "include_internal")
            self.assertEqual(by_id["api_to_lib"]["area"], "include")
            self.assertEqual(by_id["a_cross"]["crossFileCalleeCount"], 1)
            self.assertEqual(by_id["a_local"]["crossFileCalleeCount"], 0)
            self.assertEqual(by_id["c_leaf"]["callerCount"], 3)
            self.assertEqual(data["summary"]["elementCount"], 18)
            self.assertEqual(data["summary"]["kinds"], {"function": 18})
            self.assertEqual(data["summary"]["scopes"], {"app": 13, "file": 2, "public": 3})
            file_by_path = {row["path"]: row for row in data["files"]}
            self.assertEqual(file_by_path["include/api.h"]["scopes"], {"public": 3})
            self.assertEqual(file_by_path["include_internal/internal.h"]["scopes"], {"app": 4})
            self.assertEqual(file_by_path["include_internal/internal.h"]["area"], "include_internal")
            self.assertEqual(
                file_by_path["src/file_a.c"]["callClasses"],
                {
                    "file-local": 1,
                    "leaf-static": 1,
                    "libsrc-file-caller": 1,
                    "other-to-libsrc-caller": 1,
                    "src-file-caller": 1,
                },
            )
            self.assertTrue((output_dir / "index.html").is_file())
            self.assertTrue((output_dir / "dependency-data.js").is_file())
            for base_name in ("elements", "edges", "groups", "files"):
                csv_path = output_dir / "dependency-{}.csv".format(base_name)
                bom_path = output_dir / "dependency-{}-utf8-bom.csv".format(base_name)
                self.assertTrue(csv_path.is_file(), msg=base_name)
                self.assertFalse(csv_path.read_bytes().startswith(b"\xef\xbb\xbf"), msg=base_name)
                self.assertEqual(bom_path.read_bytes(), b"\xef\xbb\xbf" + csv_path.read_bytes(), msg=base_name)
            self.assertTrue((output_dir / "cytoscape.min.js").is_file())
            self.assertTrue((output_dir / "cytoscape.LICENSE.txt").is_file())
            self.assertTrue((output_dir / "webcola.min.js").is_file())
            self.assertTrue((output_dir / "webcola.LICENSE.txt").is_file())
            self.assertTrue((output_dir / "cytoscape-cola.js").is_file())
            self.assertTrue((output_dir / "cytoscape-cola.LICENSE.txt").is_file())
            cola_js = (output_dir / "cytoscape-cola.js").read_text(encoding="utf-8")
            self.assertIn("options.animate || options.deferPositions", cola_js)
            self.assertIn("deferPositions: false", cola_js)
            # compound (ファイル) の grab をシミュレーションへ伝えないローカル パッチ。
            # これが無いと計算中のファイル押下保持で cola が早期終了する。
            self.assertIn("ignoreCompoundDrags: false", cola_js)
            self.assertIn("options.ignoreCompoundDrags", cola_js)

            data_js = (output_dir / "dependency-data.js").read_text(encoding="utf-8")
            self.assertTrue(data_js.startswith("window.DoxyfwDependencyData = "))
            payload = data_js.removeprefix("window.DoxyfwDependencyData = ").rstrip(";\n")
            payload_data = json.loads(payload)
            self.assertEqual(payload_data["meta"]["formatVersion"], 2)
            self.assertEqual(payload_data["summary"]["elementCount"], 18)
            for key in ("elements", "edges", "macroEdges", "files", "groups", "cycles"):
                self.assertIn(key, payload_data)
            for key in ("functions", "fileEdges", "sccs"):
                self.assertNotIn(key, payload_data)

            index_html = (output_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn('<span class="dep-meta">対象: sample</span></h1>', index_html)
            self.assertNotIn('<p class="dep-meta">', index_html)
            for label in ("要素一覧", "ファイル一覧", "グループ一覧", "全体マップ"):
                self.assertIn(">{}</button>".format(label), index_html)
            self.assertIn('<div class="dep-download-menu">', index_html)
            for label in ("要素", "依存", "グループ", "ファイル"):
                self.assertIn(
                    '<button type="button" class="dep-download-menu-button" aria-expanded="false"'
                    ' title="{0}の一覧の CSV をダウンロード">{0} CSV</button>'.format(label),
                    index_html,
                )
            self.assertIn(".dep-download-menu-items .dep-download", index_html)
            self.assertIn(".dep-download-menu-items .dep-download:hover", index_html)
            self.assertIn("border-color: transparent;", index_html)
            self.assertIn('function closeDownloadMenus(exceptMenu)', index_html)
            self.assertIn('if (event.target.closest(".dep-download-menu")) return;', index_html)
            self.assertIn('data-download-kind="json"', index_html)
            for base_name in ("elements", "edges", "groups", "files"):
                with_bom = 'href="dependency-{}-utf8-bom.csv"'.format(base_name)
                without_bom = 'href="dependency-{}.csv"'.format(base_name)
                self.assertLess(index_html.index(with_bom), index_html.index(without_bom))
                self.assertIn('data-download-kind="{}-csv" data-download-bom="true"'.format(base_name), index_html)
                self.assertIn('data-download-kind="{}-csv" title='.format(base_name), index_html)
            for name in ("ELEMENT", "EDGE", "GROUP", "FILE"):
                self.assertIn("const {}_CSV_FIELDS = [".format(name), index_html)
            self.assertIn("function csvCell(value)", index_html)
            self.assertIn("function generatedDownloadBlob(link)", index_html)
            self.assertIn("function triggerBlobDownload(blob, name)", index_html)
            self.assertIn('if (window.location.protocol !== "http:" && window.location.protocol !== "https:") {\n        fallbackDownload();', index_html)
            self.assertIn('text = "\\ufeff" + text;', index_html)
            self.assertIn('id="elementListPanel"', index_html)
            self.assertIn('id="fileListPanel"', index_html)
            self.assertIn('id="fileRows"', index_html)
            self.assertIn('id="fileDetail"', index_html)
            self.assertIn('id="fileSearch"', index_html)
            self.assertIn('id="clearHiddenElementFilters"', index_html)
            self.assertIn('id="clearHiddenFileFilters"', index_html)
            self.assertIn("function clearElementFilters()", index_html)
            self.assertIn("function clearFileListFilters()", index_html)
            self.assertIn('data-file-sort-key="path"', index_html)
            self.assertIn("function renderFileRows(opts)", index_html)
            self.assertIn("function syncSelectedFileRowScroll(forceScroll)", index_html)
            self.assertIn("function elementDetailHtml(element)", index_html)
            self.assertIn("function fileDetailHtml(filePath, elements)", index_html)
            self.assertIn("function groupDetailHtml(groupId)", index_html)
            self.assertIn("function boxEdgeDetailHtml(edgeKey)", index_html)
            self.assertIn("function activateTab(tabId)", index_html)
            self.assertIn('content: "初期化しています...";', index_html)
            self.assertIn('content: "レイアウトしています...";', index_html)
            self.assertIn('const immediateOverviewUpdate = tabId === "overviewPanel" && activeTab !== "overviewPanel";', index_html)
            self.assertIn("refreshActiveGraph({ immediate: immediateOverviewUpdate });", index_html)
            self.assertIn("function syncOverviewElements(targetElements, opts)", index_html)
            self.assertIn("animatePositions: !(opts && opts.hideDuringUpdate)", index_html)
            self.assertIn("instantPositions: Boolean(opts && opts.hideDuringUpdate)", index_html)
            self.assertIn("const instantPositions = Boolean(opts && opts.instantPositions);", index_html)
            # seed 表示中のファイル自身の再クリック対策。cola へ compound grab を伝えず、
            # 純タップでは userMoved を残さず、live アンカーは実ドラッグ判定 + フレーム冒頭に
            # スナップショットした親位置で行う。
            self.assertIn("ignoreCompoundDrags: true,", index_html)
            self.assertIn("if (isOverviewNodeDragging(node)) rememberOverviewUserMovedPositions(node);", index_html)
            self.assertIn("&& (isOverviewNodeDragging(parent.id()) || overviewUserMovedNodePositions.has(parent.id()))", index_html)
            self.assertIn("const snapshotParentPositions = () => {", index_html)
            self.assertIn('if (node.grabbed() && !node.data("parent") && isOverviewNodeDragging(node.id())) return undefined;', index_html)
            # 保持ドラッグ中に cola が完了してもファイルが飛ばないよう、anchor 適用は
            # ドラッグ中のファイルもカーソル位置へ再センタリングする (直接ドラッグされた子のみ守る)。
            self.assertIn("const nodeDragging = isOverviewNodeDragging(node);", index_html)
            self.assertIn("if (!nodeDragging && isOverviewNodeDragging(child)) return undefined;", index_html)
            self.assertNotIn("if (isOverviewNodeDragging(node)) continue;", index_html)
            self.assertIn("function overviewSelectionSignature()", index_html)
            self.assertIn("function isOverviewRenderedSelectionCurrent()", index_html)
            self.assertIn("function renderOverviewGraph(opts)", index_html)
            self.assertIn("const requestedImmediate = Boolean(opts && opts.immediate);", index_html)
            self.assertIn("const immediate = requestedImmediate && !alreadyLaidOut;", index_html)
            self.assertIn("const hideDuringUpdate = requestedImmediate;", index_html)
            self.assertIn("const renderOpts = { immediate, hideDuringUpdate, initializeUnselectedFirst: immediate && selectionSignatureHasSelection(overviewSelectionSignature()), onComplete: finishImmediateRefresh, selectionSignature: overviewSelectionSignature(), force: revealed, suppressFade: true };", index_html)
            self.assertIn("const resetStarted = renderOverviewGraph(renderOpts);", index_html)
            self.assertIn("const viewportBeforeUpdate = hideDuringUpdate ? overviewViewport() : null;", index_html)
            self.assertIn("function scheduleOverviewRelayoutReveal(opts)", index_html)
            self.assertIn("scheduleOverviewRelayoutReveal({ viewport: viewportBeforeUpdate });", index_html)
            self.assertIn("restoreOverviewViewport(viewport);", index_html)
            self.assertIn("onComplete: markPhaseCLayoutDone,", index_html)
            self.assertIn('overviewGraph.classList.add("layout-initializing");', index_html)
            self.assertIn('overviewGraph.classList.add("layout-relayouting");', index_html)
            self.assertIn("if (hideDuringUpdate) {", index_html)
            # 選択変更のスキップ判定は、完了済み (rendered) だけでなく進行中 (pending) の
            # 対象も考慮する。これにより seed 窓内の選択変更で再 sync が確実に走る。
            self.assertIn("function isOverviewSelectionPendingOrRendered()", index_html)
            self.assertIn("overviewPendingSelectionSignature === overviewSelectionSignature()", index_html)
            # 初期化済みの全体マップへ別タブから戻る場合は初期化用 immediate を落とすが、
            # hideDuringUpdate により最終断面まで隠したまま非アニメーションで選択を反映する。
            self.assertIn(
                "const alreadyLaidOut = Boolean(overviewLayoutInitialized && overviewCy && overviewCy.elements().length > 0);",
                index_html,
            )
            self.assertIn("const requestedImmediate = Boolean(opts && opts.immediate);", index_html)
            self.assertIn("const immediate = requestedImmediate && !alreadyLaidOut;", index_html)
            self.assertIn("const hideDuringUpdate = requestedImmediate;", index_html)
            # 「レイアウト再実行」実行中に選択が変わると relayout の実行状態が孤児化して固着する。
            # 差し替え経路 (runLatestOverviewSync / resetOverviewGraph) で明示的に解放する。
            self.assertIn(
                "if (overviewLayoutRunning) setOverviewLayoutRunning(false);",
                index_html,
            )
            # inert 時はツールバー コンテナーでなくボタンに pointer-events:none を当て、クリックが
            # 背後のグラフへ貫通して背景タップ (選択解除) を発火しないようにする。
            self.assertIn(
                ".dep-graph-shell.controls-inert .dep-graph-toolbar button {",
                index_html,
            )
            # 復活発生時 (revealed) はスキップせず再 sync を強制する。
            self.assertIn("if (!revealed && isOverviewSelectionPendingOrRendered())", index_html)
            self.assertIn("if (!(opts && opts.force) && isOverviewSelectionPendingOrRendered()) {\n      return false;\n    }", index_html)
            # reveal 待ちは完了 (rendered) を待つ必要があるため rendered ベースのまま。
            self.assertIn("function isOverviewRenderedSelectionCurrent()", index_html)
            # 進行中レイアウトの実停止 (旧 cola の churn を止める)。
            self.assertIn("function stopOverviewActiveLayout()", index_html)
            self.assertIn("overviewPendingSelectionSignature = selectionSignature;", index_html)
            self.assertNotIn(
                "if (isOverviewRenderedSelectionCurrent()) {\n      overviewCy.resize();",
                index_html,
            )
            self.assertNotIn(
                "if (immediate && isOverviewRenderedSelectionCurrent()) {\n        overviewCy.resize();",
                index_html,
            )
            self.assertIn("const finishImmediateRefresh = () =>", index_html)
            self.assertIn("requestFrame(() => requestFrame(refresh));", index_html)
            self.assertIn("activateElementList", index_html)
            self.assertIn("activateFileList", index_html)
            self.assertIn('id="overviewGraphMenu"', index_html)
            self.assertIn('data-menu-scope="background" data-svg-scope="viewport"', index_html)
            self.assertIn('data-menu-scope="background" data-svg-scope="full"', index_html)
            self.assertIn('data-png-scope="viewport"', index_html)
            self.assertIn('data-png-scope="full"', index_html)
            self.assertIn('data-action="fit"', index_html)
            self.assertIn('data-action="relayout"', index_html)
            self.assertIn('data-action="reset"', index_html)
            self.assertIn('role="separator"', index_html)
            self.assertIn("function buildOverviewSvg(scope)", index_html)
            self.assertIn("function downloadOverviewSvg(scope)", index_html)
            self.assertIn("function downloadOverviewPng(scope)", index_html)
            self.assertIn("overviewCy.png({", index_html)
            self.assertIn("padding: 2px 6px;", index_html)
            self.assertIn('"text-margin-y": -2', index_html)
            self.assertIn("function overviewFitElements()", index_html)
            self.assertIn("function fitOverviewGraph()", index_html)
            self.assertNotIn("function fitSelectedOverviewFileIfNeeded()", index_html)
            self.assertIn("function overviewViewport()", index_html)
            self.assertIn("function restoreOverviewViewport(viewport)", index_html)
            self.assertIn("const OVERVIEW_STATE_CLASSES = new Set([", index_html)
            self.assertIn("function overviewStructuralClasses(classes)", index_html)
            self.assertIn("function overviewStructureElement(element)", index_html)
            self.assertIn("function requestOverviewFrame(callback)", index_html)
            self.assertIn("function setOverviewControlsInert(inert)", index_html)
            self.assertIn("function setOverviewGraphInteractionLocked(locked)", index_html)
            self.assertIn("function setOverviewLayoutRunning(running)", index_html)
            self.assertIn("isRelayoutHidden: () => Boolean(overviewGraph && overviewGraph.classList.contains(\"layout-relayouting\")),", index_html)
            self.assertIn("isPositionAnimationActive: () => Boolean(overviewPositionAnimation && overviewPositionAnimation.active),", index_html)
            self.assertNotIn("function clearOverviewLayoutPendingLabel()", index_html)
            self.assertIn("function exponentialEaseOutProgress(t, impact)", index_html)
            self.assertIn("function overviewNodeDragIds(node)", index_html)
            self.assertIn("function isOverviewNodeDragging(nodeOrId)", index_html)
            self.assertIn("function hasOverviewDraggingNodes()", index_html)
            self.assertIn("let overviewElementGrabInterruptedLayout = false;", index_html)
            self.assertIn("let overviewDeferredPositionAnimation = null;", index_html)
            self.assertIn("function markOverviewElementLayoutInterrupted(node)", index_html)
            self.assertIn("parent.children().nodes().forEach((child) => overviewPendingRelayoutNodeIds.add(child.id()));", index_html)
            self.assertIn('node.data("parent")', index_html)
            self.assertIn("function rememberOverviewUserMovedPositions(node)", index_html)
            self.assertIn('if (element.data("parent")) continue;', index_html)
            self.assertIn("function forgetOverviewNodeRuntimeState(node)", index_html)
            self.assertIn("function applyOverviewUserMovedPositions(startPositions, anchorCenters)", index_html)
            self.assertIn("function applyOverviewDeferredDragPositions(deferred)", index_html)
            self.assertIn("function handleOverviewNodeGrab(node)", index_html)
            self.assertIn("function handleOverviewNodeDrag(node)", index_html)
            self.assertIn("function handleOverviewNodeFree(node)", index_html)
            self.assertIn('overviewCy.on("grab", "node"', index_html)
            self.assertIn('overviewCy.on("drag", "node"', index_html)
            self.assertIn('overviewCy.on("free", "node"', index_html)
            # タップ起因の grab はドラッグ扱いしない (登録は drag で行う)。
            self.assertNotIn("for (const id of overviewNodeDragIds(node)) overviewDraggingNodeIds.add(id);", index_html)
            self.assertIn("Math.exp(-rate * clamped)", index_html)
            self.assertIn("const p = exponentialEaseOutProgress(t, impact);", index_html)
            # seed 配置窓のアニメーション中にファイルを掴んでも、アニメーションを破棄せず親ファイルの
            # 最新位置にアンカーした目標で関数を動かす (固着の修正)。
            self.assertIn(
                "overviewPositionAnimation = { active: true, frameId: null, targetPositions, opts: Object.assign({}, opts || {}) };",
                index_html,
            )
            self.assertIn("const parentAnchored = parent && parent.length", index_html)
            self.assertIn("return { x: pp.x + (c.x - pc.x), y: pp.y + (c.y - pc.y) };", index_html)
            # start も live アンカーし、ドラッグ後の補間が「一瞬戻る」のを防ぐ。
            self.assertIn("const liveStart = (node) => liveAnchored(node, startPositions);", index_html)
            self.assertIn("const start = liveStart(node) || target;", index_html)
            # ドラッグ中のルート ファイルだけをアニメーション対象から外す (compound の子は live アンカー)。
            # 純タップ (grab のみ) のファイルは通常どおり動かす。
            self.assertIn('if (node.grabbed() && !node.data("parent") && isOverviewNodeDragging(node.id())) return undefined;', index_html)
            # ファイルを seed 配置窓でドラッグして cola 完了前に離した場合、finishLayout の
            # restoreOverviewNodePositions が子を古い seed 座標へ戻して「一瞬戻る」のを防ぐため、
            # ユーザー移動分だけ子の start 座標も並進させる。
            self.assertIn("if (previous && element.isParent()) {", index_html)
            self.assertIn(
                "if (childStart) startPositions.set(child.id(), { x: childStart.x + dx, y: childStart.y + dy });",
                index_html,
            )
            # compound 親のドラッグで伝播する子イベントは関数操作と区別して無視する。
            self.assertIn("function isOverviewChildOfGrabbedBox(node)", index_html)
            self.assertIn("if (isOverviewChildOfGrabbedBox(node)) return;", index_html)
            self.assertIn("if (overviewElementGrabInterruptedLayout) {", index_html)
            self.assertIn("if (hasOverviewDraggingNodes()) {", index_html)
            self.assertIn("overviewDeferredPositionAnimation = {", index_html)
            self.assertIn("controls-inert", index_html)
            self.assertNotIn("onBeforeAnimation: clearOverviewLayoutPendingLabel", index_html)
            self.assertIn("layout-initializing", index_html)
            self.assertIn("layout-relayouting", index_html)
            self.assertIn(".dep-graph.layout-initializing canvas", index_html)
            self.assertIn(".dep-graph.layout-relayouting canvas", index_html)
            self.assertNotIn(".dep-graph.layout-pending canvas", index_html)
            self.assertIn("function handleOverviewGraphMenuAction(action)", index_html)
            self.assertIn("manual: true", index_html)
            self.assertIn("overviewLayoutRunning", index_html)
            self.assertIn("overviewLayoutToken", index_html)
            self.assertIn("let overviewRenderedSelectionSignature = null;", index_html)
            self.assertIn("let overviewInteractionStateBeforeLayout = null;", index_html)
            self.assertIn("let overviewDraggingNodeIds = new Set();", index_html)
            self.assertIn("let overviewUserMovedNodePositions = new Map();", index_html)
            self.assertIn("let overviewDragRevision = 0;", index_html)
            self.assertIn("let overviewSyncAfterDrag = false;", index_html)
            self.assertIn("overviewCy.panningEnabled(false);", index_html)
            self.assertIn("overviewCy.zoomingEnabled(false);", index_html)
            self.assertIn("overviewCy.autoungrabify(true);", index_html)
            self.assertIn("overviewCy.boxSelectionEnabled(false);", index_html)
            self.assertIn("overviewCy.panningEnabled(overviewInteractionStateBeforeLayout.panningEnabled);", index_html)
            self.assertIn("function overviewBoxEdgeLength(edge, maxLength, minLength)", index_html)
            self.assertIn("function overviewBoxModel()", index_html)
            self.assertNotIn("LARGE_GRAPH_FILE_LIMIT", index_html)
            self.assertNotIn("LARGE_GRAPH_EDGE_LIMIT", index_html)
            self.assertNotIn("largeGraphMode", index_html)
            self.assertNotIn("AUTO_LAYOUT", index_html)
            self.assertNotIn("LOCAL_LAYOUT_LIMIT", index_html)
            self.assertNotIn("function completeOverviewPresetLayout(fit, onComplete)", index_html)
            self.assertIn("deferPositions: manual || immediate || deferPositions", index_html)
            self.assertIn("const OVERVIEW_SYNC_CHUNK_SIZE = 100;", index_html)
            self.assertIn("let overviewSyncToken = 0;", index_html)
            self.assertIn("function nextOverviewFrame()", index_html)
            self.assertIn("function isLatestOverviewSync(token)", index_html)
            self.assertIn("function isOverviewSyncTokenActive(token)", index_html)
            self.assertIn("function targetElementIdSet(targetElements)", index_html)
            self.assertIn("function overviewSyncDiffPlan(targetElements)", index_html)
            self.assertIn("function overviewSelectionContext(selection)", index_html)
            self.assertIn("function overviewEmptySelection()", index_html)
            self.assertIn("async function buildOverviewElementsAsync(token, selection)", index_html)
            self.assertIn("async function seedOverviewInitialPositionsAsync(elements, token)", index_html)
            self.assertIn("async function resetOverviewGraphAsync(token, opts)", index_html)
            self.assertIn("async function revealOverviewGraphAfterFit(token)", index_html)
            self.assertIn("function abortOverviewInitializationOnTabLeave(previousTab, nextTab)", index_html)
            self.assertIn("async function overviewNodePositionsAsync(token)", index_html)
            self.assertIn("async function applyOverviewAnchorCentersToCurrentPositionsAsync(anchorCenters, token)", index_html)
            self.assertIn("function stabilizeOverviewCompoundCenters(targetPositions, anchorCenters)", index_html)
            self.assertIn("async function processOverviewChunks(items, token, callback)", index_html)
            # クリック反映は 3 フェーズの同期オーケストレーターに集約 (クラス分離・同期ヘルパーを伴う)。
            self.assertIn("function syncOverviewElementsCore(targetElements, opts, token)", index_html)
            self.assertIn("function anchorOverviewChildPositions(targetElements, anchorCenters)", index_html)
            self.assertIn("const OVERVIEW_DEFERRED_STATE_CLASSES = new Set([", index_html)
            self.assertIn("function overviewImmediateStateClasses(classes)", index_html)
            self.assertIn("function overviewDeferredStateClasses(classes)", index_html)
            self.assertIn("function overviewPhaseAClasses(targetClasses, currentClasses)", index_html)
            self.assertIn("function selectionSignatureHasSelection(signature)", index_html)
            self.assertNotIn("function overviewFocusClasses(classes)", index_html)
            # 旧非同期パス (チャンク化された構造 diff / クラス適用) は Phase A 同期化に統合し廃止。
            self.assertNotIn("async function syncOverviewElementsAsync", index_html)
            self.assertNotIn("async function applyOverviewStructureDiffAsync", index_html)
            self.assertNotIn("async function applyOverviewDataAsync", index_html)
            self.assertNotIn("async function applyOverviewClassesAsync", index_html)
            self.assertNotIn("async function anchorOverviewChildPositionsAsync", index_html)
            self.assertNotIn("async function restoreOverviewNodePositionsAsync", index_html)
            self.assertIn("function runLatestOverviewSync(opts, targetElements)", index_html)
            self.assertIn("const token = ++overviewSyncToken;", index_html)
            self.assertIn("++overviewLayoutToken;", index_html)
            self.assertIn("overviewRenderedSelectionSignature = selectionSignature;", index_html)
            self.assertIn("overviewRenderedSelectionSignature = overviewSelectionSignature();", index_html)
            self.assertIn("overviewRenderedSelectionSignature = null;", index_html)
            self.assertIn("const completed = syncOverviewElementsCore(", index_html)
            self.assertIn("await nextOverviewFrame();", index_html)
            self.assertIn("const initializeUnselectedFirst = Boolean(opts && opts.initializeUnselectedFirst && hasBoxes && selectionSignatureHasSelection(overviewSelectionSignature()));", index_html)
            self.assertIn("const initialSelection = initializeUnselectedFirst ? overviewEmptySelection() : null;", index_html)
            self.assertIn("const elements = await buildOverviewElementsAsync(token, initialSelection);", index_html)
            self.assertIn("finishOverviewInitialLayout(token, initializeUnselectedFirst);", index_html)
            self.assertIn("initializeUnselectedFirst: immediate && selectionSignatureHasSelection(overviewSelectionSignature())", index_html)
            self.assertIn("await seedOverviewInitialPositionsAsync(elements, token)", index_html)
            self.assertIn("overviewCy.add(chunk);", index_html)
            self.assertIn("revealOverviewGraphAfterFit(token);", index_html)
            self.assertIn("setOverviewGraphInteractionLocked(false);\n    overviewCy.resize();\n    fitOverviewGraph();", index_html)
            self.assertIn("overviewCy.fit(overviewFitElements(), 30);", index_html)
            self.assertIn("resetOverviewGraphAsync(token, opts || {});", index_html)
            self.assertIn("abortOverviewInitializationOnTabLeave(previousTab, activeTab);", index_html)
            self.assertIn("overviewGraph.classList.contains(\"layout-initializing\")", index_html)
            self.assertIn("overviewCy.elements().remove();", index_html)
            self.assertIn("stale: stale", index_html)
            self.assertIn("missingOrdered: parentNodes.concat(childNodes, edgeElements)", index_html)
            # Phase A は単一 batch の同期処理 (フレーム待機なし)。
            self.assertIn("anchorOverviewChildPositions(targetElements, anchorCenters);", index_html)
            self.assertIn("const plan = overviewSyncDiffPlan(targetElements);", index_html)
            self.assertIn("let layoutNeeded = false;", index_html)
            self.assertIn("if (isEdgeElement(element) || !element.data || element.data.parent) continue;", index_html)
            self.assertIn("anchorCenters.set(element.data.id, previousPositions.get(element.data.id));", index_html)
            # 直前状態は「状態クラス適用済み署名」を参照する (rendered は Phase B/C 完了まで
            # 更新されず seed 窓中の選択解除でフェードが失われ、pending は適用前から目標を指す)。
            self.assertIn("const previousSelectionSignature = overviewVisualStateSignature || overviewRenderedSelectionSignature || JSON.stringify([\"\", \"\", \"\", \"\", \"\"]);", index_html)
            self.assertIn("const deferStateClassChanges = previousHasSelection !== nextHasSelection;", index_html)
            self.assertIn("let overviewLastClassUpdatePlan = null;", index_html)
            self.assertIn("const deferredClassTargets = [];", index_html)
            self.assertIn("let phaseCStarted = false;", index_html)
            self.assertIn("let phaseCClassesDone = false;", index_html)
            self.assertIn("let phaseCLayoutDone = true;", index_html)
            self.assertIn("const finishPhaseCIfReady = () =>", index_html)
            self.assertIn("const startPhaseC = () =>", index_html)
            # 状態クラスのフェードは fadeMode で切り替える。既定 "muted" はミュート クラス側に
            # のみ transition 定義 (ミュート化フェード、強調復帰は即時)。選択解除は "all" で
            # ミュート解除もフェード、タブ切替・初期化・テーマ切替は "none" で完全即時。
            self.assertIn("const OVERVIEW_ANIMATION_MS = 430;", index_html)
            self.assertIn("const OVERVIEW_FADE_MS = 215;", index_html)
            self.assertIn('const fadeMode = (opts && opts.fadeMode) || "muted";', index_html)
            self.assertIn('"transition-property": "background-color, border-color, color",', index_html)
            self.assertIn('"transition-property": "line-color, target-arrow-color, source-arrow-color, color",', index_html)
            self.assertIn('"transition-duration": transitionMs,', index_html)
            self.assertIn('selector: "node.dep-overview-fade",', index_html)
            self.assertIn('selector: "edge.dep-overview-fade",', index_html)
            self.assertIn("function applyOverviewFadeMode(mode) {", index_html)
            self.assertIn("const clearingSelection = !suppressFade && previousHasSelection && !nextHasSelection;", index_html)
            self.assertIn("scheduleOverviewFadeClassCleanup();", index_html)
            self.assertIn("suppressFade: true", index_html)
            # 背景右クリック メニューの使用元/使用先 表示深さ設定。選択中の要素の循環グループ全体は
            # 深さ設定に関わらず常に表示し、初期化で既定 (1, 1) に戻る。
            self.assertIn("let overviewUserDepth = 1;", index_html)
            self.assertIn("let overviewDependencyDepth = 1;", index_html)
            self.assertIn("function relatedElementIdsForSelection(selectedId) {", index_html)
            self.assertIn('collectOverviewRelatedIds(selectedId, overviewUserDepth, "user", ids, routeEdgeIds);', index_html)
            self.assertIn('collectOverviewRelatedIds(selectedId, overviewDependencyDepth, "dependency", ids, routeEdgeIds);', index_html)
            self.assertIn("function setOverviewDepth(kind, value) {", index_html)
            self.assertIn("overviewUserDepth = 1;", index_html)
            self.assertIn("overviewDependencyDepth = 1;", index_html)
            self.assertIn('data-user-depth="all"', index_html)
            self.assertIn('data-dependency-depth="all"', index_html)
            self.assertIn('id="overviewFit">表示範囲にフィット</button>', index_html)
            self.assertIn('data-action="fit">表示範囲にフィット</button>', index_html)
            # 詳細ペインの「コピー」ボタン: 3 ペインとも本文 (dep-detail-body) と分離した
            # footer に置き、表示内容 + 正規ハッシュ URL をクリップボードへコピーする。
            self.assertIn('<button type="button" class="dep-detail-copy" data-copy-source="detail" disabled>コピー</button>', index_html)
            self.assertIn('<button type="button" class="dep-detail-copy" data-copy-source="fileDetail" disabled>コピー</button>', index_html)
            self.assertIn('<button type="button" class="dep-detail-copy" data-copy-source="overviewDetail" disabled>コピー</button>', index_html)
            self.assertIn('<div class="dep-detail-body" id="detail">', index_html)
            self.assertIn("function writeTextToClipboard(text) {", index_html)
            self.assertIn("function detailPaneToMarkdown(root, linkTabs) {", index_html)
            self.assertIn('const url = window.location.href.split("#")[0] + currentUrlHashString();', index_html)
            self.assertIn('const text = detailPaneToMarkdown(source, linkTabs) + "\\n\\n## 依存関係レポートへのリンク\\n\\n<" + url + ">\\n";', index_html)
            # 非活性のコピー ボタンにはホバー表現を適用しない。
            self.assertIn(".dep-detail-copy:hover:not(:disabled) {", index_html)
            self.assertIn("function updateDetailCopyButtons() {", index_html)
            # 詳細ペインの第 3 リンク「page」(make docs 発行のシングルページ md HTML) と
            # 設定メニュー (ページ種別)。pageUrlTemplate が空なら双方とも無効。
            self.assertIn("function pageUrlForFile(filePath) {", index_html)
            self.assertIn("function pageUrlForElement(element) {", index_html)
            self.assertIn('return fileUrl + "#" + heading.toLowerCase();', index_html)
            self.assertIn('id="pageSettingsMenu"', index_html)
            self.assertIn('id="pageVariantSection" hidden', index_html)
            # テーマは設定メニューの「テーマ」サブメニュー (システムの設定/ダーク/ライト)。
            self.assertIn('data-theme-choice="system">システムの設定</button>', index_html)
            self.assertIn('data-theme-choice="dark">ダーク</button>', index_html)
            self.assertIn('data-theme-choice="light">ライト</button>', index_html)
            self.assertIn("function setThemeChoice(choice) {", index_html)
            self.assertNotIn('id="themeToggle"', index_html)
            self.assertIn("function defaultPageVariant() {", index_html)
            self.assertIn('const PAGE_VARIANT_STORAGE_KEY = "doxyfw-dependency-page-variant";', index_html)
            # エッジ強調は展開経路 (routeEdgeIds) を辿ったエッジ、または選択関数の循環グループ
            # 内のエッジ (selectedCycleIds) に限定し、表示中でも経路外のエッジは強調しない。
            self.assertIn("function overviewElementEdgeClasses(edge, selectedCycleIds, routeEdgeIds) {", index_html)
            self.assertIn('routeEdgeIds.has(edge.from + "->" + edge.to)', index_html)
            # Phase C はチャンク分割せず、描画完了後 (二重 rAF) に全量を単一 batch で反映する。
            self.assertIn("for (const target of deferredClassTargets) {", index_html)
            self.assertIn("const schedulePhaseCAfterPaint = () =>", index_html)
            self.assertIn("requestOverviewFrame(() => requestOverviewFrame(startPhaseC));", index_html)
            self.assertIn("if (!isLatestOverviewSync(token)) return false;", index_html)
            self.assertIn("overviewCy.remove(staleCollection);", index_html)
            self.assertIn("staleCollection.nodes().forEach((node) => {", index_html)
            self.assertIn("forgetOverviewNodeRuntimeState(node);", index_html)
            # stale 除去で兄弟集合が縮小した親の生存子を Phase B の移動対象へ加える。
            self.assertIn("if (parentId) parentsWithRemovedChildren.add(parentId);", index_html)
            self.assertIn("parent.children().forEach((child) => movingNodeIds.add(child.id()));", index_html)
            self.assertIn("overviewCy.add(missingElements);", index_html)
            self.assertIn("const structureElement = overviewStructureElement(target);", index_html)
            # 新規追加ノードは初回描画から最終状態クラス (ミュート等) で生成し、再表示ちらつきを防ぐ。
            self.assertIn("const fullClasses = classText(target.classes || \"\");", index_html)
            self.assertIn("if (fullClasses) structureElement.classes = fullClasses;", index_html)
            # 選択有無の境界をまたぐ場合でも、active class は Phase A、muted class は Phase C へ送る。
            self.assertIn("if (deferStateClassChanges) {", index_html)
            self.assertIn("phaseAClasses = overviewPhaseAClasses(targetClasses, element.classes().join(\" \"));", index_html)
            self.assertIn("deferredClassTargets.push({ id: target.data.id, classes: targetClasses });", index_html)
            # Phase B 前に元位置へ戻し、グループ ノードをアンカーで固定する。
            self.assertIn("restoreOverviewNodePositions(previousPositions);", index_html)
            self.assertIn("applyOverviewAnchorCentersToCurrentPositions(anchorCenters);", index_html)
            self.assertIn("applyOverviewUserMovedPositions(startPositions, anchorCenters);", index_html)
            self.assertIn("stabilizeOverviewCompoundCenters(targetPositions, anchorCenters);", index_html)
            self.assertIn("const dragRevision = overviewDragRevision;", index_html)
            self.assertIn("if (isOverviewNodeDragging(node)) return;", index_html)
            # ドラッグ中はレイアウトを後回し。
            self.assertIn("if (layoutNeeded && (hasOverviewDraggingNodes() || dragRevision !== overviewDragRevision)) {", index_html)
            # 構造変化なしのミュートも描画完了後 (二重 rAF) に全量反映し、強調描画を先行させる。
            self.assertIn("schedulePhaseCAfterPaint();", index_html)
            self.assertIn("phaseCLayoutDone = false;", index_html)
            self.assertIn("onComplete: markPhaseCLayoutDone,", index_html)
            self.assertIn("fullConvergence: true,", index_html)
            self.assertIn("unlockAllDuringLayout: true,", index_html)
            self.assertIn("const unlockAllDuringLayout = Boolean(opts && opts.unlockAllDuringLayout);", index_html)
            # Phase C は Phase B の cola tick とフレーム単位で並行処理する。
            self.assertNotIn("onBeforeAnimation: (opts && opts.hideDuringUpdate) ? null : runPhaseC,", index_html)
            # 旧 structureResult / positionDeferred ベースの分岐・位置パスは廃止。
            self.assertNotIn("structureResult.positionDeferred", index_html)
            self.assertNotIn("element.position(target.position);", index_html)
            self.assertIn("overviewSyncAfterDrag = true;", index_html)
            self.assertIn("overviewElementGrabInterruptedLayout = true;", index_html)
            self.assertIn("markOverviewElementLayoutInterrupted(node);", index_html)
            self.assertIn('if (node && node.length && node.data("parent") && (overviewActiveLayout || overviewElementGrabInterruptedLayout)) {', index_html)
            self.assertIn("stopOverviewActiveLayout();", index_html)
            # 中止レイアウトの pending 再投入は割り込み種別に依らず全 sync で行い、生存ノードを
            # 再投入し、stale な id は pending から取り除く (seed 表示中の選択変更でも再発火させる)。
            self.assertIn("if (overviewPendingRelayoutNodeIds.size > 0) {", index_html)
            self.assertIn("for (const id of Array.from(overviewPendingRelayoutNodeIds)) {", index_html)
            self.assertIn("overviewPendingRelayoutNodeIds.delete(id);", index_html)
            self.assertNotIn("opts && (opts.force || opts.relayoutPending) && overviewPendingRelayoutNodeIds.size > 0", index_html)
            self.assertIn("if (movingNodeIds.size > 0) layoutNeeded = true;", index_html)
            self.assertIn("runLatestOverviewSync({ relayoutPending: true }, buildOverviewElements());", index_html)
            self.assertIn("const fragment = document.createDocumentFragment();", index_html)
            self.assertIn("function debounce(callback, delayMs)", index_html)
            self.assertIn('tr.setAttribute("data-element-row-id", element.id);', index_html)
            self.assertIn('tr.setAttribute("data-file-row-path", file.path);', index_html)
            self.assertIn("function ensureElementRowSelectionRendered()", index_html)
            self.assertIn("function ensureFileRowSelectionRendered()", index_html)
            self.assertIn("const rowSelectEventName = window.PointerEvent ? \"pointerdown\" : \"mousedown\";", index_html)
            self.assertIn("rows.addEventListener(rowSelectEventName", index_html)
            self.assertIn("fileRows.addEventListener(rowSelectEventName", index_html)
            self.assertIn("debounced.cancel = () =>", index_html)
            self.assertIn("ensureElementRowSelectionRendered();", index_html)
            self.assertIn("ensureFileRowSelectionRendered();", index_html)
            self.assertNotIn('tr.addEventListener("click", () => {', index_html)
            self.assertIn("const scheduleRenderRows = debounce(() => renderRows(), 80);", index_html)
            self.assertIn('edgeLength: function (edge) { return overviewBoxEdgeLength(edge, 140, 128); }', index_html)
            self.assertIn('idealEdgeLength: function (edge) { return overviewBoxEdgeLength(edge, 128, 116); }', index_html)
            self.assertIn("function overviewSelectionState(selection)", index_html)
            self.assertIn("dep-box-node-muted", index_html)
            self.assertIn("dep-emphasis-edge", index_html)
            self.assertIn("--dep-graph-muted-file-bg", index_html)
            self.assertIn("--dep-graph-muted-library-bg", index_html)
            self.assertIn("--dep-graph-muted-source-bg", index_html)
            # ダーク テーマの mute 領域色はマップ背景 (#1e1e1e) と各ベース色の 90:10 混色。
            self.assertIn("--dep-graph-muted-library-bg: #1f1f22;", index_html)
            self.assertIn("--dep-graph-muted-library-border: #2a3134;", index_html)
            self.assertIn("--dep-graph-muted-source-bg: #211f22;", index_html)
            self.assertIn("--dep-graph-muted-source-border: #2e282e;", index_html)
            self.assertIn("emphasisBoxEdges", index_html)
            self.assertIn("function overviewSvgElements(scope)", index_html)
            self.assertIn("styleOf: (id, names) =>", index_html)
            self.assertIn('svgDrawOrder: () => overviewSvgElements("full").map((element) => element.id()),', index_html)
            self.assertNotIn('"opacity": 0.3', index_html)
            self.assertNotIn('"opacity": 0.25', index_html)
            # エッジはアルファでなく背景との混色で不透明に描く。矢印が下地を切り抜くのを防ぐため。
            self.assertIn("function blendColor(fg, bg, alpha)", index_html)
            self.assertIn("const flatEdge = (name, fallback) => blendColor(", index_html)
            self.assertIn("scrollbar-color:", index_html)
            self.assertIn("--dep-table-scrollbar-thumb: #888888;", index_html)
            self.assertIn("--dep-table-scrollbar-thumb-hover: #757575;", index_html)
            self.assertIn("--dep-table-scrollbar-thumb: #676767;", index_html)
            self.assertIn("--dep-table-scrollbar-thumb-hover: #787878;", index_html)
            self.assertIn("scrollbar-color: var(--dep-table-scrollbar-thumb) var(--dep-input-bg);", index_html)
            self.assertIn(".dep-table-wrap::-webkit-scrollbar-thumb,\n    .dep-detail::-webkit-scrollbar-thumb {\n      background: var(--dep-table-scrollbar-thumb);", index_html)
            self.assertIn(".dep-table-wrap::-webkit-scrollbar-thumb:hover,\n    .dep-detail::-webkit-scrollbar-thumb:hover {\n      background: var(--dep-table-scrollbar-thumb-hover);", index_html)
            self.assertIn(".dep-filter-clear:hover {\n      background: color-mix(in srgb, var(--dep-accent) 12%, var(--dep-bg));", index_html)
            self.assertIn(".dep-graph-toolbar button:hover {\n      background: color-mix(in srgb, var(--dep-accent) 12%, var(--dep-bg));", index_html)
            self.assertIn('overviewGraph.addEventListener("auxclick"', index_html)
            self.assertIn("function applyTheme(theme, persist)", index_html)
            self.assertIn("const cycleById = new Map(cycles.map((cycle) => [cycle.id, cycle]));", index_html)
            self.assertIn("function cycleElementIds(element)", index_html)
            self.assertIn("function cycleGroupSection(element)", index_html)
            # ファイル非表示 (右クリック) 機能の埋め込み確認。
            self.assertIn("function hideOverviewBox(boxId)", index_html)
            self.assertIn("function reconcileHiddenOverviewBoxes()", index_html)
            self.assertIn("function updateOverviewHiddenNotice()", index_html)
            self.assertIn('overviewCy.on("cxttap", "node.dep-box-node"', index_html)
            self.assertIn('data-action="hide-box"', index_html)
            # 非表示ファイルの再表示ボタン (押せるボタンとして全件復活する)。
            self.assertIn('<button type="button" id="overviewHiddenNotice"', index_html)
            self.assertIn("非表示の箱の再表示", index_html)
            self.assertIn(".dep-graph-hidden-notice", index_html)
            self.assertIn("function revealAllOverviewBoxes()", index_html)
            self.assertIn("revealAll: () => revealAllOverviewBoxes(),", index_html)
            self.assertIn("function suppressOverviewBackgroundTap()", index_html)
            self.assertIn("function isOverviewBackgroundTapSuppressed()", index_html)
            self.assertIn("revealAllOverviewBoxes();", index_html)
            self.assertIn("event.stopPropagation();", index_html)
            self.assertIn("if (isOverviewBackgroundTapSuppressed()) return;", index_html)
            # 非表示の箱と、その中の要素は、マップに出さない。
            self.assertIn("return boxIds.filter((boxId) => !hiddenOverviewBoxes.has(boxId));", index_html)
            self.assertIn(".filter((element) => boxIdSet.has(boxIdOf(element)))", index_html)
            # 初期化で全復活。
            self.assertIn("hiddenOverviewBoxes.clear();", index_html)

    def test_cycle_detection(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "cycle.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="cycle_8c" kind="file">
    <compoundname>cycle.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="cycle_a" static="yes">
        <name>cycle_a</name>
        <references refid="cycle_b" compoundref="cycle_8c">cycle_b</references>
        <references refid="cycle_a" compoundref="cycle_8c">cycle_a</references>
        <location file="src/cycle.c" line="10" bodyfile="src/cycle.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="cycle_b" static="yes">
        <name>cycle_b</name>
        <references refid="cycle_a" compoundref="cycle_8c">cycle_a</references>
        <location file="src/cycle.c" line="20" bodyfile="src/cycle.c" bodystart="20"/>
      </memberdef>
      <memberdef kind="function" id="cycle_c" static="yes">
        <name>cycle_c</name>
        <references refid="cycle_d" compoundref="cycle_8c">cycle_d</references>
        <location file="src/cycle.c" line="30" bodyfile="src/cycle.c" bodystart="30"/>
      </memberdef>
      <memberdef kind="function" id="cycle_d" static="yes">
        <name>cycle_d</name>
        <references refid="cycle_e" compoundref="cycle_8c">cycle_e</references>
        <location file="src/cycle.c" line="40" bodyfile="src/cycle.c" bodystart="40"/>
      </memberdef>
      <memberdef kind="function" id="cycle_e" static="yes">
        <name>cycle_e</name>
        <references refid="cycle_c" compoundref="cycle_8c">cycle_c</references>
        <location file="src/cycle.c" line="50" bodyfile="src/cycle.c" bodystart="50"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            self.assertEqual(data["summary"]["cycleCount"], 2)
            for element_id, size in (("cycle_a", 2), ("cycle_b", 2), ("cycle_c", 3)):
                row = by_id[element_id]
                self.assertEqual(row["level"], 9000 + size)
                self.assertEqual(row["cycleSize"], size)
                self.assertEqual(row["callClass"], "cycle")
            self.assertEqual(by_id["cycle_a"]["cycleId"], by_id["cycle_b"]["cycleId"])
            self.assertNotEqual(by_id["cycle_a"]["cycleId"], by_id["cycle_c"]["cycleId"])
            self.assertEqual(sorted(cycle["size"] for cycle in data["cycles"]), [2, 3])
            cycle_by_id = {cycle["id"]: cycle for cycle in data["cycles"]}
            self.assertEqual(sorted(cycle_by_id[by_id["cycle_a"]["cycleId"]]["elements"]), ["cycle_a", "cycle_b"])

    def test_self_calls_do_not_create_cycle_groups(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "self.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="self_8c" kind="file">
    <compoundname>self.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="self_only" static="yes">
        <name>self_only</name>
        <references refid="self_only" compoundref="self_8c">self_only</references>
        <location file="src/self.c" line="10" bodyfile="src/self.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="self_with_leaf" static="yes">
        <name>self_with_leaf</name>
        <references refid="self_with_leaf" compoundref="self_8c">self_with_leaf</references>
        <references refid="leaf" compoundref="self_8c">leaf</references>
        <location file="src/self.c" line="20" bodyfile="src/self.c" bodystart="20"/>
      </memberdef>
      <memberdef kind="function" id="leaf" static="yes">
        <name>leaf</name>
        <location file="src/self.c" line="30" bodyfile="src/self.c" bodystart="30"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            self.assertEqual(data["summary"]["cycleCount"], 0)
            self.assertEqual(data["cycles"], [])
            # 自分自身への呼び出しは依存に含めず、呼び出しの分類と、呼び出し先と呼び出し元の数だけに使う。
            self.assertEqual(call_pairs(data), {("self_with_leaf", "leaf")})
            for func_id, expected_depth, callee_count in (("self_only", 0, 1), ("self_with_leaf", 1, 2)):
                row = by_id[func_id]
                self.assertIsNone(row["cycleId"])
                self.assertIsNone(row["cycleSize"])
                self.assertEqual(row["callClass"], "file-local")
                self.assertEqual(row["depth"], expected_depth)
                self.assertEqual(row["level"], expected_depth)
                self.assertEqual(row["calleeCount"], callee_count)
                self.assertEqual(row["callerCount"], 1)

    def test_include_definition_prefers_libsrc_and_ignores_src_call(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "api.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="api_8h" kind="file">
    <compoundname>api.h</compoundname>
    <sectiondef>
      <memberdef kind="function" id="api_decl" static="no">
        <name>api_func</name>
        <location file="include/api.h" line="10" bodyfile="include/api.h" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "api_linux.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="api__linux_8c" kind="file">
    <compoundname>api_linux.c</compoundname>
    <location file="libsrc/api_linux.c"/>
    <programlisting>
      <codeline lineno="80"><highlight class="keywordtype">int</highlight><highlight class="normal"><sp/></highlight><ref refid="api_decl">api_func</ref><highlight class="normal">(void)</highlight></codeline>
    </programlisting>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "api_windows.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="api__windows_8c" kind="file">
    <compoundname>api_windows.c</compoundname>
    <location file="libsrc/api_windows.c"/>
    <programlisting>
      <codeline lineno="40"><highlight class="keywordtype">int</highlight><highlight class="normal"><sp/></highlight><ref refid="api_decl">api_func</ref><highlight class="normal">(void)</highlight></codeline>
    </programlisting>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "tool.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="tool_8c" kind="file">
    <compoundname>tool.c</compoundname>
    <location file="src/tool.c"/>
    <sectiondef>
      <memberdef kind="function" id="tool_user" static="no">
        <name>tool_user</name>
        <references refid="api_decl" compoundref="api_8h">api_func</references>
        <location file="src/tool.c" line="20" bodyfile="src/tool.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
    <programlisting>
      <codeline lineno="20"><highlight class="normal">if (</highlight><ref refid="api_decl">api_func</ref><highlight class="normal">() == 0)</highlight></codeline>
    </programlisting>
  </compounddef>
</doxygen>
""",
            )

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            self.assertEqual(by_id["api_decl"]["file"], "libsrc/api_linux.c")
            self.assertEqual(by_id["api_decl"]["line"], 80)
            self.assertEqual(by_id["api_decl"]["scope"], "public")
            self.assertIn(("tool_user", "api_decl"), call_pairs(data))
            self.assertNotIn("include function definition fallback to src", stderr.getvalue())

    def test_include_definition_src_fallback_warns(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "api.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="api_8h" kind="file">
    <compoundname>api.h</compoundname>
    <sectiondef>
      <memberdef kind="function" id="tool_api" static="no">
        <name>tool_api</name>
        <location file="include/api.h" line="10" bodyfile="include/api.h" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "tool.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="tool_8c" kind="file">
    <compoundname>tool.c</compoundname>
    <location file="src/tool.c"/>
    <programlisting>
      <codeline lineno="30"><highlight class="keywordtype">int</highlight><highlight class="normal"><sp/></highlight><ref refid="tool_api">tool_api</ref><highlight class="normal">(void)</highlight></codeline>
    </programlisting>
  </compounddef>
</doxygen>
""",
            )

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            self.assertEqual(by_id["tool_api"]["file"], "src/tool.c")
            self.assertEqual(by_id["tool_api"]["line"], 30)
            self.assertIn("Warning: include function definition fallback to src", stderr.getvalue())
            self.assertIn("tool_api", stderr.getvalue())

    def test_src_header_definition_src_fallback_does_not_warn(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "svc_8h.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="svc_8h" kind="file">
    <compoundname>svc.h</compoundname>
    <sectiondef>
      <memberdef kind="function" id="svc_api" static="no">
        <name>svc_api</name>
        <location file="src/svc.h" line="10" bodyfile="src/svc.h" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "svc.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="svc_8c" kind="file">
    <compoundname>svc.c</compoundname>
    <location file="src/svc.c"/>
    <programlisting>
      <codeline lineno="30"><highlight class="keywordtype">int</highlight><highlight class="normal"><sp/></highlight><ref refid="svc_api">svc_api</ref><highlight class="normal">(void)</highlight></codeline>
    </programlisting>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "tool.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="tool_8c" kind="file">
    <compoundname>tool.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="tool_user" static="no">
        <name>tool_user</name>
        <references refid="svc_api" compoundref="svc_8h">svc_api</references>
        <location file="src/tool.c" line="20" bodyfile="src/tool.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            self.assertEqual(by_id["svc_api"]["file"], "src/svc.c")
            self.assertEqual(by_id["svc_api"]["line"], 30)
            self.assertEqual(by_id["tool_user"]["callClass"], "src-file-caller")
            self.assertEqual(by_id["tool_user"]["callKind"], "src-file-caller")
            self.assertIn(("tool_user", "svc_api"), call_pairs(data))
            self.assertNotIn("include function definition fallback to src", stderr.getvalue())

    def test_reverse_boundary_call_warns_and_uses_cross_area(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "lib.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="lib_8c" kind="file">
    <compoundname>lib.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="lib_to_src" static="no">
        <name>lib_to_src</name>
        <references refid="src_leaf" compoundref="src_8c">src_leaf</references>
        <location file="libsrc/lib.c" line="10" bodyfile="libsrc/lib.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "src.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="src_8c" kind="file">
    <compoundname>src.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="src_leaf" static="no">
        <name>src_leaf</name>
        <location file="src/src.c" line="20" bodyfile="src/src.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            self.assertEqual(by_id["lib_to_src"]["callClass"], "cross-area-caller")
            self.assertEqual(by_id["lib_to_src"]["callKind"], "cross-area-caller")
            self.assertIn("Warning: reverse-boundary-caller detected", stderr.getvalue())
            self.assertIn("lib_to_src", stderr.getvalue())
            self.assertIn("src_leaf", stderr.getvalue())

    def test_macro_reference_adds_function_edge(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "trace.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="trace_8c" kind="file">
    <compoundname>trace.c</compoundname>
    <sectiondef>
      <memberdef kind="define" id="macro_wrap" static="no">
        <name>WRAP</name>
        <initializer><ref refid="real_write" kindref="member">real_write</ref>(x, __FILE__, __LINE__)</initializer>
      </memberdef>
      <memberdef kind="function" id="real_write" static="no">
        <name>real_write</name>
        <location file="libsrc/trace.c" line="10" bodyfile="libsrc/trace.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="caller" static="no">
        <name>caller</name>
        <references refid="macro_wrap" compoundref="trace_8c">WRAP</references>
        <location file="libsrc/trace.c" line="20" bodyfile="libsrc/trace.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            edge_pairs = call_pairs(data)
            by_id = {row["id"]: row for row in data["elements"]}

            self.assertIn(("caller", "real_write"), edge_pairs)
            self.assertEqual(by_id["caller"]["calleeCount"], 1)
            self.assertEqual(by_id["real_write"]["callerCount"], 1)

    def test_nested_macro_reference_adds_function_edge(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "trace.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="trace_8c" kind="file">
    <compoundname>trace.c</compoundname>
    <sectiondef>
      <memberdef kind="define" id="macro_inner" static="no">
        <name>INNER</name>
        <initializer><ref refid="real_write" kindref="member">real_write</ref>(x, __FILE__, __LINE__)</initializer>
      </memberdef>
      <memberdef kind="define" id="macro_outer" static="no">
        <name>OUTER</name>
        <initializer><ref refid="macro_inner" kindref="member">INNER</ref>(x)</initializer>
      </memberdef>
      <memberdef kind="function" id="real_write" static="no">
        <name>real_write</name>
        <location file="libsrc/trace.c" line="10" bodyfile="libsrc/trace.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="caller" static="no">
        <name>caller</name>
        <references refid="macro_outer" compoundref="trace_8c">OUTER</references>
        <location file="libsrc/trace.c" line="20" bodyfile="libsrc/trace.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            edge_pairs = call_pairs(data)

            self.assertIn(("caller", "real_write"), edge_pairs)

    def test_macro_reference_adds_multiple_function_edges(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "trace.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="trace_8c" kind="file">
    <compoundname>trace.c</compoundname>
    <sectiondef>
      <memberdef kind="define" id="macro_writef" static="no">
        <name>cplat_tracer_writef</name>
        <initializer><ref refid="real_writef" kindref="member">_cplat_tracer_writef</ref>(handle, level, timestamp, fmt)</initializer>
      </memberdef>
      <memberdef kind="define" id="macro_trace" static="no">
        <name>POTR_TRACE</name>
        <initializer><ref refid="macro_writef" kindref="member">cplat_tracer_writef</ref>(<ref refid="trace_get" kindref="member">potr_trace_get</ref>(), level, NULL, fmt)</initializer>
      </memberdef>
      <memberdef kind="function" id="trace_get" static="no">
        <name>potr_trace_get</name>
        <location file="libsrc/trace.c" line="10" bodyfile="libsrc/trace.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="real_writef" static="no">
        <name>_cplat_tracer_writef</name>
        <location file="libsrc/trace.c" line="20" bodyfile="libsrc/trace.c" bodystart="20"/>
      </memberdef>
      <memberdef kind="function" id="caller" static="no">
        <name>caller</name>
        <references refid="macro_trace" compoundref="trace_8c">POTR_TRACE</references>
        <location file="libsrc/trace.c" line="30" bodyfile="libsrc/trace.c" bodystart="30"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            edge_pairs = call_pairs(data)
            by_id = {row["id"]: row for row in data["elements"]}

            self.assertIn(("caller", "trace_get"), edge_pairs)
            self.assertIn(("caller", "real_writef"), edge_pairs)
            self.assertEqual(by_id["caller"]["calleeCount"], 2)

    def test_macro_reference_cycle_warns_and_does_not_loop(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "trace.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="trace_8c" kind="file">
    <compoundname>trace.c</compoundname>
    <sectiondef>
      <memberdef kind="define" id="macro_a" static="no">
        <name>MACRO_A</name>
        <initializer><ref refid="macro_b" kindref="member">MACRO_B</ref>(x)</initializer>
      </memberdef>
      <memberdef kind="define" id="macro_b" static="no">
        <name>MACRO_B</name>
        <initializer><ref refid="macro_a" kindref="member">MACRO_A</ref>(x)</initializer>
      </memberdef>
      <memberdef kind="function" id="caller" static="no">
        <name>caller</name>
        <references refid="macro_a" compoundref="trace_8c">MACRO_A</references>
        <location file="libsrc/trace.c" line="20" bodyfile="libsrc/trace.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            self.assertIn("Warning: macro-reference-cycle detected", stderr.getvalue())
            self.assertEqual(by_id["caller"]["calleeCount"], 0)

    def test_cross_file_reference_is_remapped_for_static_target(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "caller.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="caller_8c" kind="file">
    <compoundname>caller.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="caller_usage" static="yes">
        <name>usage</name>
        <location file="src/caller.c" line="10" bodyfile="src/caller.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="caller_main" static="no">
        <name>main</name>
        <references refid="ctrl_usage" compoundref="ctrl_8c">usage</references>
        <location file="src/caller.c" line="20" bodyfile="src/caller.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "ctrl.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="ctrl_8c" kind="file">
    <compoundname>ctrl.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="ctrl_usage" static="yes">
        <name>usage</name>
        <location file="src/ctrl.c" line="50" bodyfile="src/ctrl.c" bodystart="50"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            normalize_stderr = io.StringIO()
            with contextlib.redirect_stderr(normalize_stderr):
                normalize_function_references.normalize_xml_dir(str(xml_dir))
            data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")

            by_id = {row["id"]: row for row in data["elements"]}
            edge_pairs = call_pairs(data)

            self.assertIn(("caller_main", "caller_usage"), edge_pairs)
            self.assertNotIn(("caller_main", "ctrl_usage"), edge_pairs)
            self.assertEqual(by_id["caller_usage"]["callerCount"], 1)
            self.assertEqual(by_id["ctrl_usage"]["callerCount"], 0)
            self.assertIn("Info: static-cross-file-reference remapped", normalize_stderr.getvalue())

    def test_cross_file_referencedby_is_remapped_for_static_target(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "caller.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="caller_8c" kind="file">
    <compoundname>caller.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="caller_usage" static="yes">
        <name>usage</name>
        <referencedby refid="ctrl_main" compoundref="ctrl_8c">main</referencedby>
        <location file="src/caller.c" line="10" bodyfile="src/caller.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="caller_main" static="no">
        <name>main</name>
        <location file="src/caller.c" line="20" bodyfile="src/caller.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "ctrl.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="ctrl_8c" kind="file">
    <compoundname>ctrl.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="ctrl_main" static="no">
        <name>main</name>
        <location file="src/ctrl.c" line="50" bodyfile="src/ctrl.c" bodystart="50"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            normalize_function_references.normalize_xml_dir(str(xml_dir))
            caller_xml = (xml_dir / "caller.xml").read_text(encoding="utf-8")
            self.assertIn('referencedby refid="caller_main"', caller_xml)
            self.assertNotIn('referencedby refid="ctrl_main"', caller_xml)

    def test_cross_file_reference_is_removed_when_local_target_does_not_exist(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "reader.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="reader_8c" kind="file">
    <compoundname>reader.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="reader_main" static="no">
        <name>main</name>
        <references refid="writer_lookup" compoundref="writer_8c">lookup</references>
        <location file="src/reader.c" line="20" bodyfile="src/reader.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "writer.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="writer_8c" kind="file">
    <compoundname>writer.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="writer_lookup" static="yes">
        <name>lookup</name>
        <location file="src/writer.c" line="10" bodyfile="src/writer.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            normalize_stderr = io.StringIO()
            with contextlib.redirect_stderr(normalize_stderr):
                normalize_function_references.normalize_xml_dir(str(xml_dir))

            reader_xml = (xml_dir / "reader.xml").read_text(encoding="utf-8")
            self.assertNotIn("<references", reader_xml)
            self.assertIn("Info: static-cross-file-reference removed", normalize_stderr.getvalue())
            self.assertNotIn("Warning:", normalize_stderr.getvalue())

    def test_cross_file_referencedby_is_removed_when_local_caller_does_not_exist(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "reader.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="reader_8c" kind="file">
    <compoundname>reader.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="reader_lookup" static="yes">
        <name>lookup</name>
        <referencedby refid="writer_main" compoundref="writer_8c">main</referencedby>
        <location file="src/reader.c" line="10" bodyfile="src/reader.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "writer.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="writer_8c" kind="file">
    <compoundname>writer.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="writer_lookup" static="yes">
        <name>lookup</name>
        <location file="src/writer.c" line="10" bodyfile="src/writer.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="writer_main" static="no">
        <name>main</name>
        <references refid="writer_lookup" compoundref="writer_8c">lookup</references>
        <location file="src/writer.c" line="20" bodyfile="src/writer.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            normalize_stderr = io.StringIO()
            with contextlib.redirect_stderr(normalize_stderr):
                normalize_function_references.normalize_xml_dir(str(xml_dir))

            reader_xml = (xml_dir / "reader.xml").read_text(encoding="utf-8")
            self.assertNotIn("<referencedby", reader_xml)
            self.assertIn("Info: static-cross-file-referencedby removed", normalize_stderr.getvalue())
            self.assertNotIn("Warning:", normalize_stderr.getvalue())

    def test_cross_file_reference_keeps_static_inline_header_target(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "caller.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="caller_8c" kind="file">
    <compoundname>caller.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="caller_main" static="no">
        <name>main</name>
        <references refid="helper_h_1a123" compoundref="helper_8h">helper</references>
        <location file="src/caller.c" line="20" bodyfile="src/caller.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "helper.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="helper_8h" kind="file">
    <compoundname>helper.h</compoundname>
    <sectiondef>
      <memberdef kind="function" id="helper_h_1a123" static="yes">
        <name>helper</name>
        <location file="include/helper.h" line="10" bodyfile="include/helper.h" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            normalize_stderr = io.StringIO()
            with contextlib.redirect_stderr(normalize_stderr):
                normalize_function_references.normalize_xml_dir(str(xml_dir))

            caller_xml = (xml_dir / "caller.xml").read_text(encoding="utf-8")
            self.assertIn('references refid="helper_h_1a123"', caller_xml)
            self.assertNotIn("Warning: static-cross-file-reference unresolved", normalize_stderr.getvalue())

    def test_cross_file_reference_keeps_csharp_public_static_target(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "program.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="program_8cs" kind="file">
    <compoundname>Program.cs</compoundname>
    <sectiondef>
      <memberdef kind="function" id="program_main" static="yes">
        <name>Main</name>
        <references refid="calc_library_8cs_1a123" compoundref="calc_library_8cs">Calculate</references>
        <location file="src/cmd/CalcApp/Program.cs" line="51" bodyfile="src/cmd/CalcApp/Program.cs" bodystart="51"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "calc_library.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="calc_library_8cs" kind="file">
    <compoundname>CalcLibrary.cs</compoundname>
    <sectiondef>
      <memberdef kind="function" id="calc_library_8cs_1a123" static="yes">
        <name>Calculate</name>
        <location file="libsrc/CalcLib/CalcLibrary.cs" line="68" bodyfile="libsrc/CalcLib/CalcLibrary.cs" bodystart="68"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            normalize_stderr = io.StringIO()
            with contextlib.redirect_stderr(normalize_stderr):
                normalize_function_references.normalize_xml_dir(str(xml_dir))

            program_xml = (xml_dir / "program.xml").read_text(encoding="utf-8")
            self.assertIn('references refid="calc_library_8cs_1a123"', program_xml)
            self.assertNotIn("Warning: static-cross-file-reference unresolved", normalize_stderr.getvalue())

    def test_c_keyword_phantom_excluded(self):
        """C キーワード (if, for など) が phantom memberdef として生成された場合に除外されることを確認する。

        Doxygen は EXTRACT_ALL=YES のとき、ソース内の制御構文 (if, for など) を
        「関数」として memberdef に出力することがある。この場合 bodyfile がソースファイルを
        指すため body_file == "" チェックでは除外できない。name が C キーワードかどうかで判定する。
        """
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "cmamng.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="cmamng_8c" kind="file">
    <compoundname>cmamng.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="cmamng_main" static="no">
        <name>main</name>
        <references refid="cmamng_if">if</references>
        <references refid="cmamng_for">for</references>
        <location file="src/prc/cmamng/cmamng.c" line="800" bodyfile="src/prc/cmamng/cmamng.c" bodystart="800"/>
      </memberdef>
      <memberdef kind="function" id="cmamng_if" static="no">
        <name>if</name>
        <location file="src/prc/cmamng/cmamng.c" line="926" bodyfile="src/prc/cmamng/cmamng.c" bodystart="926"/>
      </memberdef>
      <memberdef kind="function" id="cmamng_for" static="no">
        <name>for</name>
        <location file="src/prc/cmamng/cmamng.c" line="941" bodyfile="src/prc/cmamng/cmamng.c" bodystart="941"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            # C キーワードは function_rows に含まれない
            self.assertNotIn("cmamng_if", by_id)
            self.assertNotIn("cmamng_for", by_id)

            # main は function_rows に含まれる
            self.assertIn("cmamng_main", by_id)

            # if/for は inScopeCalleeCount にカウントされない
            self.assertEqual(by_id["cmamng_main"]["calleeCount"], 0)

            # edges にキーワードへのエッジが生成されない
            edge_callees = {callee for _, callee in call_pairs(data)}
            self.assertNotIn("cmamng_if", edge_callees)
            self.assertNotIn("cmamng_for", edge_callees)

            # reverse-boundary-caller 警告は出力されない
            self.assertNotIn("Warning: reverse-boundary-caller detected", stderr.getvalue())


    def test_external_callee_excluded(self):
        """bodyfile を持たない phantom な外部関数が正しく扱われることを確認する。

        Doxygen が標準ライブラリ関数などを呼び出し箇所を location とした phantom な
        memberdef として生成した場合 (bodyfile なし)、その関数は外部関数として扱われ:
        - 要素の一覧 (elements) に含まれない
        - 呼び出し元の関数の externalCallees に名前が現れる
        - edges にエッジが生成されない
        - Warning: reverse-boundary-caller が出力されない
        """
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "lib.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="lib_8c" kind="file">
    <compoundname>lib.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="lib_caller" static="no">
        <name>lib_caller</name>
        <references refid="ext_memcpy">memcpy</references>
        <references refid="ext_memset">memset</references>
        <location file="libsrc/lib.c" line="10" bodyfile="libsrc/lib.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            # phantom な外部関数: bodyfile/bodystart なし (call site の location のみ)
            write_xml(
                xml_dir,
                "src_phantom.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="src_8c" kind="file">
    <compoundname>src.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="ext_memcpy" static="no">
        <name>memcpy</name>
        <location file="src/src.c" line="100"/>
      </memberdef>
      <memberdef kind="function" id="ext_memset" static="no">
        <name>memset</name>
        <location file="src/src.c" line="200"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            # 外部関数は function_rows に含まれない
            self.assertNotIn("ext_memcpy", by_id)
            self.assertNotIn("ext_memset", by_id)

            # lib_caller は function_rows に含まれる
            self.assertIn("lib_caller", by_id)

            # externalCallees に外部関数名が現れる (名前順・重複排除)
            external_names = [ec["name"] for ec in by_id["lib_caller"]["externalCallees"]]
            self.assertEqual(external_names, ["memcpy", "memset"])

            # externalCalleeCount が正しい

            # 外部関数への edges は生成されない
            edge_callees = {callee for _, callee in call_pairs(data)}
            self.assertNotIn("ext_memcpy", edge_callees)
            self.assertNotIn("ext_memset", edge_callees)

            # inScopeCalleeCount は外部関数を含まない
            self.assertEqual(by_id["lib_caller"]["calleeCount"], 0)

            # reverse-boundary-caller 警告は出力されない
            self.assertNotIn("Warning: reverse-boundary-caller detected", stderr.getvalue())

    def test_phantom_shadows_internal_warning(self):
        """bodyfile なし phantom と同名の内部関数が存在する場合に Warning が出力されることを確認する。

        シグネチャ不一致の冗長な extern 宣言により Doxygen が別 ID の phantom を生成した場合に、
        依存関係マップで内部関数が外部扱いになる状況を検出する目的で Warning を出力する。
        """
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "com_cssub.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="com__CSSUB_8c" kind="file">
    <compoundname>com_CSSUB.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="phantom_csTtagSet" static="no">
        <name>csTtagSet</name>
        <location file="libsrc/com_CSSUB.c" line="45"/>
      </memberdef>
      <memberdef kind="function" id="api_TtagSet" static="no">
        <name>Api_com_TtagSet</name>
        <references refid="phantom_csTtagSet">csTtagSet</references>
        <location file="libsrc/com_CSSUB.c" line="611" bodyfile="libsrc/com_CSSUB.c" bodystart="611"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )
            write_xml(
                xml_dir,
                "com_cstags.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="com__csTags_8c" kind="file">
    <compoundname>com_csTags.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="real_csTtagSet" static="no">
        <name>csTtagSet</name>
        <location file="libsrc/com_csTags.c" line="179" bodyfile="libsrc/com_csTags.c" bodystart="179"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample")
            by_id = {row["id"]: row for row in data["elements"]}

            self.assertIn("Warning: phantom-shadows-internal:", stderr.getvalue())
            self.assertIn("csTtagSet", stderr.getvalue())
            self.assertNotIn("phantom_csTtagSet", by_id)
            self.assertIn("real_csTtagSet", by_id)
            self.assertIn("api_TtagSet", by_id)
            external_names = [ec["name"] for ec in by_id["api_TtagSet"]["externalCallees"]]
            self.assertIn("csTtagSet", external_names)

    def test_phantom_shadows_internal_warning_not_for_true_external(self):
        """同名の内部関数が存在しない場合は phantom-shadows-internal 警告が出ないことを確認する。"""
        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "lib.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="lib_8c" kind="file">
    <compoundname>lib.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="lib_caller" static="no">
        <name>lib_caller</name>
        <references refid="ext_memcpy">memcpy</references>
        <location file="libsrc/lib.c" line="10" bodyfile="libsrc/lib.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="ext_memcpy" static="no">
        <name>memcpy</name>
        <location file="libsrc/lib.c" line="100"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                generate_dependency_report.generate_report(xml_dir, output_dir, "sample")

            self.assertNotIn("Warning: phantom-shadows-internal:", stderr.getvalue())

    def test_target_git_info(self):
        # 対象欄への Git 情報付加を検証する。source_dir (Doxyfile.part の所在) が Git 管理下なら
        # 「対象: <カテゴリ> <ブランチ> (<短縮ハッシュ>)」、未コミットの追加・変更・削除が
        # あれば「*」付き、Git 管理下でなければ Git 情報は付かない。
        def run_git(repo, *args):
            return subprocess.run(
                ["git", "-C", str(repo), *args],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            ).stdout.strip()

        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "a.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="a_8c" kind="file">
    <compoundname>a.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="fn_a" static="yes">
        <name>fn_a</name>
        <location file="src/a.c" line="10" bodyfile="src/a.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            repo = temp_dir / "repo"
            repo.mkdir()
            run_git(repo, "init", "-q")
            run_git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
            run_git(repo, "config", "user.email", "test@example.com")
            run_git(repo, "config", "user.name", "test")
            (repo / "Doxyfile.part").write_text("", encoding="utf-8")
            run_git(repo, "add", ".")
            run_git(repo, "commit", "-q", "-m", "init")
            short_hash = run_git(repo, "rev-parse", "--short=7", "HEAD")
            self.assertEqual(len(short_hash), 7, msg=short_hash)

            # 1. クリーンな Git 管理下: ブランチ名と短縮ハッシュが付く (* なし)。
            out_clean = temp_dir / "clean"
            generate_dependency_report.generate_report(xml_dir, out_clean, "cat", repo)
            index_html = (out_clean / "index.html").read_text(encoding="utf-8")
            self.assertIn(
                "対象: cat main ({})</span>".format(short_hash), index_html
            )

            # 2. 未コミットの追加がある: 「*」が付く。
            (repo / "new.txt").write_text("x", encoding="utf-8")
            out_dirty = temp_dir / "dirty"
            generate_dependency_report.generate_report(xml_dir, out_dirty, "cat", repo)
            index_html = (out_dirty / "index.html").read_text(encoding="utf-8")
            self.assertIn(
                "対象: cat main ({}*)</span>".format(short_hash), index_html
            )

            # 3. Git 管理下でないディレクトリ: Git 情報は付かない。
            plain = temp_dir / "plain"
            plain.mkdir()
            out_plain = temp_dir / "plain_out"
            generate_dependency_report.generate_report(xml_dir, out_plain, "cat", plain)
            index_html = (out_plain / "index.html").read_text(encoding="utf-8")
            self.assertIn("対象: cat</span>", index_html)

            # 4. source_dir 省略時も Git 情報は付かない (従来互換)。
            out_none = temp_dir / "none"
            generate_dependency_report.generate_report(xml_dir, out_none, "cat")
            index_html = (out_none / "index.html").read_text(encoding="utf-8")
            self.assertIn("対象: cat</span>", index_html)

    def test_source_git_url(self):
        def run_git(repo, *args):
            return subprocess.run(
                ["git", "-C", str(repo), *args],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            ).stdout.strip()

        with tempfile.TemporaryDirectory() as temp_dir_text:
            temp_dir = Path(temp_dir_text)
            xml_dir = temp_dir / "xml"
            output_dir = temp_dir / "out"
            xml_dir.mkdir()
            write_xml(
                xml_dir,
                "a.xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="src_2a_8c" kind="file">
    <compoundname>src/a.c</compoundname>
    <location file="src/a.c"/>
    <sectiondef>
      <memberdef kind="function" id="fn_a" static="yes">
        <name>fn_a</name>
        <location file="src/a.c" line="10" bodyfile="src/a.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
            )

            repo = temp_dir / "repo"
            source_dir = repo / "prod"
            (source_dir / "src").mkdir(parents=True)
            (source_dir / "src" / "a.c").write_text("int fn_a(void) { return 0; }\n", encoding="utf-8")
            run_git(repo, "init", "-q")
            run_git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
            run_git(repo, "config", "user.email", "test@example.com")
            run_git(repo, "config", "user.name", "test")
            run_git(repo, "remote", "add", "origin", "git@github.com:example/project.git")
            run_git(repo, "add", ".")
            run_git(repo, "commit", "-q", "-m", "init")
            commit_hash = run_git(repo, "log", "-1", "--format=%H", "--", "prod/src/a.c")

            data = generate_dependency_report.generate_report(xml_dir, output_dir, "sample", source_dir)
            by_id = {row["id"]: row for row in data["elements"]}
            by_file = {row["path"]: row for row in data["files"]}

            expected_file_url = "https://github.com/example/project/blob/{}/prod/src/a.c".format(commit_hash)
            self.assertEqual(by_file["src/a.c"]["gitUrl"], expected_file_url)
            self.assertEqual(by_id["fn_a"]["gitUrl"], expected_file_url + "#L10")
            self.assertEqual(by_id["fn_a"]["sourceUrl"], "../src_2a_8c_source.html#l00010")

            data_js = (output_dir / "dependency-data.js").read_text(encoding="utf-8")
            self.assertIn('"gitUrl": "{}#L10"'.format(expected_file_url), data_js)
            index_html = (output_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("const url = source ? (fn.gitUrl || fn.sourceUrl) : fn.htmlUrl;", index_html)

            plain_out = temp_dir / "plain"
            plain_source_dir = temp_dir / "plain-source"
            plain_source_dir.mkdir()
            plain_data = generate_dependency_report.generate_report(xml_dir, plain_out, "sample", plain_source_dir)
            plain_by_id = {row["id"]: row for row in plain_data["elements"]}
            self.assertEqual(plain_by_id["fn_a"]["gitUrl"], "")
            self.assertEqual(plain_by_id["fn_a"]["sourceUrl"], "../src_2a_8c_source.html#l00010")

            mapped_repo = temp_dir / "mapped-repo"
            mapped_source_dir = mapped_repo / "prod"
            (mapped_source_dir / "src").mkdir(parents=True)
            (mapped_source_dir / "src" / "a.c").write_text("int fn_a(void) { return 0; }\n", encoding="utf-8")
            run_git(mapped_repo, "init", "-q")
            run_git(mapped_repo, "config", "user.email", "test@example.com")
            run_git(mapped_repo, "config", "user.name", "test")
            run_git(mapped_repo, "remote", "add", "origin", "git@git.internal:example/project.git")
            run_git(mapped_repo, "add", ".")
            run_git(mapped_repo, "commit", "-q", "-m", "init")
            mapped_hash = run_git(mapped_repo, "log", "-1", "--format=%H", "--", "prod/src/a.c")
            original_provider = os.environ.get("GIT_LINK_HOST_PROVIDER")
            os.environ["GIT_LINK_HOST_PROVIDER"] = "git.internal=gitlab@web.internal"
            try:
                mapped_out = temp_dir / "mapped"
                mapped_data = generate_dependency_report.generate_report(xml_dir, mapped_out, "sample", mapped_source_dir)
            finally:
                if original_provider is None:
                    os.environ.pop("GIT_LINK_HOST_PROVIDER", None)
                else:
                    os.environ["GIT_LINK_HOST_PROVIDER"] = original_provider
            mapped_by_file = {row["path"]: row for row in mapped_data["files"]}
            expected_mapped_url = "https://web.internal/example/project/-/blob/{}/prod/src/a.c".format(mapped_hash)
            self.assertEqual(mapped_by_file["src/a.c"]["gitUrl"], expected_mapped_url)


def line_xml(number, *parts):
    """programlisting の 1 行。parts は文字列、または (参照の id, 名前)。"""
    text = ""
    for part in parts:
        if isinstance(part, tuple):
            text += '<ref refid="{}" kindref="member">{}</ref>'.format(part[0], html.escape(part[1]))
        else:
            text += html.escape(part).replace(" ", "<sp/>")
    return '<codeline lineno="{}"><highlight class="normal">{}</highlight></codeline>'.format(number, text)


def member_xml(kind, member_id, name, place, body=None, decl=None, inner="", **attributes):
    """memberdef。place、body、decl は (ファイル, 行) または (ファイル, 開始行, 終了行)。"""
    attrs = "".join(' {}="{}"'.format(key, value) for key, value in {"prot": "public", "static": "no", **attributes}.items())
    location = 'file="{}" line="{}"'.format(*place[:2])
    if body is not None:
        location += ' bodyfile="{}" bodystart="{}" bodyend="{}"'.format(body[0], body[1], body[2] if len(body) > 2 else -1)
    if decl is not None:
        location += ' declfile="{}" declline="{}"'.format(*decl[:2])
    return '<memberdef kind="{}" id="{}"{}><name>{}</name>{}<location {}/></memberdef>'.format(
        kind, member_id, attrs, name, inner, location
    )


def references_xml(*targets):
    return "".join('<references refid="{}">{}</references>'.format(*target) for target in targets)


def ref_xml(refid, name):
    return '<ref refid="{}" kindref="member">{}</ref>'.format(refid, name)


def compound_xml(kind, compound_id, name, inner="", place=None, body=None, **attributes):
    attrs = "".join(' {}="{}"'.format(key, value) for key, value in attributes.items())
    location = ""
    if place is not None:
        location = '<location file="{}" line="{}"'.format(*(place if isinstance(place, tuple) else (place, 1)))
        if body is not None:
            location += ' bodyfile="{}" bodystart="{}" bodyend="{}"'.format(*body)
        location += "/>"
    return (
        '<?xml version="1.0" encoding="UTF-8"?><doxygen><compounddef id="{}" kind="{}"{}>'
        "<compoundname>{}</compoundname>{}{}</compounddef></doxygen>"
    ).format(compound_id, kind, attrs, name, inner, location)


def file_xml(path, *members, lines=(), includes=()):
    compound_id = path.replace("_", "__").replace("/", "_2").replace(".", "_8")
    inner = "".join('<includes refid="{}" local="no">x</includes>'.format(target) for target in includes)
    inner += "<sectiondef>{}</sectiondef>".format("".join(members))
    inner += "<programlisting>{}</programlisting>".format("".join(lines))
    return compound_id + ".xml", compound_xml("file", compound_id, path, inner, path)


class DependencyElementsTest(unittest.TestCase):
    """関数以外の要素、範囲、関係、計算、出力のテスト。"""

    def generate(self, *documents):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        xml_dir = Path(temp_dir.name) / "xml"
        self.output_dir = Path(temp_dir.name) / "out"
        xml_dir.mkdir()
        for name, content in documents:
            write_xml(xml_dir, name, content)
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.data = generate_dependency_report.generate_report(xml_dir, self.output_dir, "sample")
        self.stderr = stderr.getvalue()
        self.by_id = {row["id"]: row for row in self.data["elements"]}
        self.edges = {(edge["from"], edge["to"]): edge["relation"] for edge in self.data["edges"]}
        self.macro_edges = {(edge["from"], edge["to"]): edge for edge in self.data["macroEdges"]}
        return self.data

    def column(self, name):
        return {element_id: row[name] for element_id, row in self.by_id.items()}

    # --- 種類 ---

    def test_element_kinds(self):
        source = "libsrc/a.c"

        def variable(member_id, name, type_text, **attributes):
            return member_xml(
                "variable", member_id, name, (source, 1), body=None if attributes.get("extern") else (source, 1),
                inner="<type>{}</type>".format(type_text), static="yes" if "extern" not in attributes else "no",
                **attributes
            )

        self.generate(
            file_xml(
                source,
                member_xml("function", "f", "f", (source, 10), (source, 10, 12)),
                member_xml("define", "m", "M", (source, 2), (source, 2)),
                member_xml("enum", "e", "e", (source, 3), (source, 3, 4), inner='<enumvalue id="v"><name>V</name></enumvalue>'),
                variable("table", "table", "const int"),
                variable("text", "text", "const char *const"),
                variable("message", "message", "const char *"),
                variable("handlers", "handlers", "int(*const"),
                variable("limit", "limit", "int", constexpr="yes"),
                variable("environ", "environ", "char **", extern="yes"),
                member_xml("typedef", "callback", "callback", (source, 9), (source, 9),
                           inner="<type>void(*</type><argsstring>)(void)</argsstring>"),
            ),
            (
                "structs.xml",
                compound_xml(
                    "struct", "structs", "s",
                    "<sectiondef>{}</sectiondef>".format(member_xml("variable", "s_m", "m", (source, 21), (source, 21))),
                    (source, 20), (source, 20, 22),
                ),
            ),
        )
        self.assertEqual(
            self.column("kind"),
            {
                "f": "function",
                "m": "macro",
                "e": "enum",
                "table": "constant",
                "text": "constant",
                "message": "variable",
                "handlers": "constant",
                "limit": "constant",
                "callback": "alias",
                "structs": "type",
            },
        )
        self.assertEqual(self.by_id["structs"]["typeKind"], "struct")
        self.assertEqual(self.by_id["structs"]["htmlUrl"], "../structs.html")

    def test_typedef_forms(self):
        header = "include/a.h"

        def typedef(member_id, name, type_xml, args=""):
            return member_xml("typedef", member_id, name, (header, 1),
                              inner="<type>{}</type><argsstring>{}</argsstring>".format(type_xml, args))

        self.generate(
            file_xml(
                header,
                # typedef struct foo { ... } foo;
                typedef("t_foo", "foo", "struct foo"),
                # typedef struct bar_tag { ... } bar;
                typedef("t_bar", "bar", "struct " + ref_xml("structbar__tag", "bar_tag")),
                # typedef enum color { ... } color;
                member_xml("enum", "e_color", "color", (header, 5), (header, 5, 6)),
                typedef("t_color", "color", "enum " + ref_xml("e_color", "color")),
                # 名前のない struct と enum の typedef は、Doxygen が typedef の名前を付けて出力する。
                member_xml("enum", "e_mode", "mode", (header, 7), (header, 7, 8)),
                # 本体が別のファイルにある
                typedef("t_handle", "handle", "struct handle"),
                # 本体が XML にない
                typedef("t_opaque", "opaque", "struct opaque"),
                typedef("t_stat", "file_stat", "struct stat"),
                # 関数ポインター、整数型、ポインター、配列
                typedef("t_fn", "fn", "void(*", ")(int value)"),
                typedef("t_id", "id", "uint64_t"),
                typedef("t_ptr", "foo_ptr", "struct foo *"),
                typedef("t_array", "foo_array", "struct foo", "[4]"),
            ),
            ("structfoo.xml", compound_xml("struct", "structfoo", "foo", "", (header, 2), (header, 2, 3))),
            ("structbar__tag.xml", compound_xml("struct", "structbar__tag", "bar_tag", "", (header, 4), (header, 4, 4))),
            ("structanon.xml", compound_xml("struct", "structanon", "anon", "", (header, 9), (header, 9, 10))),
            ("structhandle.xml", compound_xml("struct", "structhandle", "handle", "", ("libsrc/a.c", 5), ("libsrc/a.c", 5, 8))),
        )
        self.assertEqual(
            {element_id: (row["kind"], row["name"]) for element_id, row in self.by_id.items()},
            {
                "structfoo": ("type", "foo"),
                "structbar__tag": ("type", "bar_tag"),
                "e_color": ("enum", "color"),
                "e_mode": ("enum", "mode"),
                "structanon": ("type", "anon"),
                "structhandle": ("type", "handle"),
                "t_opaque": ("type", "opaque"),
                "t_stat": ("alias", "file_stat"),
                "t_fn": ("alias", "fn"),
                "t_id": ("alias", "id"),
                "t_ptr": ("alias", "foo_ptr"),
                "t_array": ("alias", "foo_array"),
            },
        )
        self.assertEqual(self.by_id["structbar__tag"]["otherNames"], ["bar"])
        self.assertEqual(self.by_id["structfoo"]["otherNames"], [])
        self.assertTrue(self.by_id["t_opaque"]["bodyMissing"])
        self.assertEqual(self.by_id["t_opaque"]["typeKind"], "struct")
        self.assertNotIn("bodyMissing", self.by_id["structhandle"])
        # 本体が .c にあっても、typedef が include にあれば公開とする。
        self.assertEqual(self.by_id["structhandle"]["file"], "libsrc/a.c")
        self.assertEqual(self.by_id["structhandle"]["scope"], "public")
        self.assertEqual(self.by_id["structhandle"]["declaredIn"], [header])

    def test_enum_values(self):
        header, source = "include/a.h", "libsrc/a.c"
        enum_hash, value_hash = "a" + "1" * 32, "a" + "2" * 32
        self.generate(
            (
                "group__G.xml",
                compound_xml(
                    "group", "group__G", "G",
                    "<title>グループ</title><sectiondef>{}</sectiondef>".format(
                        member_xml(
                            "enum", "group__G_1g" + enum_hash, "mode", (header, 2), (header, 2, 5),
                            inner='<enumvalue id="group__G_1gg{}{}"><name>MODE_A</name><initializer>= 1</initializer></enumvalue>'
                                  '<enumvalue id="group__G_1gg{}{}"><name>MODE_B</name></enumvalue>'.format(
                                      enum_hash, value_hash, enum_hash, "a" + "3" * 32),
                        )
                    ),
                ),
            ),
            file_xml(header, member_xml("enum", "anon", "@123", (header, 9), (header, 9, 9),
                                        inner='<enumvalue id="anon_v"><name>LIMIT</name></enumvalue>')),
            file_xml(
                source,
                # 参照の id は、グループではなくファイルのページ名で書かれる。
                member_xml("function", "f", "f", (source, 1), (source, 1, 3),
                           inner=references_xml(("a_8h_1ga" + "1" * 32 + value_hash, "MODE_A"))),
            ),
        )
        enum_id = "group__G_1g" + enum_hash
        self.assertEqual(self.edges, {("f", enum_id): "use"})
        self.assertEqual(
            self.by_id[enum_id]["enumValues"],
            [
                {"name": "MODE_A", "initializer": "1", "users": ["f"]},
                {"name": "MODE_B", "initializer": "", "users": []},
            ],
        )
        self.assertEqual(self.by_id["anon"]["name"], "(名前なし: LIMIT …)")

    # --- OS ごとの定義 ---

    def test_definitions_split_by_platform(self):
        header, internal = "include/net.h", "include_internal/net_internal.h"
        linux, windows, common = "libsrc/net_linux.c", "libsrc/net_windows.c", "libsrc/common.c"
        mixed = references_xml(("linux_api", "linux_api"), ("windows_api", "windows_api"), ("m_linux", "RETRY"))

        def public(member_id, path, line, inner=""):
            return member_xml("function", member_id, "net_open", (path, line), (path, line, line + 2), inner=inner)

        self.generate(
            file_xml(header, member_xml("function", "decl", "net_open", (header, 5), (linux, 10, 12), (header, 5), mixed)),
            file_xml(internal,
                     member_xml("function", "linux_api", "linux_api", (internal, 1), (internal, 1, 1)),
                     member_xml("function", "windows_api", "windows_api", (internal, 2), (internal, 2, 2))),
            file_xml(
                linux,
                public("def_linux", linux, 10, mixed),
                member_xml("define", "m_linux", "RETRY", (linux, 2), (linux, 2)),
                member_xml("function", "near_linux", "near_linux", (linux, 20), (linux, 20, 22), static="yes",
                           inner=references_xml(("decl", "net_open"))),
                lines=[line_xml(11, "  ", ("linux_api", "linux_api"), "(", ("m_linux", "RETRY"), ");")],
            ),
            file_xml(
                windows,
                public("def_windows", windows, 30, mixed),
                member_xml("define", "m_windows", "RETRY", (windows, 2), (windows, 2)),
                lines=[line_xml(31, "  ", ("windows_api", "windows_api"), "(", ("m_linux", "RETRY"), ");")],
            ),
            file_xml(
                "libsrc/other_windows.c",
                member_xml("function", "peer_windows", "peer_windows", ("libsrc/other_windows.c", 1),
                           ("libsrc/other_windows.c", 1, 3), inner=references_xml(("decl", "net_open"))),
            ),
            # OS の名前のないファイルに分かれた定義
            file_xml("src/boot.h", member_xml("function", "boot_decl", "boot", ("src/boot.h", 1), ("src/y/boot.c", 1, 2), ("src/boot.h", 1))),
            file_xml("src/x/boot.c",
                     member_xml("function", "boot_x", "boot", ("src/x/boot.c", 1), ("src/x/boot.c", 1, 2)),
                     member_xml("function", "near_boot", "near_boot", ("src/x/boot.c", 5), ("src/x/boot.c", 5, 6), static="yes",
                                inner=references_xml(("boot_y", "boot")))),
            file_xml("src/y/boot.c", member_xml("function", "boot_y", "boot", ("src/y/boot.c", 1), ("src/y/boot.c", 1, 2))),
            file_xml(common, member_xml("function", "caller", "caller", (common, 1), (common, 1, 3),
                                        inner=references_xml(("decl", "net_open")))),
        )
        linux_id = "def_linux" if "def_linux" in self.by_id else "decl"
        self.assertEqual(
            sorted(row["file"] for row in self.by_id.values() if row["name"] == "net_open"), [linux, windows]
        )
        self.assertEqual(self.by_id[linux_id]["scope"], "public")
        self.assertEqual(self.by_id["def_windows"]["scope"], "public")
        # 使用元は両方の定義に付ける。同じファイル、同じ OS の名前のファイルの定義があれば、それだけにする。
        self.assertEqual(self.edges[("caller", linux_id)], "call")
        self.assertEqual(self.edges[("caller", "def_windows")], "call")
        self.assertIn(("near_linux", linux_id), self.edges)
        self.assertNotIn(("near_linux", "def_windows"), self.edges)
        self.assertIn(("peer_windows", "def_windows"), self.edges)
        self.assertNotIn(("peer_windows", linux_id), self.edges)
        self.assertIn(("near_boot", "boot_x"), self.edges)
        self.assertNotIn(("near_boot", "boot_y"), self.edges)
        # references に混ざった、もう片方の本体の参照は、使用先にしない。
        targets = lambda source_id: {target for source, target in self.edges if source == source_id}
        self.assertEqual(targets(linux_id), {"linux_api", "m_linux"})
        self.assertEqual(targets("def_windows"), {"windows_api", "m_windows"})

    def test_split_definitions_share_declaration(self):
        """宣言が属するグループ、宣言に付いたマクロ、引数の型は、すべての定義に付ける。"""
        header, linux, windows = "include/net.h", "libsrc/net_linux.c", "libsrc/net_windows.c"
        signature = "<type>{} int</type><param><type>{} *</type></param>".format(
            ref_xml("export", "NET_EXPORT"), ref_xml("structnet", "net"))
        declaration = member_xml("function", "group__NET_1decl", "net_open", (header, 5), (linux, 10, 12), (header, 5),
                                 signature + references_xml(("low", "low")))
        self.generate(
            ("group__NET.xml", compound_xml("group", "group__NET", "NET", "<title>通信</title><sectiondef>{}</sectiondef>".format(declaration))),
            ("structnet.xml", compound_xml("struct", "structnet", "net", "", (header, 2), (header, 2, 3))),
            file_xml(header, member_xml("define", "export", "NET_EXPORT", (header, 1), (header, 1))),
            file_xml(
                linux,
                member_xml("function", "def_linux", "net_open", (linux, 10), (linux, 10, 12), inner=references_xml(("low", "low"))),
                member_xml("function", "low", "low", (linux, 1), (linux, 1, 2), static="yes"),
                lines=[line_xml(11, "  ", ("low", "low"), "();")],
            ),
            file_xml(windows, member_xml("function", "def_windows", "net_open", (windows, 20), (windows, 20, 22),
                                         inner=references_xml(("low", "low"))),
                     lines=[line_xml(21, "  ", ("export", "UNUSED"), ";")]),
        )
        opens = {row["file"]: row for row in self.by_id.values() if row["name"] == "net_open"}
        self.assertEqual(sorted(opens), [linux, windows])
        self.assertEqual([row["groupTitle"] for row in opens.values()], ["通信", "通信"])
        targets = {
            path: {target for source, target in self.edges if source == row["id"]} for path, row in opens.items()
        }
        self.assertEqual(targets, {linux: {"export", "structnet", "low"}, windows: {"export", "structnet"}})
        self.assertEqual(self.by_id["export"]["userCount"], 2)
        # static の関数など、宣言を共有しない要素には付けない。
        self.assertEqual(self.by_id["low"]["groupId"], "")

    def test_definitions_in_same_file_are_merged(self):
        header, source, tool = "include/con.h", "libsrc/con.c", "src/cmd/tool.h"
        self.generate(
            file_xml(header, member_xml("function", "decl", "con_write", (header, 3), (source, 80, 85), (header, 3),
                                        inner=references_xml(("low", "low")))),
            file_xml(
                source,
                member_xml("function", "def", "con_write", (source, 10), (source, 10, 20),
                           inner=references_xml(("high", "high"))),
                member_xml("function", "high", "high", (source, 30), (source, 30, 31), static="yes"),
                member_xml("function", "low", "low", (source, 40), (source, 40, 41), static="yes"),
            ),
            file_xml(
                tool,
                member_xml("define", "pid_linux", "GET_PID", (tool, 5), (tool, 5), inner="<initializer>{}</initializer>".format(ref_xml("low2", "low2"))),
                member_xml("define", "pid_windows", "GET_PID", (tool, 9), (tool, 9), inner="<initializer>{}</initializer>".format(ref_xml("high2", "high2"))),
                member_xml("define", "low2", "low2", (tool, 1), (tool, 1)),
                member_xml("define", "high2", "high2", (tool, 2), (tool, 2)),
            ),
        )
        writes = [row for row in self.by_id.values() if row["name"] == "con_write"]
        self.assertEqual([(row["file"], row["line"], row["scope"]) for row in writes], [(source, 10, "public")])
        self.assertEqual({target for source_id, target in self.edges if source_id == writes[0]["id"]}, {"high", "low"})
        macros = [row for row in self.by_id.values() if row["name"] == "GET_PID"]
        self.assertEqual([row["line"] for row in macros], [5])
        self.assertEqual({target for source_id, target in self.edges if source_id == macros[0]["id"]}, {"high2", "low2"})

    def test_sources_whose_name_starts_with_index(self):
        """index.c のように、XML の名前が目次と同じ index で始まるソースも、ほかのソースと同じく扱う。"""
        def function(member_id, name, line, *targets, **attributes):
            return member_xml("function", member_id, name, ("src/index.c", line), ("src/index.c", line, line + 1),
                              inner=references_xml(*targets), **attributes)

        documents = [
            ("index_8c.xml", file_xml(
                "src/index.c",
                function("index_usage", "usage", 1, static="yes"),
                function("index_main", "main", 5, ("other_usage", "usage"), ("index_find", "find_field")),
            )[1]),
            ("index__internal_8h.xml", file_xml(
                "include_internal/index_internal.h",
                member_xml("function", "index_find", "find_field", ("include_internal/index_internal.h", 3), ("src/index.c", 9, 10)),
            )[1]),
            file_xml("src/other.c", member_xml("function", "other_usage", "usage", ("src/other.c", 1), ("src/other.c", 1, 2), static="yes")),
            # 目次の 2 つは、要素の定義ではないため読まない。
            ("index.xml", '<doxygenindex><compound refid="index_8c" kind="file"><name>index.c</name></compound></doxygenindex>'),
            ("indexpage.xml", compound_xml("page", "indexpage", "index", "<sectiondef>{}</sectiondef>".format(
                function("page_function", "page_function", 20)))),
        ]
        self.generate(*documents)
        self.assertEqual(sorted(self.by_id), ["index_find", "index_main", "index_usage", "other_usage"])
        self.assertEqual({row["file"] for row in self.data["elements"]}, {"src/index.c", "src/other.c"})
        self.assertIn(("index_main", "index_find"), self.edges)

        # 呼び出し先が、ほかのファイルの同じ名前の static の関数になる参照の補正も、index.c に行う。
        with tempfile.TemporaryDirectory() as temp_dir_text:
            xml_dir = Path(temp_dir_text)
            for name, content in documents:
                write_xml(xml_dir, name, content)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                normalize_function_references.normalize_xml_dir(str(xml_dir))
            self.assertIn("Info: static-cross-file-reference remapped", stderr.getvalue())
            self.assertIn('refid="index_usage"', (xml_dir / "index_8c.xml").read_text(encoding="utf-8"))

    def test_struct_split_by_platform_keeps_dependencies(self):
        linux, windows = "libsrc/map_linux.c", "libsrc/map_windows.c"
        self.generate(
            ("structmap.xml", compound_xml("struct", "structmap", "map", "<sectiondef>{}</sectiondef>".format(
                member_xml("variable", "map_fd", "fd", (linux, 6), (linux, 6))), (linux, 5), (linux, 5, 7))),
            file_xml(linux),
            file_xml(
                windows,
                member_xml("function", "f", "f", (windows, 20), (windows, 20, 22)),
                lines=[
                    line_xml(5, "struct ", ("structmap", "map")),
                    line_xml(6, "{"),
                    line_xml(21, "  item->", ("map_fd", "fd"), " = 0;"),
                ],
            ),
        )
        self.assertEqual(self.edges, {("f", "structmap"): "use"})
        self.assertNotIn("cross-file-reference", self.stderr)

    # --- 範囲 ---

    def test_scopes(self):
        def function(member_id, path, line=1, header=None, **attributes):
            decl = (header, 3) if header else None
            return member_xml("function", member_id, member_id, (path, line), (path, line, line + 1), decl, **attributes)

        def declaration(member_id, name, header, path, line=1):
            return member_xml("function", member_id, name, (header, 3), (path, line, line + 1), (header, 3))

        self.generate(
            file_xml("include/api.h",
                     declaration("d_public", "f_public", "include/api.h", "libsrc/a.c", 1),
                     declaration("d_both", "f_both", "include/api.h", "libsrc/a.c", 11),
                     declaration("d_platform", "f_platform", "include/api.h", "libsrc/p_linux.c", 1),
                     member_xml("typedef", "t_handle", "handle", ("include/api.h", 9), inner="<type>struct handle</type><argsstring></argsstring>"),
                     member_xml("function", "f_inline", "f_inline", ("include/api.h", 20), ("include/api.h", 20, 21), static="yes")),
            file_xml("include_internal/int.h",
                     declaration("d_both2", "f_both", "include_internal/int.h", "libsrc/a.c", 11),
                     lines=[line_xml(8, "  struct ", ("structbody", "body"), " *next;")]),
            file_xml("src/cmd/tool.h", declaration("d_module", "f_module", "src/cmd/tool.h", "src/cmd/tool.c", 5)),
            file_xml("libsrc/local.h", member_xml("define", "m_module", "M_MODULE", ("libsrc/local.h", 1), ("libsrc/local.h", 1))),
            file_xml("common/other.h", member_xml("define", "m_other", "M_OTHER", ("common/other.h", 1), ("common/other.h", 1))),
            file_xml("libsrc/a.c",
                     function("x1", "libsrc/a.c", 1).replace("<name>x1<", "<name>f_public<"),
                     function("x2", "libsrc/a.c", 11).replace("<name>x2<", "<name>f_both<"),
                     function("f_static", "libsrc/a.c", 21, static="yes"),
                     function("f_nowhere", "libsrc/a.c", 31),
                     member_xml("define", "m_file", "M_FILE", ("libsrc/a.c", 40), ("libsrc/a.c", 40)),
                     member_xml("variable", "v_global", "v_global", ("libsrc/a.c", 41), ("libsrc/a.c", 41), inner="<type>int</type>"),
                     member_xml("variable", "v_static", "v_static", ("libsrc/a.c", 42), ("libsrc/a.c", 42), inner="<type>int</type>", static="yes")),
            file_xml("libsrc/p_linux.c", function("p1", "libsrc/p_linux.c").replace("<name>p1<", "<name>f_platform<")),
            file_xml("libsrc/p_windows.c", function("p2", "libsrc/p_windows.c").replace("<name>p2<", "<name>f_platform<")),
            file_xml("src/cmd/tool.c",
                     function("x3", "src/cmd/tool.c", 5).replace("<name>x3<", "<name>f_module<"),
                     function("main_id", "src/cmd/tool.c", 9).replace("<name>main_id<", "<name>main<")),
            ("structhandle.xml", compound_xml("struct", "structhandle", "handle", "", ("libsrc/a.c", 50), ("libsrc/a.c", 50, 52))),
            ("structbody.xml", compound_xml("struct", "structbody", "body", "", ("libsrc/a.c", 60), ("libsrc/a.c", 60, 62))),
        )
        scopes = defaultdict(set)
        for row in self.by_id.values():
            scopes[row["name"]].add(row["scope"])
        self.assertEqual(
            dict(scopes),
            {
                "f_public": {"public"},
                "f_both": {"public"},
                "f_platform": {"public"},
                "f_inline": {"public"},
                "handle": {"public"},
                "body": {"app"},
                "f_module": {"module"},
                "M_MODULE": {"module"},
                "M_OTHER": {"app"},
                "f_static": {"file"},
                "f_nowhere": {"app"},
                "main": {"app"},
                "M_FILE": {"file"},
                "v_global": {"app"},
                "v_static": {"file"},
            },
        )

    def test_csharp_scopes_and_elements(self):
        lib, tool = "libsrc/Lib/Lib.cs", "src/cmd/App/Program.cs"

        def class_xml(compound_id, name, prot, path, *members):
            return compound_id + ".xml", compound_xml(
                "class", compound_id, name, "<sectiondef>{}</sectiondef>".format("".join(members)),
                (path, 1), (path, 1, 50), prot=prot)

        def method(member_id, name, prot, path, line):
            return member_xml("function", member_id, name.rsplit(".", 1)[1], (path, line), (path, line, line + 2),
                              inner="<qualifiedname>{}</qualifiedname>".format(name), prot=prot, static="yes")

        self.generate(
            class_xml(
                "classLib_1_1Api", "Lib::Api", "public", lib,
                method("run", "Lib.Api.Run", "public", lib, 10),
                method("hide", "Lib.Api.Hide", "private", lib, 20),
                member_xml("variable", "ok", "OK", (lib, 3), (lib, 3), prot="public", static="yes",
                           inner="<type>const int</type><qualifiedname>Lib.Api.OK</qualifiedname>"),
                member_xml("variable", "field", "field", (lib, 4), (lib, 4), prot="private", inner="<type>int</type>"),
                member_xml("property", "value", "Value", (lib, 5), (lib, 5, 5)),
            ),
            class_xml("classLib_1_1Native", "Lib::Native", "package", lib.replace("Lib.cs", "Native.cs"),
                      method("native", "Lib.Native.Call", "public", lib.replace("Lib.cs", "Native.cs"), 10)),
            class_xml("classApp_1_1Program", "App::Program", "public", tool, method("main", "App.Program.Main", "public", tool, 10)),
            file_xml(
                lib,
                lines=[
                    line_xml(2, "// ", ("classLib_1_1Api", "Api")),
                    line_xml(10, "public static ", ("classLib_1_1Native", "Native"), " ", ("run", "Run"), "()"),
                    line_xml(11, "  return ", ("value", "Value"), ";"),
                    # 型の行にある、その型のメソッドへの参照は、依存にしない。
                    line_xml(40, "// ", ("run", "Run")),
                ],
            ),
        )
        self.assertEqual(
            {row["name"]: (row["kind"], row["scope"]) for row in self.by_id.values()},
            {
                "Api": ("type", "public"),
                "Run": ("function", "public"),
                "Hide": ("function", "file"),
                "OK": ("constant", "public"),
                "Native": ("type", "app"),
                "Call": ("function", "app"),
                "Program": ("type", "app"),
                "Main": ("function", "app"),
            },
        )
        self.assertEqual(self.by_id["run"]["qualifiedName"], "Lib.Api.Run")
        self.assertEqual(self.by_id["run"]["ownerType"], "classLib_1_1Api")
        # メソッドの行は、クラスではなくメソッドのものとする。メンバーは、直前の記号を問わず型への依存とする。
        self.assertEqual(self.edges, {("run", "classLib_1_1Native"): "use", ("run", "classLib_1_1Api"): "use"})

    def test_anonymous_namespace_is_omitted_from_qualified_name(self):
        path = "src/cmd/bench/bench.cc"
        self.generate(file_xml(
            path,
            member_xml("function", "run", "run", (path, 5), (path, 5, 6), inner="<qualifiedname>@0123::run</qualifiedname>"),
            member_xml("function", "stop", "stop", (path, 9), (path, 9, 10), inner="<qualifiedname>bench::@0123::stop</qualifiedname>"),
        ))
        self.assertEqual(self.column("qualifiedName"), {"run": "run", "stop": "bench::stop"})
        # 名前のない名前空間の関数は、static がなくてもファイルの外から使えない。
        self.assertEqual(self.column("scope"), {"run": "file", "stop": "file"})

    # --- 関係 ---

    def test_relations(self):
        source = "libsrc/a.c"

        def initializer(*targets):
            return "<initializer>{}</initializer>".format("".join(ref_xml(target, target) for target in targets))

        everything = ("f2", "m2", "c2", "v2", "e2", "t2", "a2")
        self.generate(
            file_xml(
                source,
                member_xml("function", "f1", "f1", (source, 10), (source, 10, 12),
                           inner=references_xml(*[(target, target) for target in everything if target != "t2"])
                           + "<param><type>{}</type></param>".format(ref_xml("t2", "t2"))),
                member_xml("function", "f2", "f2", (source, 20), (source, 20, 21), static="yes"),
                member_xml("define", "m1", "m1", (source, 1), (source, 1), inner=initializer(*everything)),
                member_xml("define", "m2", "m2", (source, 2), (source, 2)),
                member_xml("variable", "c1", "c1", (source, 3), (source, 3), static="yes",
                           inner="<type>const int</type>" + initializer(*everything)),
                member_xml("variable", "c2", "c2", (source, 4), (source, 4), static="yes", inner="<type>const int</type>"),
                member_xml("variable", "v2", "v2", (source, 5), (source, 5), static="yes", inner="<type>int</type>"),
                member_xml("enum", "e1", "e1", (source, 30), (source, 30, 31)),
                member_xml("enum", "e2", "e2", (source, 6), (source, 6, 6)),
                member_xml("typedef", "a1", "a1", (source, 7), (source, 7),
                           inner="<type>{}(*</type><argsstring>)(void)</argsstring>".format(ref_xml("t2", "t2"))),
                member_xml("typedef", "a2", "a2", (source, 8), (source, 8), inner="<type>int</type><argsstring></argsstring>"),
                lines=[
                    line_xml(31, "E1_VALUE = ", ("m2", "m2")),
                    line_xml(41, "  int values[", ("m2", "m2"), "];"),
                ],
            ),
            ("structt1.xml", compound_xml("struct", "t1", "t1", "<sectiondef>{}</sectiondef>".format(
                "".join(member_xml("variable", "t1_" + target, target, (source, 42), (source, 42),
                                   inner="<type>{}</type>".format(ref_xml(target, target))) for target in ("t2", "e2", "a2"))),
                (source, 40), (source, 40, 43))),
            ("structt2.xml", compound_xml("struct", "t2", "t2", "", (source, 50), (source, 50, 51))),
        )
        relations = {}
        for (source_id, target_id), relation in self.edges.items():
            relations.setdefault(source_id, {})[target_id] = relation
        uses = {"m2": "use", "c2": "use", "v2": "use", "e2": "use", "t2": "use", "a2": "use"}
        self.assertEqual(relations["f1"], {"f2": "call", **uses})
        self.assertEqual(relations["m1"], {"f2": "call", **{target: "define" for target in uses}})
        self.assertEqual(
            relations["c1"],
            {"f2": "define", "m2": "define", "c2": "define", "v2": "define", "e2": "use", "t2": "use", "a2": "use"},
        )
        self.assertEqual(relations["e1"], {"m2": "define"})
        self.assertEqual(relations["t1"], {"m2": "define", "t2": "contain", "e2": "contain", "a2": "contain"})
        self.assertEqual(relations["a1"], {"t2": "define"})

    # --- 行からの依存 ---

    def test_dependencies_from_source_lines(self):
        source = "libsrc/a.c"
        self.generate(
            file_xml(
                source,
                member_xml("function", "f", "f", (source, 30), (source, 30, 40)),
                member_xml("typedef", "callback", "callback", (source, 1), (source, 1),
                           inner="<type>void(*</type><argsstring>)(const event *e)</argsstring>"),
                member_xml("variable", "table", "table", (source, 5), (source, 5, 9), static="yes", inner="<type>const int</type>"),
                member_xml("variable", "single", "single", (source, 10), (source, 10), static="yes", inner="<type>int</type>"),
                member_xml("define", "size", "SIZE", (source, 20), (source, 20)),
                member_xml("define", "limit", "LIMIT", (source, 21), (source, 21)),
                lines=[
                    line_xml(1, "typedef void (*", ("callback", "callback"), ")(int value,"),
                    line_xml(2, "    const ", ("structevent", "event"), " *e);"),
                    line_xml(7, "  ", ("size", "SIZE"), ","),
                    line_xml(10, "static int ", ("single", "single")),
                    line_xml(11, "    = ", ("limit", "LIMIT"), ";"),
                    line_xml(12, "", ("size", "SIZE"), ";"),
                    line_xml(31, "  ", ("structlocal", "local"), " item;"),
                    line_xml(32, "  int ", ("ctx_key", "key"), " = 0;"),
                    line_xml(33, "  ctx->", ("ctx_state", "state"), " = 0;"),
                    line_xml(34, "  other.", ("other_x", "x"), " = 0;"),
                    line_xml(35, "  use(", ("bad_size", "size"), ");"),
                ],
            ),
            *[
                ("struct{}.xml".format(name), compound_xml(
                    "struct", "struct" + name, name,
                    "<sectiondef>{}</sectiondef>".format("".join(
                        member_xml("variable", member_id, member_id.split("_")[1], (source, line), (source, line)) for member_id in members)),
                    (source, line), (source, line, line)))
                for name, line, members in (
                    ("event", 50, ()), ("local", 51, ()), ("ctx", 52, ("ctx_key", "ctx_state")),
                    ("other", 53, ("other_x",)), ("bad", 54, ("bad_size",)))
            ]
        )
        self.assertEqual(
            set(self.edges),
            {
                ("callback", "structevent"),
                ("table", "size"),
                ("single", "limit"),
                ("f", "structlocal"),
                ("f", "structctx"),
                ("f", "structother"),
            },
        )

    # --- 補正 ---

    def test_misdirected_references_are_corrected(self):
        one, two, three = "libsrc/one.c", "libsrc/two.c", "libsrc/three.c"
        self.generate(
            file_xml(one,
                     member_xml("define", "ns_one", "NS", (one, 1), (one, 1)),
                     member_xml("function", "f_one", "f_one", (one, 5), (one, 5, 6), inner=references_xml(("ns_one", "NS")))),
            file_xml(two,
                     member_xml("define", "ns_two", "NS", (two, 1), (two, 1)),
                     member_xml("function", "f_two", "f_two", (two, 5), (two, 5, 6), inner=references_xml(("ns_one", "NS")))),
            file_xml(three,
                     member_xml("function", "f_three", "f_three", (three, 5), (three, 5, 9), inner=references_xml(("ns_one", "NS"))),
                     member_xml("function", "f_tag", "f_tag", (three, 15), (three, 15, 16)),
                     lines=[line_xml(6, "  int ", ("structtoken", "token"), ";"),
                            line_xml(15, "void f_tag(struct ", ("structnode", "node"), " *n)")]),
            file_xml("libsrc/user.c",
                     member_xml("function", "f_include", "f_include", ("libsrc/user.c", 5), ("libsrc/user.c", 5, 6),
                                inner=references_xml(("ns_one", "NS"))),
                     includes=["libsrc_2one_8c"]),
            ("structtoken.xml", compound_xml("struct", "structtoken", "token", "", (one, 20), (one, 20, 21))),
            ("structnode.xml", compound_xml("struct", "structnode", "node", "", (one, 30), (one, 30, 31))),
        )
        self.assertEqual(
            set(self.edges),
            {("f_one", "ns_one"), ("f_two", "ns_two"), ("f_tag", "structnode"), ("f_include", "ns_one")},
        )
        self.assertEqual(self.by_id["ns_one"]["userCount"], 2)
        self.assertEqual(self.by_id["ns_two"]["userCount"], 1)
        self.assertIn("Info: cross-file-reference remapped: macro NS (libsrc/one.c:1), 1 references", self.stderr)
        self.assertIn("Info: cross-file-reference removed: macro NS (libsrc/one.c:1), 1 references", self.stderr)
        self.assertIn("Info: cross-file-reference removed: type token (libsrc/one.c:20), 1 references", self.stderr)
        self.assertNotIn("Warning:", self.stderr)

    # --- マクロの補い ---

    def test_macro_edges(self):
        source = "libsrc/a.c"

        def macro(member_id, line, *targets):
            return member_xml("define", member_id, member_id.upper(), (source, line), (source, line),
                              inner="<initializer>{}</initializer>".format("".join(ref_xml(t, t) for t in targets)))

        self.generate(
            file_xml(
                source,
                macro("outer", 1, "inner", "mode"),
                macro("inner", 2, "target"),
                macro("size", 3),
                member_xml("enum", "mode", "mode", (source, 4), (source, 4, 5)),
                member_xml("function", "target", "target", (source, 10), (source, 10, 11), static="yes"),
                member_xml("function", "relayed", "relayed", (source, 20), (source, 20, 21), inner=references_xml(("outer", "OUTER"), ("size", "SIZE"))),
                member_xml("function", "both", "both", (source, 30), (source, 30, 31), inner=references_xml(("inner", "INNER"), ("target", "target"))),
            )
        )
        self.assertEqual(
            self.edges,
            {
                ("outer", "inner"): "define",
                ("outer", "mode"): "define",
                ("inner", "target"): "call",
                ("relayed", "outer"): "use",
                ("relayed", "size"): "use",
                ("both", "inner"): "use",
                ("both", "target"): "call",
            },
        )
        self.assertEqual(
            {pair: (edge["relation"], edge["via"], edge["callKind"]) for pair, edge in self.macro_edges.items()},
            {
                ("relayed", "target"): ("call", ["inner", "outer"], "same-file"),
                ("relayed", "mode"): ("use", ["outer"], ""),
            },
        )
        self.assertEqual({element_id for element_id, row in self.by_id.items() if row["isMacroRelay"]}, {"outer", "inner"})
        self.assertEqual(self.by_id["relayed"]["callClass"], "file-local")
        self.assertEqual(self.by_id["target"]["callerCount"], 2)
        with (self.output_dir / "dependency-edges.csv").open(encoding="utf-8", newline="") as f:
            rows = {(row["fromId"], row["toId"]): row for row in csv.DictReader(f)}
        self.assertEqual(len(rows), 9)
        self.assertEqual(rows[("relayed", "target")]["viaMacro"], "INNER;OUTER")
        self.assertEqual(rows[("relayed", "target")]["relation"], "call")
        self.assertEqual(rows[("both", "target")]["viaMacro"], "")

    # --- 計算 ---

    def test_levels_and_impact_counts(self):
        """設計書の「計算の例」と同じソースを、Doxygen が出力する XML の形にしたもの。"""
        api, internal, source = "include/demo/api.h", "include_internal/demo/internal.h", "libsrc/demo/open.c"

        def handle_param():
            return "<param><type>{} *</type></param>".format(ref_xml("structdemo__handle", "demo_handle"))

        reset_refs = references_xml(("clamp", "clamp"), ("values", "values"))
        open_refs = references_xml(("reset_decl", "demo_internal_reset"))
        self.generate(
            file_xml(api,
                     member_xml("define", "max", "DEMO_MAX", (api, 2), (api, 2), inner="<initializer>10</initializer>"),
                     member_xml("typedef", "handle_typedef", "demo_handle", (api, 3), (api, 3),
                                inner="<type>struct demo_handle</type><argsstring></argsstring>"),
                     member_xml("function", "open_decl", "demo_open", (api, 5), (source, 15, 18), (api, 5), handle_param() + open_refs)),
            file_xml(internal,
                     member_xml("function", "reset_decl", "demo_internal_reset", (internal, 9), (source, 9, 13), (internal, 9),
                                handle_param() + reset_refs),
                     lines=[line_xml(4, "struct ", ("structdemo__handle", "demo_handle")),
                            line_xml(6, "    int values[", ("max", "DEMO_MAX"), "];")]),
            file_xml(source,
                     member_xml("function", "clamp", "clamp", (source, 4), (source, 4, 7), static="yes", inner=references_xml(("max", "DEMO_MAX"))),
                     member_xml("function", "reset_def", "demo_internal_reset", (source, 9), (source, 9, 13), inner=handle_param() + reset_refs),
                     member_xml("function", "open_def", "demo_open", (source, 15), (source, 15, 18), inner=handle_param() + open_refs),
                     member_xml("function", "unused", "unused_helper", (source, 20), (source, 20, 23), static="yes")),
            ("structdemo__handle.xml", compound_xml("struct", "structdemo__handle", "demo_handle", "<sectiondef>{}</sectiondef>".format(
                member_xml("variable", "values", "values", (internal, 6), (internal, 6), inner="<type>int</type><argsstring>[DEMO_MAX]</argsstring>")),
                (internal, 4), (internal, 5, 7))),
        )
        self.assertEqual(
            {
                row["name"]: (row["scope"], row["dependencyCount"], row["depth"], row["level"], row["userCount"],
                              row["transitiveUserCount"], row["affectedFileCount"])
                for row in self.by_id.values()
            },
            {
                "unused_helper": ("file", 0, 0, 0, 0, 0, 0),
                "clamp": ("file", 1, 1, 1, 1, 2, 1),
                "demo_internal_reset": ("app", 2, 2, 2002, 1, 1, 1),
                "DEMO_MAX": ("public", 0, 0, 3000, 2, 4, 2),
                "demo_handle": ("public", 1, 1, 3001, 2, 2, 1),
                "demo_open": ("public", 2, 3, 3003, 0, 0, 0),
            },
        )

    def test_type_cycle_and_depth_beyond_cycle(self):
        header, source = "include_internal/a.h", "libsrc/a.c"

        def struct(name, line, *targets):
            members = "".join(
                member_xml("variable", "{}_{}".format(name, target), target, (header, line), (header, line),
                           inner="<type>struct {} *</type>".format(ref_xml("struct" + target, target))) for target in targets)
            return "struct{}.xml".format(name), compound_xml(
                "struct", "struct" + name, name, "<sectiondef>{}</sectiondef>".format(members), (header, line), (header, line, line))

        self.generate(
            struct("leaf", 1), struct("a", 2, "b", "leaf"), struct("b", 3, "c"), struct("c", 4, "a", "c"),
            file_xml(header),
            file_xml(source, member_xml("function", "f", "f", (source, 1), (source, 1, 2),
                                        inner="<param><type>{} *</type></param>".format(ref_xml("structa", "a")))),
        )
        for name in ("structa", "structb", "structc"):
            self.assertEqual((self.by_id[name]["level"], self.by_id[name]["depth"], self.by_id[name]["cycleSize"]), (9003, 1, 3))
        # 循環を使う要素の深さは、循環の組の深さに 1 を加えた値になる。
        self.assertEqual((self.by_id["f"]["depth"], self.by_id["f"]["level"]), (2, 2002))
        self.assertEqual(self.data["cycles"], [{"id": "cycle-1", "size": 3, "elements": ["structa", "structb", "structc"]}])
        self.assertEqual(self.by_id["structleaf"]["transitiveUserCount"], 4)
        self.assertEqual(self.by_id["structa"]["transitiveUserCount"], 3)
        self.assertEqual(self.by_id["f"]["callClass"], "leaf-global")

    # --- グループ ---

    def test_groups(self):
        header, source = "include/a.h", "libsrc/a.c"

        def group(group_id, name, title, members="", children=(), types=()):
            inner = "<title>{}</title>".format(title)
            inner += "".join('<innerclass refid="{}">x</innerclass>'.format(target) for target in types)
            inner += "".join('<innergroup refid="{}">x</innergroup>'.format(target) for target in children)
            inner += "<sectiondef>{}</sectiondef>".format(members)
            inner += "<briefdescription><para>{}の説明</para></briefdescription>".format(title)
            return group_id + ".xml", compound_xml("group", group_id, name, inner)

        self.generate(
            group("group__TOP", "TOP", "最上位", children=["group__SUB", "group__EMPTY"]),
            group("group__SUB", "SUB", "子", member_xml("function", "group__SUB_1f", "f", (header, 1), (source, 1, 2), (header, 1))
                  + member_xml("define", "shared", "SHARED", (header, 2), (header, 2)), types=["structs"]),
            group("group__EMPTY", "EMPTY", "空"),
            group("group__OTHER", "OTHER", "別", member_xml("define", "shared", "SHARED", (header, 2), (header, 2))),
            file_xml(header),
            file_xml(source, member_xml("function", "f_def", "f", (source, 1), (source, 1, 2)),
                     member_xml("function", "plain", "plain", (source, 5), (source, 5, 6), static="yes")),
            ("structs.xml", compound_xml("struct", "structs", "s", "", (header, 5), (header, 5, 6))),
        )
        self.assertEqual(
            {row["name"]: (row["groupId"], row["groupTitle"]) for row in self.by_id.values()},
            {
                "f": ("group__SUB", "子"),
                "s": ("group__SUB", "子"),
                "SHARED": ("group__OTHER", "別"),
                "plain": ("", ""),
            },
        )
        self.assertIn("Warning: element-in-multiple-groups: macro SHARED (include/a.h:2) belongs to OTHER, SUB. Using OTHER.", self.stderr)
        groups = {row["id"]: row for row in self.data["groups"]}
        self.assertEqual({key: row["parents"] for key, row in groups.items()},
                         {"group__TOP": [], "group__SUB": ["group__TOP"], "group__EMPTY": ["group__TOP"], "group__OTHER": []})
        self.assertEqual(groups["group__SUB"]["kinds"], {"function": 1, "type": 1})
        self.assertEqual(groups["group__SUB"]["fileCount"], 2)
        self.assertEqual(groups["group__TOP"]["elementCount"], 0)
        self.assertEqual(groups["group__SUB"]["brief"], "子の説明")
        with (self.output_dir / "dependency-groups.csv").open(encoding="utf-8", newline="") as f:
            rows = {row["id"]: row for row in csv.DictReader(f)}
        self.assertEqual((rows["group__SUB"]["parentId"], rows["group__SUB"]["parentTitle"]), ("group__TOP", "最上位"))
        self.assertEqual(rows["group__SUB"]["kinds"], '{"function":1,"type":1}')

    # --- 出力 ---

    def test_csv_columns_and_obsolete_files(self):
        source = "libsrc/a.c"
        document = file_xml(
            source,
            member_xml("function", "f", "f", (source, 10), (source, 10, 12), inner=references_xml(("m", "M"), ("g", "g"))
                       + "<briefdescription><para>要約, \"引用\"</para></briefdescription>"),
            member_xml("function", "g", "g", (source, 20), (source, 20, 21), static="yes"),
            member_xml("define", "m", "M", (source, 1), (source, 1)),
        )
        self.generate(document)
        for name in ("dependency-functions.csv", "dependency-functions-utf8-bom.csv"):
            (self.output_dir / name).write_text("old", encoding="utf-8")
        xml_dir = self.output_dir.parent / "xml"
        generate_dependency_report.generate_report(xml_dir, self.output_dir, "sample")
        self.assertEqual([path.name for path in self.output_dir.glob("dependency-functions*")], [])

        def read(name):
            with (self.output_dir / name).open(encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                return reader.fieldnames, list(reader)

        fields, rows = read("dependency-elements.csv")
        self.assertEqual(
            ",".join(fields),
            "kind,typeKind,name,qualifiedName,otherNames,scope,level,depth,cycleId,cycleSize,isStatic,isMacroRelay,"
            "area,file,line,declaredIn,groupId,groupTitle,dependencyCount,userCount,transitiveUserCount,"
            "affectedFileCount,callClass,callKind,calleeCount,callerCount,crossFileCalleeCount,id,htmlUrl,"
            "sourceUrl,gitUrl,brief",
        )
        # level、ファイル、名前の順に並べる。
        self.assertEqual([row["name"] for row in rows], ["M", "g", "f"])
        by_name = {row["name"]: row for row in rows}
        self.assertEqual((by_name["g"]["isStatic"], by_name["f"]["isStatic"], by_name["M"]["isMacroRelay"]), ("true", "false", "false"))
        self.assertEqual((by_name["f"]["calleeCount"], by_name["M"]["calleeCount"], by_name["M"]["callClass"]), ("1", "", ""))
        self.assertEqual(by_name["f"]["brief"], '要約, "引用"')
        fields, rows = read("dependency-edges.csv")
        self.assertEqual(",".join(fields), "fromKind,fromName,fromFile,toKind,toName,toFile,relation,viaMacro,callKind,fromId,toId")
        self.assertEqual([(row["fromName"], row["toName"], row["relation"], row["callKind"]) for row in rows],
                         [("f", "g", "call", "same-file"), ("f", "M", "use", "")])
        fields, _ = read("dependency-groups.csv")
        self.assertEqual(",".join(fields), "name,title,parentId,parentTitle,elementCount,kinds,scopes,fileCount,id,htmlUrl,brief")
        fields, rows = read("dependency-files.csv")
        self.assertEqual(
            ",".join(fields),
            "path,area,elementCount,kinds,scopes,staticCount,dependencyCount,levels,callClasses,brief,htmlUrl,sourceUrl,gitUrl",
        )
        self.assertEqual(
            (rows[0]["path"], rows[0]["elementCount"], rows[0]["kinds"], rows[0]["scopes"], rows[0]["staticCount"], rows[0]["dependencyCount"]),
            (source, "3", '{"function":2,"macro":1}', '{"app":1,"file":2}', "1", "2"),
        )

    def test_screen_script_has_no_unused_functions(self):
        """画面のスクリプトに、定義だけで使われていない関数がない。"""
        self.generate(file_xml("src/a.c", member_xml("function", "a", "a", ("src/a.c", 1), ("src/a.c", 1, 2))))
        index_html = (self.output_dir / "index.html").read_text(encoding="utf-8")
        script = "\n".join(re.findall(r"<script>(.*?)</script>", index_html, re.DOTALL))
        # コメントに名前が残っているだけの関数も見つけるため、コメントの行を除く。
        script = re.sub(r"^\s*//.*$", "", script, flags=re.MULTILINE)
        names = re.findall(r"\bfunction\s+(\w+)\s*\(", script)
        self.assertGreater(len(names), 200)
        self.assertEqual([name for name in names if len(re.findall(r"\b{}\b".format(name), script)) == 1], [])

    def test_output_does_not_depend_on_hash_seed(self):
        """集合の順序に左右されず、同じ XML から同じデータを作る。"""
        source = "libsrc/a.c"
        names = ["f{:02d}".format(index) for index in range(12)]
        documents = [file_xml(source, *[
            member_xml("function", name, name, (source, 10 * index + 1), (source, 10 * index + 1, 10 * index + 5),
                       inner=references_xml(*[(target, target) for target in names if target != name][:5]))
            for index, name in enumerate(names)
        ])]
        self.generate(*documents)
        xml_dir = self.output_dir.parent / "xml"
        outputs = set()
        for seed in ("0", "1", "2"):
            out = self.output_dir.parent / ("out" + seed)
            subprocess.run([sys.executable, str(SCRIPT_PATH), str(xml_dir), str(out), "sample"], check=True,
                           capture_output=True, env={**os.environ, "PYTHONHASHSEED": seed})
            data = json.loads((out / "dependency-data.json").read_text(encoding="utf-8"))
            del data["meta"]
            outputs.add(json.dumps(data))
        self.assertEqual(len(outputs), 1)


class IsDefinitionReferenceLineTest(unittest.TestCase):
    """programlisting の 1 行が関数定義の開始行かどうかの判定を検証する。"""

    def _judge(self, line, name="cplat_foo"):
        return generate_dependency_report.is_definition_reference_line(line, name)

    def test_definition_lines_are_detected(self):
        # Arrange
        lines = [
            "int cplat_foo(int a)",
            "static void cplat_foo(void)",
            "const char *cplat_foo(void)",
            "static char * cplat_foo(void)",
            "CPLAT_EXPORT int CPLAT_API cplat_foo(",
            "int cplat_foo(cplat_pinned_prompt *screen,",
            "static SQLITE_NOINLINE int cplat_foo(int a){",
        ]

        # Pre-Assert
        # (なし)

        # Act
        results = [self._judge(line) for line in lines]

        # Assert
        # [確認_定義行] 型名と修飾子だけを前置きに持つ行は、すべて定義行と判定されること。
        for line, result in zip(lines, results):
            self.assertTrue(result, msg=line)

    def test_multiline_call_continuation_is_rejected(self):
        # Arrange
        # [状態] 複数行にまたがる呼び出しの継続行は、行内に ";" を持たないものとする。
        lines = [
            "(void)cplat_foo(session->screen, CPLAT_POSITION_TOP,",
            "(int)cplat_foo(a,",
            "rc = cplat_foo(a,",
            "cfg.cplat_foo(a,",
            "p->cplat_foo(a,",
            "bar(baz, cplat_foo(a,",
            "ok = ok && cplat_foo(a,",
            "return cplat_foo(a,",
            "if (cplat_foo(a,",
            "} else if (cplat_foo(a,",
            "case FOO: cplat_foo(a,",
        ]

        # Pre-Assert
        # (なし)

        # Act
        results = [self._judge(line) for line in lines]

        # Assert
        # [確認_呼び出し行] 呼び出しの前置きを持つ行は、いずれも定義行と判定されないこと。
        for line, result in zip(lines, results):
            self.assertFalse(result, msg=line)

    def test_lines_without_prefix_or_with_semicolon_are_rejected(self):
        # Arrange
        lines = [
            "cplat_foo(a,",
            "int cplat_foo(int a);",
            "",
        ]

        # Pre-Assert
        # (なし)

        # Act
        results = [self._judge(line) for line in lines]

        # Assert
        # [確認_対象外] 前置きのない行、宣言行、空行は、定義行と判定されないこと。
        for line, result in zip(lines, results):
            self.assertFalse(result, msg=repr(line))


PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_interaction_probe.js"
LARGE_LAYOUT_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_large_layout_probe.js"
INTERRUPT_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_interrupt_probe.js"
ARROW_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_arrow_probe.js"
SVG_MATCH_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_svg_match_probe.js"
SCOPE_LAYOUT_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_scope_layout_probe.js"
RESELECT_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_reselect_probe.js"
FILE_RECLICK_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_file_reclick_probe.js"
SEED_FN_CLICK_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_seed_fn_click_probe.js"
URL_STATE_PROBE_SCRIPT = Path(__file__).resolve().parent / "url_state_probe.js"
FILE_TO_FN_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_file_to_fn_probe.js"
OVERVIEW_DEPTH_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_depth_probe.js"
OVERVIEW_CONTEXT_MENU_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_context_menu_probe.js"
PAGE_LINK_PROBE_SCRIPT = Path(__file__).resolve().parent / "page_link_probe.js"
DETAIL_COPY_PROBE_SCRIPT = Path(__file__).resolve().parent / "detail_copy_probe.js"
KINDS_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_kinds_probe.js"
GROUPS_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_groups_probe.js"
LEGEND_PROBE_SCRIPT = Path(__file__).resolve().parent / "legend_probe.js"
ELEMENT_DETAIL_PROBE_SCRIPT = Path(__file__).resolve().parent / "element_detail_probe.js"
WHEEL_PROBE_SCRIPT = Path(__file__).resolve().parent / "overview_wheel_probe.js"
RESOLVE_PUPPETEER_SCRIPT = Path(__file__).resolve().parent / "resolve-puppeteer.js"


def _node_binary():
    return shutil.which("node")


def _puppeteer_available():
    if os.environ.get("DOXYFW_TEST_PUPPETEER") == "0":
        return False
    if os.environ.get("DOXYFW_TEST_PUPPETEER"):
        return True
    node = _node_binary()
    if not node:
        return False
    result = subprocess.run(
        [
            node,
            "-e",
            "const p = require(process.argv[1]).resolvePuppeteer();"
            "p.launch({args: ['--no-sandbox']}).then(b => { b.close(); process.exit(0); }).catch(() => process.exit(1));",
            str(RESOLVE_PUPPETEER_SCRIPT),
        ],
        cwd=str(RESOLVE_PUPPETEER_SCRIPT.parent),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def _style_number(style, key):
    return float(style[key])


def _color_channels(value):
    """#rrggbb か rgb(r, g, b) の色を、0 から 255 の 3 つの値にする。"""
    text_value = str(value).strip()
    if text_value.startswith("#") and len(text_value) == 7:
        return tuple(int(text_value[index:index + 2], 16) for index in (1, 3, 5))
    match = re.match(r"rgba?\((\d+),\s*(\d+),\s*(\d+)", text_value)
    if not match:
        raise AssertionError("色を解析できません: {}".format(value))
    return tuple(int(channel) for channel in match.groups())


def _style_color_luminance(value):
    red, green, blue = _color_channels(value)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast_ratio(first, second):
    """2 つの色のコントラスト比 (1 から 21)。色は、文字列か、0 から 255 の 3 つの値で渡す。"""
    # see: https://www.w3.org/TR/WCAG21/#dfn-contrast-ratio
    def luminance(color):
        channels = [channel / 255 for channel in (_color_channels(color) if isinstance(color, str) else color)]
        values = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
        return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2]

    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _edge_count_contrast(style, graph_background):
    """箱の間の線の件数の文字と、その地の色のコントラスト比。

    地は半透明で、後ろの線かマップの背景が透ける。比が小さい方を返す。
    """
    opacity = float(style["text-background-opacity"])
    label_background = _color_channels(style["text-background-color"])
    return min(
        _contrast_ratio(style["color"], tuple(
            front * opacity + back * (1 - opacity)
            for front, back in zip(label_background, _color_channels(behind))
        ))
        for behind in (style["line-color"], graph_background)
    )


# 最初の表示条件 (関数だけ、すべての範囲、ファイルの箱) の URL の項目と、選択の署名に付く値。
DEFAULT_VIEW_HASH = "box=file&kinds=function&scopes=public,app,module,file"
DEFAULT_VIEW_SIGNATURE = "file|function|public,app,module,file"


def _signature(element="", file="", group="", edge="", view=DEFAULT_VIEW_SIGNATURE):
    """全体マップが反映している選択と表示条件の署名 (overviewSelectionSignature と同じ形)。"""
    return json.dumps([element, file, group, edge, view], ensure_ascii=False, separators=(",", ":"))


# file_a -> file_b への呼び出しがあり、file_c はどこともつながらない 3 ファイル構成。
# ファイル選択時に file_b は興味対象 (非ミュート)、file_c は興味対象外 (ミュート) になる。
OVERVIEW_FIXTURE = {
    "file_a.xml": """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__a_8c" kind="file">
    <compoundname>file_a.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="a_helper" static="no">
        <name>a_helper</name>
        <location file="src/file_a.c" line="10" bodyfile="src/file_a.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="a_util" static="yes">
        <name>a_util</name>
        <location file="src/file_a.c" line="18" bodyfile="src/file_a.c" bodystart="18"/>
      </memberdef>
      <memberdef kind="function" id="a_h1" static="yes">
        <name>a_h1</name>
        <location file="src/file_a.c" line="40" bodyfile="src/file_a.c" bodystart="40"/>
      </memberdef>
      <memberdef kind="function" id="a_h2" static="yes">
        <name>a_h2</name>
        <location file="src/file_a.c" line="48" bodyfile="src/file_a.c" bodystart="48"/>
      </memberdef>
      <memberdef kind="function" id="a_h3" static="yes">
        <name>a_h3</name>
        <location file="src/file_a.c" line="56" bodyfile="src/file_a.c" bodystart="56"/>
      </memberdef>
      <memberdef kind="function" id="a_h4" static="yes">
        <name>a_h4</name>
        <location file="src/file_a.c" line="64" bodyfile="src/file_a.c" bodystart="64"/>
      </memberdef>
      <memberdef kind="function" id="a_h5" static="yes">
        <name>a_h5</name>
        <location file="src/file_a.c" line="72" bodyfile="src/file_a.c" bodystart="72"/>
      </memberdef>
      <memberdef kind="function" id="a_main" static="no">
        <name>a_main</name>
        <references refid="a_helper" compoundref="file__a_8c">a_helper</references>
        <references refid="a_util" compoundref="file__a_8c">a_util</references>
        <references refid="a_h1" compoundref="file__a_8c">a_h1</references>
        <references refid="a_h2" compoundref="file__a_8c">a_h2</references>
        <references refid="a_h3" compoundref="file__a_8c">a_h3</references>
        <references refid="a_h4" compoundref="file__a_8c">a_h4</references>
        <references refid="a_h5" compoundref="file__a_8c">a_h5</references>
        <references refid="b_entry" compoundref="file__b_8c">b_entry</references>
        <location file="src/file_a.c" line="30" bodyfile="src/file_a.c" bodystart="30"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
    "file_b.xml": """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__b_8c" kind="file">
    <compoundname>file_b.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="b_leaf" static="yes">
        <name>b_leaf</name>
        <location file="src/file_b.c" line="10" bodyfile="src/file_b.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="b_entry" static="no">
        <name>b_entry</name>
        <references refid="b_leaf" compoundref="file__b_8c">b_leaf</references>
        <references refid="a_helper" compoundref="file__a_8c">a_helper</references>
        <location file="src/file_b.c" line="20" bodyfile="src/file_b.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
    "file_c.xml": """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__c_8c" kind="file">
    <compoundname>file_c.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="c_alone" static="no">
        <name>c_alone</name>
        <location file="src/file_c.c" line="10" bodyfile="src/file_c.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
    "file_f.xml": """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__f_8c" kind="file">
    <compoundname>file_f.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="f_other" static="no">
        <name>f_other</name>
        <location file="generated/file_f.c" line="10" bodyfile="generated/file_f.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
    "file_g.xml": """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__g_8c" kind="file">
    <compoundname>file_g.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="g_lib" static="no">
        <name>g_lib</name>
        <location file="libsrc/file_g.c" line="10" bodyfile="libsrc/file_g.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
    # file_d と file_e はファイルをまたぐ循環参照 (d_cyc <-> e_cyc)。循環関数の選択時に
    # 限り、循環相手の所属ファイルが非表示でも復活させる例外条件の検証に使う。
    "file_d.xml": """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__d_8c" kind="file">
    <compoundname>file_d.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="d_cyc" static="no">
        <name>d_cyc</name>
        <references refid="e_cyc" compoundref="file__e_8c">e_cyc</references>
        <location file="src/file_d.c" line="10" bodyfile="src/file_d.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
    "file_e.xml": """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="file__e_8c" kind="file">
    <compoundname>file_e.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="e_cyc" static="no">
        <name>e_cyc</name>
        <references refid="d_cyc" compoundref="file__d_8c">d_cyc</references>
        <location file="src/file_e.c" line="10" bodyfile="src/file_e.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
}


@unittest.skipUnless(_node_binary(), "node が見つからないため Puppeteer テストをスキップ")
@unittest.skipUnless(_puppeteer_available(), "puppeteer が見つからないため Puppeteer テストをスキップ")
class OverviewInteractionTest(unittest.TestCase):
    """全体マップのクリック反映を Puppeteer で検証する (3 フェーズ モデル)。"""

    def _generate_report(self, temp_dir):
        xml_dir = temp_dir / "xml"
        output_dir = temp_dir / "report"
        xml_dir.mkdir()
        output_dir.mkdir()
        for name, content in OVERVIEW_FIXTURE.items():
            write_xml(xml_dir, name, content)
        generate_dependency_report.generate_report(xml_dir, output_dir, "test")
        return output_dir / "index.html"

    def _generate_large_layout_report(self, temp_dir, cross_single_callees=False):
        # cross_single_callees=True のとき、f_01 以降の各関数が other_1.c / other_2.c の
        # 関数 (各ファイル 1 個 = 単一子) を呼ぶ。ファイル選択から関数選択へ縮小する遷移で、
        # 他ファイルへの新規追加が単一子のみになる状況を作るためのオプション。
        xml_dir = temp_dir / "xml"
        output_dir = temp_dir / "report"
        xml_dir.mkdir()
        output_dir.mkdir()

        members = []
        for index in range(60):
            fn_id = "f_{:02d}".format(index)
            references = ""
            if index == 0:
                references = "".join(
                    '        <references refid="f_{0:02d}" compoundref="big__file_8c">func_{0:02d}</references>\n'.format(i)
                    for i in range(1, 60)
                )
            elif cross_single_callees:
                references = (
                    '        <references refid="o_1" compoundref="other__1_8c">other_1</references>\n'
                    '        <references refid="o_2" compoundref="other__2_8c">other_2</references>\n'
                )
            members.append(
                """      <memberdef kind="function" id="{id}" static="yes">
        <name>func_{index:02d}</name>
{references}        <location file="src/big_file.c" line="{line}" bodyfile="src/big_file.c" bodystart="{line}"/>
      </memberdef>
""".format(id=fn_id, index=index, references=references, line=index + 10)
            )
        write_xml(
            xml_dir,
            "big_file.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="big__file_8c" kind="file">
    <compoundname>big_file.c</compoundname>
    <sectiondef>
{members}    </sectiondef>
  </compounddef>
</doxygen>
""".format(members="".join(members)),
        )
        for index in range(1, 5):
            write_xml(
                xml_dir,
                "other_{}.xml".format(index),
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="other__{index}_8c" kind="file">
    <compoundname>other_{index}.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="o_{index}" static="no">
        <name>other_{index}</name>
        <location file="src/other_{index}.c" line="10" bodyfile="src/other_{index}.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""".format(index=index),
            )
        generate_dependency_report.generate_report(xml_dir, output_dir, "large-layout")
        return output_dir / "index.html"

    def _generate_scope_layout_report(self, temp_dir, collapsed_count=30, hub_functions=12):
        # Phase B の部分コレクション化を検証するためのフィクスチャ。
        # 崩壊 (関数 1 つ) ファイルを多数 + 関数を複数持つ対象ファイル (hub.c) 1 つ。
        # 対象ファイルを選択したとき、cola へ投入されるのは hub.c とその関数だけで、
        # 崩壊ファイル群は含まれないことを検証する。
        xml_dir = temp_dir / "xml"
        output_dir = temp_dir / "report"
        xml_dir.mkdir()
        output_dir.mkdir()

        members = []
        for index in range(hub_functions):
            members.append(
                """      <memberdef kind="function" id="h_{index:02d}" static="yes">
        <name>hub_{index:02d}</name>
        <location file="src/hub.c" line="{line}" bodyfile="src/hub.c" bodystart="{line}"/>
      </memberdef>
""".format(index=index, line=index + 10)
            )
        write_xml(
            xml_dir,
            "hub.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="hub_8c" kind="file">
    <compoundname>hub.c</compoundname>
    <sectiondef>
{members}    </sectiondef>
  </compounddef>
</doxygen>
""".format(members="".join(members)),
        )
        for index in range(collapsed_count):
            write_xml(
                xml_dir,
                "leaf_{}.xml".format(index),
                """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="leaf__{index}_8c" kind="file">
    <compoundname>leaf_{index}.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="l_{index}" static="yes">
        <name>leaf_{index}</name>
        <location file="src/leaf_{index}.c" line="10" bodyfile="src/leaf_{index}.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""".format(index=index),
            )
        generate_dependency_report.generate_report(xml_dir, output_dir, "scope-layout")
        return output_dir / "index.html"

    def _run_probe(self, index_html):
        result = subprocess.run(
            [_node_binary(), str(PROBE_SCRIPT), str(index_html)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def _run_large_layout_probe(self, index_html):
        result = subprocess.run(
            [_node_binary(), str(LARGE_LAYOUT_PROBE_SCRIPT), str(index_html), "src/big_file.c"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="large layout probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def _run_scope_layout_probe(self, index_html, file_path="src/hub.c", samples=5):
        result = subprocess.run(
            [_node_binary(), str(SCOPE_LAYOUT_PROBE_SCRIPT), str(index_html), file_path, str(samples)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=180,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="scope layout probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def _run_reselect_probe(self, index_html, file_path="src/big_file.c", function_id="f_01"):
        result = subprocess.run(
            [_node_binary(), str(RESELECT_PROBE_SCRIPT), str(index_html), file_path, function_id],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="reselect probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def _run_file_reclick_probe(self, index_html, file_path="src/big_file.c"):
        result = subprocess.run(
            [_node_binary(), str(FILE_RECLICK_PROBE_SCRIPT), str(index_html), file_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=180,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="file reclick probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def _run_seed_fn_click_probe(
        self, index_html, file_path="src/big_file.c",
        delay_modes="seed-0+h200,seed-200+h200", function_id="f_01"
    ):
        result = subprocess.run(
            [
                _node_binary(), str(SEED_FN_CLICK_PROBE_SCRIPT), str(index_html),
                file_path, delay_modes, function_id
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=180,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="seed fn click probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def _run_url_state_probe(self, index_html, function_id="f_05", file_path="src/other_1.c"):
        result = subprocess.run(
            [_node_binary(), str(URL_STATE_PROBE_SCRIPT), str(index_html), function_id, file_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="url state probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def _generate_depth_report(self, temp_dir, page_template=""):
        # 使用元と使用先の表示深さ設定の検証用フィクスチャ。
        # chain.c: c_0 -> c_1 -> c_2 -> c_3 -> c_4 の呼び出し連鎖 (c_2 は cycle.c の x_1 も呼ぶ)。
        # cycle.c: x_1 <-> x_2 の相互呼び出し (循環グループ)。
        # c_0 -> c_3 は「ルート外」エッジ (両端は表示されうるが、選択の展開経路には含まれない)。
        # camel.c: 孤立したキャメル ケース関数 myCamelFn (page リンクの小文字アンカー検証用。
        # どの関数からも参照されないため、深さ設定テストの表示集合には影響しない)。
        xml_dir = temp_dir / "xml"
        output_dir = temp_dir / "report"
        xml_dir.mkdir()
        output_dir.mkdir()

        chain_calls = {0: [("c_1", "chain_8c"), ("c_3", "chain_8c")], 1: [("c_2", "chain_8c")], 2: [("c_3", "chain_8c"), ("x_1", "cycle_8c")], 3: [("c_4", "chain_8c")], 4: []}
        chain_members = []
        for index in range(5):
            refs = "".join(
                '        <references refid="{0}" compoundref="{1}">{0}</references>\n'.format(ref_id, compound)
                for ref_id, compound in chain_calls[index]
            )
            chain_members.append(
                """      <memberdef kind="function" id="c_{index}" static="yes">
        <name>c_{index}</name>
{refs}        <location file="src/chain.c" line="{line}" bodyfile="src/chain.c" bodystart="{line}"/>
      </memberdef>
""".format(index=index, refs=refs, line=index + 10)
            )
        write_xml(
            xml_dir,
            "chain.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="chain_8c" kind="file">
    <compoundname>chain.c</compoundname>
    <sectiondef>
{members}    </sectiondef>
  </compounddef>
</doxygen>
""".format(members="".join(chain_members)),
        )
        write_xml(
            xml_dir,
            "cycle.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="cycle_8c" kind="file">
    <compoundname>cycle.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="x_1" static="no">
        <name>x_1</name>
        <references refid="x_2" compoundref="cycle_8c">x_2</references>
        <location file="src/cycle.c" line="10" bodyfile="src/cycle.c" bodystart="10"/>
      </memberdef>
      <memberdef kind="function" id="x_2" static="yes">
        <name>x_2</name>
        <references refid="x_1" compoundref="cycle_8c">x_1</references>
        <location file="src/cycle.c" line="20" bodyfile="src/cycle.c" bodystart="20"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
        )
        write_xml(
            xml_dir,
            "camel.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<doxygen>
  <compounddef id="camel_8c" kind="file">
    <compoundname>camel.c</compoundname>
    <sectiondef>
      <memberdef kind="function" id="myCamelFn" static="yes">
        <name>myCamelFn</name>
        <location file="src/camel.c" line="10" bodyfile="src/camel.c" bodystart="10"/>
      </memberdef>
    </sectiondef>
  </compounddef>
</doxygen>
""",
        )
        generate_dependency_report.generate_report(
            xml_dir,
            output_dir,
            "depth-test",
            None,
            page_template,
            ["ja", "en"] if page_template else None,
        )
        return output_dir / "index.html"

    def _run_overview_depth_probe(self, index_html):
        result = subprocess.run(
            [_node_binary(), str(OVERVIEW_DEPTH_PROBE_SCRIPT), str(index_html)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="overview depth probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def _run_overview_context_menu_probe(self, index_html):
        result = subprocess.run(
            [_node_binary(), str(OVERVIEW_CONTEXT_MENU_PROBE_SCRIPT), str(index_html)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="overview context menu probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def test_overview_caller_callee_depth_settings(self):
        # 背景右クリック メニューの使用元と使用先の表示深さ設定 (非表示/1 つ先/すべて) を検証する。
        # 選択関数の循環グループ全体は深さ設定に関わらず常に表示され、初期化で設定は
        # 既定 (user=1, dependency=1) に戻る。
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_depth_report(Path(temp_dir_text))
            data = self._run_overview_depth_probe(index_html)

            self.assertEqual(data["pageErrors"], [], msg=str(data))
            # 既定 (1/1): 選択関数 c_2 の 1 段先 (c_1, c_3) + 循環グループ (x_1)。
            self.assertEqual(data["defaultNodes"], ["c_1", "c_2", "c_3", "x_1"], msg=str(data))
            # 使用先 すべて: c_4 と x_1 経由の x_2 も含む推移閉包。
            self.assertEqual(data["dependencyAllNodes"], ["c_1", "c_2", "c_3", "c_4", "x_1", "x_2"], msg=str(data))
            # 使用元 すべて (使用先 all 維持): c_0 も追加される。
            self.assertEqual(data["bothAllNodes"], ["c_0", "c_1", "c_2", "c_3", "c_4", "x_1", "x_2"], msg=str(data))
            # 使用元 非表示: c_0, c_1 が消え、使用先側は維持される。
            self.assertEqual(data["userHiddenNodes"], ["c_2", "c_3", "c_4", "x_1", "x_2"], msg=str(data))
            # 循環メンバー選択、caller/callee がともに非表示でも循環グループ全体は表示される。
            self.assertEqual(data["cycleHiddenNodes"], ["x_1", "x_2"], msg=str(data))
            # メニューのチェック表示が現在値 (0, 0) と一致する。
            self.assertEqual(data["checkedAfterCycle"], {"user": "0", "dependency": "0"}, msg=str(data))
            # 初期化で深さ設定が既定 (1, 1) に戻る。
            self.assertEqual(data["settingsAfterReset"], {"user": "1", "dependency": "1"}, msg=str(data))
            # 展開経路 (2 段以上離れた c_0->c_1 を含む) 上のエッジはすべて強調される。
            route = data["routeEdgesEmphasized"]
            self.assertTrue(route["c0_c1"], msg=str(data))
            self.assertTrue(route["c1_c2"], msg=str(data))
            self.assertTrue(route["c2_c3"], msg=str(data))
            self.assertTrue(route["c3_c4"], msg=str(data))
            self.assertTrue(route["c2_x1"], msg=str(data))
            self.assertTrue(route["x1_x2"], msg=str(data))
            self.assertTrue(route["x2_x1"], msg=str(data))
            # 両端 (c_0, c_3) は表示されるが展開経路に含まれないエッジは強調されない。
            self.assertFalse(data["nonRouteEdgeEmphasized"], msg=str(data))

    def _run_detail_copy_probe(self, index_html, function_id="c_2", file_path="src/chain.c"):
        result = subprocess.run(
            [_node_binary(), str(DETAIL_COPY_PROBE_SCRIPT), str(index_html), function_id, file_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="detail copy probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def _run_page_link_probe(self, with_page_html, without_page_html, livedocs_page_html):
        result = subprocess.run(
            [
                _node_binary(),
                str(PAGE_LINK_PROBE_SCRIPT),
                str(with_page_html),
                str(without_page_html),
                str(livedocs_page_html),
                "c_2",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="page link probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def test_page_link_and_variant_settings(self):
        # 詳細ペインの第 3 リンク「page」(make docs 発行のシングルページ md HTML) と、
        # 設定メニューのページ種別選択 (localStorage 永続化・既定値の言語決定) を検証する。
        template = "../../../{variant}/html/myapp/doxybook2_internal"
        with tempfile.TemporaryDirectory() as with_dir, \
                tempfile.TemporaryDirectory() as without_dir, \
                tempfile.TemporaryDirectory() as livedocs_dir:
            with_page = self._generate_depth_report(Path(with_dir), page_template=template)
            without_page = self._generate_depth_report(Path(without_dir))
            livedocs_page = self._generate_depth_report(Path(livedocs_dir), page_template=template)
            livedocs_data_path = livedocs_page.parent / "dependency-data.js"
            livedocs_data = livedocs_data_path.read_text(encoding="utf-8")
            data_prefix = "window.DoxyfwDependencyData = "
            livedocs_data_object = json.loads(
                livedocs_data.strip()[len(data_prefix):-1]
            )
            livedocs_data_object["livedocsPageUrlTemplate"] = "/myapp/doxybook2_internal"
            generate_dependency_report.write_data_js(livedocs_page.parent, livedocs_data_object)
            data = self._run_page_link_probe(with_page, without_page, livedocs_page)

            self.assertEqual(data["pageErrors"], [], msg=str(data))
            # ja 環境の既定は ja (通常)。href はテンプレート置換 + Files/<パス>.html + 小文字アンカー。
            self.assertEqual(
                data["hrefJa"],
                "../../../ja/html/myapp/doxybook2_internal/Files/src/chain.c.html#c_2",
                msg=str(data),
            )
            # キャメル ケース関数のアンカーは Pandoc auto identifier により小文字化される。
            self.assertEqual(
                data["hrefCamel"],
                "../../../ja/html/myapp/doxybook2_internal/Files/src/camel.c.html#mycamelfn",
                msg=str(data),
            )
            # 設定メニューが表示され、ja-details へ変更すると href が追従し localStorage に保存される。
            self.assertTrue(data["settingsVisible"], msg=str(data))
            self.assertIn("../../../ja-details/html/", data["hrefJaDetails"], msg=str(data))
            self.assertEqual(data["storedVariant"], "ja-details", msg=str(data))
            self.assertEqual(data["checkedVariant"], "ja-details", msg=str(data))
            # 同じページの再読み込みと、閉じた後の別ページで、それぞれ保存値を維持する。
            with self.subTest(operation="reload"):
                self.assertIn("../../../ja-details/html/", data["hrefAfterReload"], msg=str(data))
            with self.subTest(operation="reopen"):
                self.assertIn("../../../ja-details/html/", data["hrefAfterReopen"], msg=str(data))
            # localStorage 未保存の en 環境では既定が en (通常) になる。
            self.assertIn("../../../en/html/", data["hrefEnDefault"], msg=str(data))
            # コピー md にも [Page](...) が含まれる。
            self.assertIn("[Page](", data["copyText"], msg=str(data))
            # pageUrlTemplate なしのレポートでは page リンクと設定ボタンが出ない。
            self.assertIsNone(data["hrefWithoutTemplate"], msg=str(data))
            self.assertFalse(data["settingsVisibleWithout"], msg=str(data))
            # 動的発行は mkdocs の use_directory_urls に合わせて末尾 / を使う。
            self.assertEqual(
                data["hrefLivedocs"],
                "/myapp/doxybook2_internal/Files/src/chain.c/#c_2",
                msg=str(data),
            )
            self.assertFalse(data["settingsVisibleLivedocs"], msg=str(data))
            self.assertIn(
                "/myapp/doxybook2_internal/Files/src/chain.c/#c_2)",
                data["copyTextLivedocs"],
                msg=str(data),
            )

    def test_detail_copy_button(self):
        # 詳細ペイン (要素一覧・ファイル一覧・全体マップ) の「コピー」ボタンで、
        # 表示内容 (プレーン テキスト) と現在のタブ・選択状態を表す URL がコピーされることを
        # 検証する。クリップボードはプローブ側でスタブして捕捉する。
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_depth_report(Path(temp_dir_text))
            data = self._run_detail_copy_probe(index_html)

            self.assertEqual(data["pageErrors"], [], msg=str(data))
            # 非選択状態では 4 ペインともコピー ボタンが非活性。要素を選択すると、グループ一覧を除いて
            # 活性化する (所属ファイルの詳細も表示するため fileDetail も活性。グループには属さない)。
            self.assertEqual(
                data["initialDisabled"],
                {"detail": True, "fileDetail": True, "groupDetail": True, "overviewDetail": True},
                msg=str(data),
            )
            self.assertEqual(
                data["selectedDisabled"],
                {"detail": False, "fileDetail": False, "groupDetail": True, "overviewDetail": False},
                msg=str(data),
            )
            # 要素一覧: Markdown 形式の本文 + #tab=elements&...&el=... の URL (末尾改行付き)。
            fn_copy = data["functionCopy"]
            self.assertTrue(fn_copy["clicked"], msg=str(fn_copy))
            # brief がない場合、H1 見出しとリストの間の空行は 1 行。
            self.assertTrue(fn_copy["text"].startswith("# c_2\n\n- "), msg=str(fn_copy))
            # 要素一覧のファイル名のリンクは、ファイル タブを開く md リンクになる。
            self.assertIn("- ファイル: [src/chain.c](", fn_copy["text"], msg=str(fn_copy))
            self.assertIn("#tab=files&file=src%2Fchain.c)", fn_copy["text"], msg=str(fn_copy))
            # 見出し行の後には 1 行の空行が入り、要素のリンクは要素一覧を開く md リンクになる。
            self.assertIn("\n## 使用元 (呼び出し)\n\n- [c_1](", fn_copy["text"], msg=str(fn_copy))
            self.assertIn("#tab=elements&el=c_1) src/chain.c", fn_copy["text"], msg=str(fn_copy))
            # リンク欄は Markdown リンク表現になる。
            self.assertIn("- リンク: [Doxygen](", fn_copy["text"], msg=str(fn_copy))
            # 末尾は「## 依存関係レポートへのリンク」見出し + 空行 + <URL> + 改行。
            self.assertIn("\n## 依存関係レポートへのリンク\n\n<file://", fn_copy["text"], msg=str(fn_copy))
            self.assertTrue(fn_copy["text"].endswith("#tab=elements&" + DEFAULT_VIEW_HASH + "&el=c_2>\n"), msg=str(fn_copy))
            # ファイル一覧: Markdown 形式の本文 + #tab=files&file=... の URL (末尾改行付き)。
            file_copy = data["fileCopy"]
            self.assertTrue(file_copy["clicked"], msg=str(file_copy))
            self.assertTrue(file_copy["text"].startswith("# chain.c\n\n- "), msg=str(file_copy))
            self.assertIn("- ファイル: src/chain.c", file_copy["text"], msg=str(file_copy))
            # ファイル一覧の要素のリンクは、要素一覧を開く md リンクになる。
            self.assertIn("\n## 関数\n\n- [c_4](", file_copy["text"], msg=str(file_copy))
            self.assertIn("#tab=elements&el=c_4) leaf-static", file_copy["text"], msg=str(file_copy))
            self.assertTrue(
                file_copy["text"].endswith("#tab=files&" + DEFAULT_VIEW_HASH + "&file=src%2Fchain.c>\n"), msg=str(file_copy)
            )
            # 全体マップ: Markdown 形式の本文 + #tab=overview&...&el=... の URL (末尾改行付き)。
            # 全体マップからのコピーでは、どのリンクも全体マップ タブを指す。
            overview_copy = data["overviewCopy"]
            self.assertTrue(overview_copy["clicked"], msg=str(overview_copy))
            self.assertTrue(overview_copy["text"].startswith("# c_2\n\n"), msg=str(overview_copy))
            self.assertIn("#tab=overview&el=c_1) src/chain.c", overview_copy["text"], msg=str(overview_copy))
            self.assertIn("#tab=overview&file=src%2Fchain.c)", overview_copy["text"], msg=str(overview_copy))
            self.assertNotIn("#tab=elements", overview_copy["text"], msg=str(overview_copy))
            self.assertNotIn("#tab=files", overview_copy["text"], msg=str(overview_copy))
            self.assertTrue(overview_copy["text"].endswith("#tab=overview&" + DEFAULT_VIEW_HASH + "&el=c_2>\n"), msg=str(overview_copy))

    def test_overview_context_menu_suppression(self):
        # 独自メニューがカーソル位置に補正されて表示されても、右クリックでブラウザー標準
        # context menu が出ないことを検証する。
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_report(Path(temp_dir_text))
            data = self._run_overview_context_menu_probe(index_html)

            self.assertEqual(data["pageErrors"], [], msg=str(data))
            self.assertTrue(data["firstMenu"]["visible"], msg=str(data))
            self.assertTrue(data["firstMenu"]["pointInside"], msg=str(data))
            self.assertTrue(data["secondMenu"]["visible"], msg=str(data))
            self.assertGreater(data["firstMenu"]["top"], 0, msg=str(data))
            self.assertGreater(data["events"][0]["x"], 0, msg=str(data))
            self.assertTrue(data["events"][0]["targetLabel"], msg=str(data))
            self.assertTrue(data["events"][-1]["defaultPrevented"], msg=str(data))
            # 画像を保存する項目は、背景のメニューだけに表示する。
            self.assertEqual([item for item in data["backgroundItems"] if "保存" in item], [
                "マップ全体を PNG で保存", "表示範囲を PNG で保存", "マップ全体を SVG で保存", "表示範囲を SVG で保存"])
            self.assertEqual(data["boxItems"], ["このファイルを非表示"])

    def _run_file_to_fn_probe(self, index_html, file_path="src/big_file.c", function_id="f_01"):
        result = subprocess.run(
            [_node_binary(), str(FILE_TO_FN_PROBE_SCRIPT), str(index_html), file_path, function_id],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg="file to fn probe failed:\n{}\n{}".format(result.stdout, result.stderr),
        )
        line = next(
            (ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")),
            None,
        )
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        return json.loads(line[len("RESULT "):])

    def test_overview_file_to_function_relayout(self):
        # ファイル選択 (全関数表示) でレイアウトが収束した後に関数を選択すると、同一ファイルの
        # 残存ノードは movingNodeIds に入らず、他ファイルへの新規追加が各ファイル単一子のみだと
        # overviewMovingNodesNeedLayout の単一子スキップにより Phase B 全体が失火し、残存ノードが
        # ファイル選択時の座標のまま取り残される退行を検証する。stale 除去で兄弟集合が縮小した
        # 親の生存子を移動対象へ加える修正により、関数選択で再レイアウトが発火する。
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_large_layout_report(
                Path(temp_dir_text), cross_single_callees=True
            )
            data = self._run_file_to_fn_probe(index_html)

            self.assertEqual(data["pageErrors"], [], msg=str(data["pageErrors"]))
            # 関数選択で Phase B (レイアウトまたは位置アニメーション) が発火する。
            self.assertTrue(data["layoutRan"], msg=str(data))
            # 残存ノード (f_00, f_01) が存在し、少なくとも 1 つは再配置される。
            self.assertEqual(data["survivorCount"], 2, msg=str(data))
            self.assertGreaterEqual(data["movedCount"], 1, msg=str(data))
            # 最終的に選択が描画へ反映済みである。
            self.assertTrue(data["renderedCurrent"], msg=str(data))

    def test_url_hash_state_restore_and_track(self):
        # URL ハッシュ (#tab=...&el=... / &file=...) によるタブ・選択状態の復元と、
        # 操作 (選択・タブ切り替え・hashchange) に応じたハッシュの追従更新を検証する。
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_large_layout_report(Path(temp_dir_text), cross_single_callees=True)
            data = self._run_url_state_probe(index_html)

            self.assertEqual(data["pageErrors"], [], msg=str(data["pageErrors"]))
            # 1. #tab=overview&el=f_05 で開く -> 全体マップ + 要素の選択が復元される。
            element_scenario = data["elementScenario"]
            self.assertEqual(element_scenario["activePanel"], "overviewPanel", msg=str(element_scenario))
            self.assertEqual(element_scenario["selectedId"], "f_05", msg=str(element_scenario))
            self.assertEqual(element_scenario["hash"], "#tab=overview&" + DEFAULT_VIEW_HASH + "&el=f_05", msg=str(element_scenario))
            self.assertEqual(
                element_scenario["title"],
                "依存関係レポート - 全体マップ - src/big_file.c@func_05",
                msg=str(element_scenario),
            )
            # 2. #tab=files&file=... で開く -> ファイル一覧 + ファイル選択が復元される。
            file_scenario = data["fileScenario"]
            self.assertEqual(file_scenario["activePanel"], "fileListPanel", msg=str(file_scenario))
            self.assertEqual(file_scenario["selectedFilePath"], "src/other_1.c", msg=str(file_scenario))
            self.assertEqual(
                file_scenario["title"],
                "依存関係レポート - ファイル一覧 - src/other_1.c",
                msg=str(file_scenario),
            )
            edge_key = data["edgeKey"]
            self.assertEqual(edge_key, "src/big_file.c\nsrc/other_1.c", msg=str(data))
            edge_scenario = data["edgeScenario"]
            self.assertEqual(edge_scenario["activePanel"], "overviewPanel", msg=str(edge_scenario))
            self.assertEqual(edge_scenario["selectedId"], "", msg=str(edge_scenario))
            self.assertEqual(edge_scenario["selectedFilePath"], "", msg=str(edge_scenario))
            self.assertEqual(edge_scenario["selectedEdgeKey"], edge_key, msg=str(edge_scenario))
            self.assertEqual(
                edge_scenario["hash"],
                "#tab=overview&" + DEFAULT_VIEW_HASH + "&edge=src%2Fbig_file.c~src%2Fother_1.c",
                msg=str(edge_scenario),
            )
            self.assertEqual(
                edge_scenario["title"],
                "依存関係レポート - 全体マップ - src/big_file.c ~ src/other_1.c",
                msg=str(edge_scenario),
            )
            element_list_edge_scenario = data["elementListEdgeScenario"]
            self.assertEqual(element_list_edge_scenario["activePanel"], "elementListPanel", msg=str(element_list_edge_scenario))
            self.assertEqual(element_list_edge_scenario["selectedId"], "", msg=str(element_list_edge_scenario))
            self.assertEqual(element_list_edge_scenario["selectedFilePath"], "", msg=str(element_list_edge_scenario))
            self.assertEqual(element_list_edge_scenario["selectedEdgeKey"], edge_key, msg=str(element_list_edge_scenario))
            self.assertEqual(
                element_list_edge_scenario["hash"],
                "#tab=elements&" + DEFAULT_VIEW_HASH + "&edge=src%2Fbig_file.c~src%2Fother_1.c",
                msg=str(element_list_edge_scenario),
            )
            self.assertEqual(
                element_list_edge_scenario["title"],
                "依存関係レポート - 要素一覧 - src/big_file.c ~ src/other_1.c",
                msg=str(element_list_edge_scenario),
            )
            # 3. ハッシュなしで開く -> 要素一覧タブで、ハッシュは書き込まれない。
            plain_scenario = data["plainScenario"]
            self.assertEqual(plain_scenario["activePanel"], "elementListPanel", msg=str(plain_scenario))
            self.assertEqual(plain_scenario["hash"], "", msg=str(plain_scenario))
            self.assertEqual(plain_scenario["title"], "依存関係レポート - 要素一覧", msg=str(plain_scenario))
            # 4. 関数選択 + 全体マップへの切り替えでハッシュが追従する。
            after_interaction = data["afterInteraction"]
            self.assertEqual(after_interaction["hash"], "#tab=overview&" + DEFAULT_VIEW_HASH + "&el=f_05", msg=str(after_interaction))
            self.assertEqual(
                after_interaction["title"],
                "依存関係レポート - 全体マップ - src/big_file.c@func_05",
                msg=str(after_interaction),
            )
            # 5. 表示後のハッシュ書き換え (hashchange) に状態が追従する。
            after_hash_change = data["afterHashChange"]
            self.assertEqual(after_hash_change["activePanel"], "fileListPanel", msg=str(after_hash_change))
            self.assertEqual(after_hash_change["selectedFilePath"], "src/other_1.c", msg=str(after_hash_change))
            self.assertEqual(
                after_hash_change["title"],
                "依存関係レポート - ファイル一覧 - src/other_1.c",
                msg=str(after_hash_change),
            )
            after_edge_interaction = data["afterEdgeInteraction"]
            self.assertEqual(after_edge_interaction["activePanel"], "fileListPanel", msg=str(after_edge_interaction))
            self.assertEqual(after_edge_interaction["selectedId"], "", msg=str(after_edge_interaction))
            self.assertEqual(after_edge_interaction["selectedFilePath"], "", msg=str(after_edge_interaction))
            self.assertEqual(after_edge_interaction["selectedEdgeKey"], edge_key, msg=str(after_edge_interaction))
            self.assertEqual(
                after_edge_interaction["hash"],
                "#tab=files&" + DEFAULT_VIEW_HASH + "&edge=src%2Fbig_file.c~src%2Fother_1.c",
                msg=str(after_edge_interaction),
            )
            self.assertEqual(
                after_edge_interaction["title"],
                "依存関係レポート - ファイル一覧 - src/big_file.c ~ src/other_1.c",
                msg=str(after_edge_interaction),
            )

    def test_overview_seed_fn_click_relayout(self):
        # 無選択 -> ファイル ノードを実クリック (Phase B 開始) -> seed 表示中にファイル内の関数を
        # 実クリック (押下保持つき) で選択。関数 grab の割り込みで cola を中止した際に登録される
        # 再レイアウト保留 (overviewPendingRelayoutNodeIds) が、mousedown から tap までの間の
        # rAF tick で発火する layoutstop により「自然完了」と誤認されて消され、続く関数選択の
        # sync (diff が既存ノードの部分集合で movingNodeIds が空) で Phase B が失火する退行を検証する。
        # 押下保持 (+h200) により rAF tick が保持中に必ず走るため、修正前は決定的に失火する。
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_large_layout_report(Path(temp_dir_text))
            data = self._run_seed_fn_click_probe(index_html)

            self.assertEqual(data["pageErrors"], [], msg=str(data["pageErrors"]))
            for scenario in data["scenarios"]:
                label = scenario.get("delayMode", "?")
                self.assertTrue(
                    scenario["seedCaught"],
                    msg=label + ": seed 窓 (cola 計算中) を捉えられていない: " + str(scenario),
                )
                self.assertTrue(
                    scenario["clicked"],
                    msg=label + ": 関数ノードを実クリックできていない: " + str(scenario),
                )
                self.assertTrue(scenario["renderedMatchesCurrent"], msg=label + ": " + str(scenario))
                self.assertTrue(
                    scenario["selectedFunctionId"].startswith("f_"),
                    msg=label + ": 関数が選択されていない: " + str(scenario),
                )
                # 失火の解消: 中止された Phase B の後、関数選択の sync で再レイアウトが発火して
                # layoutRunCount が増える。修正前は保留の消失により増えない。
                self.assertGreater(
                    scenario["layoutRunCountAfter"],
                    scenario["stateAtClick"]["layoutRunCount"],
                    msg=label + ": " + str(scenario),
                )
                # 複数子を持つ親の子ノードが親中心で重なったまま取り残されていない。
                self.assertEqual(scenario["stuckParents"], [], msg=label + ": " + str(scenario))

    def test_overview_file_reclick_during_seed(self):
        # 無選択 -> ファイル選択 (Phase B 開始) -> seed 表示中にファイル自身 (関数ではない領域)
        # を押下保持つきで実マウス再クリック。再クリックが関数レイアウトに影響しないことを検証する。
        # 修正前は 2 つの機構で劣化した。
        # 1. cola 窓の押下: cytoscape-cola がファイル grab を webcola へ伝え、全 leaf が fixed に
        #    なって降下計算が誤収束し、cola が早期終了して中途半端な配置が確定する。
        # 2. アニメ窓の押下: 純タップの free が userMoved を誤記録し live アンカー経路へ入り、
        #    静止 grab を錨とした帰還ループでクラスターが漂流し重心がファイルから離れる。
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_large_layout_report(Path(temp_dir_text))
            data = self._run_file_reclick_probe(index_html, "src/big_file.c")

            self.assertEqual(data["pageErrors"], [], msg=str(data["pageErrors"]))
            control = data["control"]
            self.assertTrue(control["seedCaught"], msg=str(control))
            self.assertTrue(control["renderedMatchesCurrent"], msg=str(control))
            self.assertEqual(control["childCount"], 60, msg=str(control))
            self.assertGreaterEqual(control["settledSpan"], 700, msg=str(control))

            for key in ("tapDuringCola", "tapDuringAnim"):
                scenario = data[key]
                self.assertTrue(scenario["seedCaught"], msg=key + ": " + str(scenario))
                self.assertTrue(scenario["reClicked"], msg=key + ": " + str(scenario))
                self.assertTrue(scenario["renderedMatchesCurrent"], msg=key + ": " + str(scenario))
                self.assertEqual(scenario["childCount"], 60, msg=key + ": " + str(scenario))
                # 再クリックしても control と同等のレイアウトに収束する。修正前は cola 窓で
                # span 約 1470 / 重心ずれ約 206、アニメ窓で span 約 1450 / 重心ずれ約 198。
                self.assertGreaterEqual(scenario["settledSpan"], 700, msg=key + ": " + str(scenario))
                self.assertLessEqual(
                    scenario["settledSpan"],
                    control["settledSpan"] + 250,
                    msg=key + ": " + str(scenario),
                )
                self.assertLessEqual(scenario["childCenterToFile"], 80, msg=key + ": " + str(scenario))

            # seed 窓でファイルをドラッグ移動し mousedown を維持したまま cola 完了を跨ぐ。
            # 修正前は完了時にクラスター (と子から導出されるファイル位置) がシミュレーション
            # 座標系へ引き戻され、カーソル位置から数百 px 飛んでいた (ベースライン実測 927px)。
            drag_hold = data["dragHoldThroughCola"]
            self.assertTrue(drag_hold["seedCaught"], msg=str(drag_hold))
            self.assertTrue(drag_hold["stateAtDown"]["running"], msg=str(drag_hold))
            self.assertFalse(
                drag_hold["stateAtHoldEnd"]["running"],
                msg="保持中に cola が完了していない (保持時間不足): " + str(drag_hold),
            )
            self.assertGreater(drag_hold["holdFrames"], 0, msg=str(drag_hold))
            self.assertLessEqual(drag_hold["holdJump"], 25, msg=str(drag_hold))
            self.assertLessEqual(drag_hold["releaseDrift"], 40, msg=str(drag_hold))
            self.assertTrue(drag_hold["renderedMatchesCurrent"], msg=str(drag_hold))
            self.assertEqual(drag_hold["childCount"], 60, msg=str(drag_hold))
            self.assertGreaterEqual(drag_hold["settledSpan"], 700, msg=str(drag_hold))
            self.assertLessEqual(drag_hold["childCenterToFile"], 80, msg=str(drag_hold))

    def test_overview_reselect_during_seed(self):
        # 無選択 -> ファイル選択 (Phase B 開始) -> seed 表示中に file 内の関数を実クリックで選択。
        # 中止で seed に取り残された関数が再レイアウトされる (Phase B 再発火) ことを検証する。
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_large_layout_report(Path(temp_dir_text))
            data = self._run_reselect_probe(index_html, "src/big_file.c", "f_01")

            self.assertEqual(data["pageErrors"], [], msg=str(data["pageErrors"]))
            self.assertTrue(data["seedCaught"], msg="seed 窓 (cola 計算中) を捉えられていない: " + str(data))
            self.assertTrue(data["layoutRunningAtSeed"], msg="クリック時に cola が実行中でない: " + str(data))
            self.assertTrue(data["clicked"], msg="関数ノードを実クリックできていない: " + str(data))

            # 関数選択が反映され、新選択のレイアウトが完了している。
            # 実クリックは seed 円上で重なる隣接関数を掴むことがあるため、特定 id ではなく
            # 「いずれかの関数が選択されセンターになっている」ことを検証する。
            self.assertTrue(data["renderedMatchesCurrent"], msg=str(data))
            self.assertTrue(
                data["selectedFunctionId"].startswith("f_"),
                msg="関数が選択されていない: " + str(data),
            )
            self.assertTrue(data["fnIsCenter"], msg="選択関数がセンターノードになっていない: " + str(data))

            # 失火の解消: 中止された Phase B の後、再レイアウトが発火して layoutRunCount が増える。
            # 修正前は再投入されず Phase B がスキップされ、この値は増えない。
            self.assertGreater(
                data["layoutRunCountAfter"], data["layoutRunCountAtSeed"], msg=str(data)
            )
            # 残存関数 (f_00, f_01) が seed から移動している (取り残されていない)。
            self.assertGreaterEqual(data["movedFromSeed"], 1, msg=str(data))

    def test_overview_scope_layout(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            collapsed_count = 30
            hub_functions = 12
            index_html = self._generate_scope_layout_report(
                Path(temp_dir_text), collapsed_count=collapsed_count, hub_functions=hub_functions
            )
            data = self._run_scope_layout_probe(index_html)

            self.assertEqual(data["pageErrors"], [], msg=str(data["pageErrors"]))
            self.assertTrue(data["renderedMatchesCurrent"])
            self.assertEqual(data["childLayout"]["count"], hub_functions)

            # --- スコープが効いている証拠 ---
            # 全ノード数は「hub + hub の関数 + 崩壊ファイル群」。
            self.assertGreaterEqual(data["totalNodeCount"], collapsed_count + hub_functions + 1)
            # cola に投入されたのは hub とその関数だけ (崩壊ファイル群は含まれない)。
            # 上限は hub ファイル 1 + 関数 hub_functions に余裕を持たせた値。
            self.assertLessEqual(
                data["scopedLayoutNodeCount"], hub_functions + 2, msg=str(data)
            )
            # 崩壊ファイル群を確実に除外している (全ノード数よりはるかに小さい)。
            self.assertLess(
                data["scopedLayoutNodeCount"], data["totalNodeCount"] - collapsed_count + 2,
                msg=str(data),
            )

            # --- レイアウト品質: seed からバランスよく分散する ---
            # hub の関数は seed のコンパクトな塊ではなく、hub-spoke で広がる。
            self.assertLessEqual(data["childLayout"]["aspectRatio"], 2.2, msg=str(data["childLayout"]))
            self.assertGreaterEqual(
                max(data["childLayout"]["width"], data["childLayout"]["height"]),
                200.0,
                msg=str(data["childLayout"]),
            )

            # --- 改善効果の計測 (全グラフ経路 vs 部分コレクション経路) ---
            measure = data["measure"]
            # 部分コレクション経路の投入ノード数は全グラフ経路より確実に少ない。
            self.assertLess(
                measure["scoped"]["nodeCount"], measure["full"]["nodeCount"], msg=str(measure)
            )
            self.assertLessEqual(measure["scoped"]["nodeCount"], hub_functions + 2, msg=str(measure))
            # 全グラフ経路は、最後にすべての箱の配置を計算する。
            self.assertEqual(measure["full"]["nodeCount"], collapsed_count + 1, msg=str(measure))

    def test_overview_large_file_function_layout(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_large_layout_report(Path(temp_dir_text))
            data = self._run_large_layout_probe(index_html)

            self.assertEqual(data["pageErrors"], [], msg=str(data["pageErrors"]))
            self.assertTrue(data["renderedMatchesCurrent"])
            self.assertEqual(data["childLayout"]["count"], 60)
            self.assertLessEqual(data["childLayout"]["aspectRatio"], 1.8)
            self.assertAlmostEqual(data["viewportBefore"]["zoom"], data["viewportAfter"]["zoom"], delta=0.001)
            self.assertAlmostEqual(data["viewportBefore"]["pan"]["x"], data["viewportAfter"]["pan"]["x"], delta=0.5)
            self.assertAlmostEqual(data["viewportBefore"]["pan"]["y"], data["viewportAfter"]["pan"]["y"], delta=0.5)
            self.assertEqual(data["movedFileCount"], 0, msg=str(data["movedTop"]))

            # --- seed 配置窓のアニメーション中にファイルをドラッグ ---
            # 修正前は grab で位置アニメーションが破棄され onComplete が失われて固着 (rendered が
            # ["","",""] のまま) した。修正後はアニメーションを止めず、関数を親ファイルの最新位置に
            # アンカーした目標で動かすため、ファイルへ追従しつつレイアウト結果へ収束して整定する。
            seed_drag = data["fileDragDuringAnimation"]
            self.assertTrue(
                seed_drag["animationCaught"],
                msg="位置アニメーション窓を再現できていない",
            )
            # 固着しない。
            self.assertFalse(seed_drag["stuck"])
            self.assertTrue(seed_drag["final"]["renderedMatchesCurrent"])
            self.assertEqual(seed_drag["final"]["count"], 60)
            # レイアウト結果が採用される: 関数群は seed のコンパクトな塊 (幅 ~256) ではなく、
            # 非ドラッグ時と同等の広がりまで収束する (cola の再選択ばらつきを見込み下限で判定)。
            self.assertGreaterEqual(seed_drag["baselineSpan"], 700.0)
            self.assertGreaterEqual(seed_drag["final"]["span"], 700.0, msg=str(seed_drag))
            self.assertGreaterEqual(
                max(sample["span"] for sample in seed_drag["dragSamples"]),
                700.0,
                msg=str(seed_drag["dragSamples"]),
            )
            # 関数群はドラッグされたファイルへ追従し、近傍に留まる (散逸しない)。
            self.assertIsNotNone(seed_drag["final"]["childCenterToFile"])
            self.assertLessEqual(seed_drag["final"]["childCenterToFile"], 80.0, msg=str(seed_drag))
            # ドラッグ中もファイルへ追従し続ける (補間の起点も live アンカーするため、ドラッグ前の
            # 座標から始まって「一瞬戻る/取り残される」動きにならない)。
            drag_dists = [
                sample["childCenterToFile"]
                for sample in seed_drag["dragSamples"]
                if sample["childCenterToFile"] is not None
            ]
            self.assertTrue(drag_dists)
            self.assertLessEqual(max(drag_dists), 120.0, msg=str(seed_drag["dragSamples"]))
            # viewport (zoom/pan) は保持される。
            self.assertAlmostEqual(
                seed_drag["viewportBefore"]["zoom"], seed_drag["viewportAfter"]["zoom"], delta=0.001
            )
            self.assertAlmostEqual(
                seed_drag["viewportBefore"]["pan"]["x"], seed_drag["viewportAfter"]["pan"]["x"], delta=0.5
            )
            self.assertAlmostEqual(
                seed_drag["viewportBefore"]["pan"]["y"], seed_drag["viewportAfter"]["pan"]["y"], delta=0.5
            )

            # --- Phase B の単一子ゼロコスト化 ---
            # 単一関数ファイル (other_1.c) の選択ではファイル内配置が自明 (親中心) なため、
            # cola (Phase B) は起動しない。無選択遷移でも起動しない。複数関数ファイル
            # (big_file.c) の選択では Phase B が本来必要なので起動する。
            skip = data["layoutSkip"]
            self.assertEqual(skip["singleChildCount"], 1, msg=str(skip))
            # 単一子ファイル選択: cola 起動回数が増えない (Phase B スキップ)。
            self.assertEqual(
                skip["countAfterSingle"], skip["countBeforeSingle"], msg=str(skip)
            )
            # 無選択遷移: cola 起動回数が増えない。
            self.assertEqual(
                skip["countAfterDeselect"], skip["countAfterSingle"], msg=str(skip)
            )
            # 複数子ファイル選択: cola が起動する (Phase B 継続の担保)。
            self.assertGreater(
                skip["countAfterMulti"], skip["countAfterDeselect"], msg=str(skip)
            )
            # 単一子は親ファイル中心へ配置される。
            self.assertIsNotNone(skip["singleChildCenterToFile"])
            self.assertLessEqual(skip["singleChildCenterToFile"], 5.0, msg=str(skip))

    def test_overview_click_phases(self):
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_report(Path(temp_dir_text))
            data = self._run_probe(index_html)

            # JS 実行時エラーが無いこと (CSS 欠落 ERR_FILE_NOT_FOUND は除外済み)。
            self.assertEqual(data["pageErrors"], [], msg=str(data["pageErrors"]))

            # 初期はファイル ノードのみ。
            self.assertEqual(
                sorted(data["initialNodeIds"]),
                [
                    "generated/file_f.c",
                    "libsrc/file_g.c",
                    "src/file_a.c",
                    "src/file_b.c",
                    "src/file_c.c",
                    "src/file_d.c",
                    "src/file_e.c",
                ],
            )
            initial_tab_interrupt = data["initialTabInterrupt"]
            self.assertTrue(initial_tab_interrupt["initializing"])
            self.assertEqual(initial_tab_interrupt["elementCount"], 0)
            self.assertIsNone(initial_tab_interrupt["renderedSignature"])
            self.assertIsNone(initial_tab_interrupt["pendingSignature"])
            self.assertFalse(initial_tab_interrupt["afterReturn"]["initializing"])
            self.assertGreater(initial_tab_interrupt["afterReturn"]["elementCount"], 0)
            self.assertTrue(initial_tab_interrupt["afterReturn"]["renderedMatchesCurrent"])
            self.assertTrue(initial_tab_interrupt["afterReturn"]["isReady"])

            # file_a の関数 (a_helper, a_util, a_h1..a_h5, a_main の 8 個)。
            file_a_functions = ["a_h1", "a_h2", "a_h3", "a_h4", "a_h5", "a_helper", "a_main", "a_util"]

            # --- 未初期化のまま一覧表で選択してから全体マップを初回表示 ---
            # 空選択で初期レイアウトした後、選択反映レイアウトを行うため、いったん全体マップを
            # 表示してから同じファイルを選んだ場合と同じノード位置になる。
            initial_hidden_selection = data["initialHiddenSelection"]
            self.assertEqual(
                initial_hidden_selection["beforeActivate"]["currentSignature"],
                _signature(file="src/file_a.c"),
            )
            self.assertEqual(initial_hidden_selection["beforeActivate"]["elementCount"], 0)
            self.assertTrue(initial_hidden_selection["afterActivate"]["initializing"])
            self.assertFalse(initial_hidden_selection["hiddenDroppedBeforeReady"])
            self.assertEqual(
                initial_hidden_selection["baseline"]["nodeIds"],
                initial_hidden_selection["hiddenFirst"]["nodeIds"],
            )
            self.assertEqual(
                initial_hidden_selection["hiddenFirst"]["renderedSignature"],
                _signature(file="src/file_a.c"),
            )
            self.assertIn("dep-selected-box", initial_hidden_selection["hiddenFirst"]["selectedFileClasses"])
            self.assertTrue(initial_hidden_selection["hiddenFirst"]["fileCMuted"])
            self.assertEqual(sorted(initial_hidden_selection["hiddenFirst"]["functionNodes"]), file_a_functions)
            self.assertLessEqual(
                initial_hidden_selection["maxDelta"], 0.5, msg=str(initial_hidden_selection["movedTop"])
            )

            # --- 表示スタイル: opacity ではなく色と z-order で状態を表現 ---
            style_state = data["styleState"]
            light_style = style_state["light"]
            self.assertIn("dep-emphasis-edge", light_style["outgoingClasses"])
            self.assertNotIn("dep-base-edge-muted", light_style["outgoingClasses"])
            self.assertIn("dep-emphasis-edge", light_style["incomingClasses"])
            self.assertNotIn("dep-base-edge-muted", light_style["incomingClasses"])
            self.assertIn("dep-base-edge-muted", light_style["mutedEdgeClasses"])
            self.assertIn("dep-box-node-muted", light_style["sourceMutedClasses"])
            self.assertIn("dep-file-source-node", light_style["sourceMutedClasses"])
            self.assertIn("dep-box-node-muted", light_style["libraryMutedClasses"])
            self.assertIn("dep-file-library-node", light_style["libraryMutedClasses"])
            self.assertIn("dep-box-node-muted", light_style["defaultMutedClasses"])
            self.assertNotIn("dep-file-source-node", light_style["defaultMutedClasses"])
            self.assertNotIn("dep-file-library-node", light_style["defaultMutedClasses"])

            outgoing_edge_style = light_style["edgeStyles"]["outgoing"]
            incoming_edge_style = light_style["edgeStyles"]["incoming"]
            muted_edge_style = light_style["edgeStyles"]["muted"]
            # アルファを廃し不透明 (opacity 1) で描く。状態は色と z 順で表現する。
            self.assertAlmostEqual(_style_number(outgoing_edge_style, "opacity"), 1.0)
            self.assertAlmostEqual(_style_number(incoming_edge_style, "opacity"), 1.0)
            self.assertAlmostEqual(_style_number(muted_edge_style, "opacity"), 1.0)
            # 件数の文字は、線の色によらず通常の文字の色にする。関係がない線だけは、文字も薄くする。
            self.assertEqual(muted_edge_style["color"], muted_edge_style["line-color"])
            for theme in ("light", "dark"):
                unselected = style_state[theme]["unselectedEdge"]
                self.assertEqual(unselected["label"], "1")
                count_styles = {
                    "選択なし": unselected["style"],
                    "選択した箱からの線": style_state[theme]["edgeStyles"]["outgoing"],
                    "選択した箱への線": style_state[theme]["edgeStyles"]["incoming"],
                }
                if theme == "light":
                    count_styles["選択した線"] = style_state["selectedEdge"]["style"]
                for name, style in count_styles.items():
                    with self.subTest("件数の文字のコントラスト比", theme=theme, name=name):
                        self.assertGreaterEqual(_edge_count_contrast(style, unselected["graphBackground"]), 4.5)
                    with self.subTest("件数の文字の色", theme=theme, name=name):
                        self.assertEqual(_color_channels(style["color"]), _color_channels(unselected["graphText"]))
            # 矢印を線と同じ見た目にする本修正の要: 矢印色は線色と一致する。
            self.assertEqual(outgoing_edge_style["target-arrow-color"], outgoing_edge_style["line-color"])
            self.assertEqual(incoming_edge_style["target-arrow-color"], incoming_edge_style["line-color"])
            self.assertEqual(muted_edge_style["target-arrow-color"], muted_edge_style["line-color"])
            self.assertEqual(outgoing_edge_style["z-index-compare"], "manual")
            self.assertEqual(incoming_edge_style["z-index-compare"], "manual")
            self.assertEqual(muted_edge_style["z-index-compare"], "manual")
            self.assertLess(_style_number(muted_edge_style, "z-index"), _style_number(incoming_edge_style, "z-index"))
            self.assertEqual(incoming_edge_style["line-color"], outgoing_edge_style["line-color"])
            self.assertEqual(_style_number(incoming_edge_style, "z-index"), _style_number(outgoing_edge_style, "z-index"))

            selected_node_style = light_style["nodeStyles"]["selected"]
            related_node_style = light_style["nodeStyles"]["normalRelated"]
            source_muted_style = light_style["nodeStyles"]["sourceMuted"]
            library_muted_style = light_style["nodeStyles"]["libraryMuted"]
            default_muted_style = light_style["nodeStyles"]["defaultMuted"]
            self.assertAlmostEqual(_style_number(source_muted_style, "opacity"), _style_number(selected_node_style, "opacity"))
            self.assertAlmostEqual(_style_number(library_muted_style, "opacity"), _style_number(selected_node_style, "opacity"))
            self.assertAlmostEqual(_style_number(default_muted_style, "opacity"), _style_number(selected_node_style, "opacity"))
            self.assertEqual(selected_node_style["z-index-compare"], "manual")
            self.assertEqual(related_node_style["z-index-compare"], "manual")
            self.assertEqual(source_muted_style["z-index-compare"], "manual")
            self.assertLess(_style_number(muted_edge_style, "z-index"), _style_number(source_muted_style, "z-index"))
            self.assertLess(_style_number(source_muted_style, "z-index"), _style_number(incoming_edge_style, "z-index"))
            self.assertLess(_style_number(source_muted_style, "z-index"), _style_number(related_node_style, "z-index"))
            self.assertLess(_style_number(library_muted_style, "z-index"), _style_number(related_node_style, "z-index"))
            self.assertLess(_style_number(default_muted_style, "z-index"), _style_number(related_node_style, "z-index"))
            self.assertNotEqual(source_muted_style["background-color"], library_muted_style["background-color"])
            self.assertNotEqual(default_muted_style["background-color"], source_muted_style["background-color"])

            selected_edge = style_state["selectedEdge"]
            self.assertIn("dep-selected-edge", selected_edge["classes"])
            self.assertAlmostEqual(_style_number(selected_edge["style"], "opacity"), 1.0)
            self.assertEqual(selected_edge["style"]["line-color"], outgoing_edge_style["line-color"])
            self.assertEqual(selected_edge["style"]["target-arrow-color"], selected_edge["style"]["line-color"])

            cycle_function = style_state["cycleFunction"]
            self.assertIn("dep-route-edge", cycle_function["edgeAClasses"])
            self.assertIn("dep-route-edge", cycle_function["edgeBClasses"])
            self.assertEqual(cycle_function["edgeAStyle"]["line-color"], outgoing_edge_style["line-color"])
            self.assertEqual(cycle_function["edgeBStyle"]["line-color"], outgoing_edge_style["line-color"])
            self.assertLess(_style_number(source_muted_style, "z-index"), _style_number(cycle_function["edgeAStyle"], "z-index"))

            function_relation = style_state["functionRelation"]
            self.assertIn("dep-route-edge", function_relation["selectedEdgeClasses"])
            self.assertNotIn("dep-route-edge", function_relation["relatedEdgeClasses"])
            self.assertEqual(function_relation["selectedEdgeStyle"]["line-color"], outgoing_edge_style["line-color"])
            self.assertNotEqual(function_relation["relatedEdgeStyle"]["line-color"], function_relation["selectedEdgeStyle"]["line-color"])
            self.assertLess(_style_number(function_relation["relatedEdgeStyle"], "z-index"), _style_number(related_node_style, "z-index"))
            self.assertLess(
                _style_color_luminance(function_relation["selectedEdgeStyle"]["line-color"]),
                _style_color_luminance(function_relation["relatedEdgeStyle"]["line-color"]),
            )

            dark_style = style_state["dark"]
            self.assertGreater(
                _style_color_luminance(dark_style["edgeStyles"]["outgoing"]["line-color"]),
                _style_color_luminance(dark_style["edgeStyles"]["muted"]["line-color"]),
            )

            svg_order = light_style["svgOrder"]
            self.assertLess(svg_order.index("src/file_c.c"), svg_order.index("src/file_b.c\nsrc/file_a.c"))
            self.assertLess(svg_order.index("src/file_c.c"), svg_order.index("src/file_a.c\nsrc/file_b.c"))
            self.assertLess(svg_order.index("src/file_d.c\nsrc/file_e.c"), svg_order.index("src/file_b.c\nsrc/file_a.c"))
            self.assertLess(svg_order.index("src/file_d.c\nsrc/file_e.c"), svg_order.index("src/file_a.c\nsrc/file_b.c"))
            self.assertLess(svg_order.index("src/file_b.c\nsrc/file_a.c"), svg_order.index("a_main"))
            self.assertLess(svg_order.index("src/file_a.c\nsrc/file_b.c"), svg_order.index("a_main"))

            # --- Phase A: クリック同期完了直後 ---
            sync = data["sync"]
            # 無選択から選択への境界でも、選択ファイルの active class は Phase A で即時反映する。
            self.assertIn("dep-selected-box", sync["selectedFileClasses"])
            self.assertTrue(sync["classPlan"]["deferStateClassChanges"])
            self.assertGreater(sync["classPlan"]["phaseA"], 0)
            self.assertGreater(sync["classPlan"]["phaseC"], 0)
            # グループ内の関数ノードが同期的に追加されている。
            self.assertEqual(sorted(sync["functionNodes"]), file_a_functions)
            # 興味対象外のミュートはこの時点では未適用 (Phase C へ遅延)。
            self.assertFalse(sync["fileCMuted"])

            # --- Phase B + C 完了後 ---
            final = data["final"]
            self.assertTrue(final["renderedMatchesCurrent"])
            # 無関係な file_c はミュートされる。
            self.assertTrue(final["fileCMuted"])
            # 呼び出し関係のある file_b はミュートされない。
            self.assertFalse(final["fileBMuted"])
            self.assertEqual(sorted(final["functionNodes"]), file_a_functions)

            # --- timing: active は同期、muted は後続フレームで反映 ---
            phase_timing = data["phaseTiming"]
            self.assertIn("dep-selected-box", phase_timing["samples"]["immediate"]["selectedFileClasses"])
            self.assertNotIn("dep-box-node-muted", phase_timing["samples"]["immediate"]["mutedFileClasses"])
            self.assertIn("dep-selected-box", phase_timing["samples"]["afterFrame"]["selectedFileClasses"])
            self.assertTrue(phase_timing["samples"]["afterFrame"]["layoutRunning"])
            self.assertTrue(phase_timing["final"]["renderedMatchesCurrent"])
            self.assertIn("dep-box-node-muted", phase_timing["final"]["mutedFileClasses"])

            # --- 別ファイルへ選択切替: 選択中同士の変更は Phase A で同期反映 ---
            switch_sync = data["switchSync"]
            self.assertIn("dep-selected-box", switch_sync["selectedFileClasses"])
            self.assertFalse(switch_sync["classPlan"]["deferStateClassChanges"])
            self.assertGreater(switch_sync["classPlan"]["phaseA"], 0)
            self.assertEqual(switch_sync["classPlan"]["phaseC"], 0)

            # --- 選択解除: 状態 class 変更は Phase C へ送る ---
            clear_selection = data["clearSelection"]
            self.assertTrue(clear_selection["classPlan"]["deferStateClassChanges"])
            self.assertGreater(clear_selection["classPlan"]["phaseA"], 0)
            self.assertGreater(clear_selection["classPlan"]["phaseC"], 0)
            self.assertNotIn("dep-selected-box", clear_selection["fileCClasses"])
            self.assertNotIn("dep-selected-box", clear_selection["final"]["fileCClasses"])
            self.assertNotIn("dep-box-node-muted", clear_selection["final"]["fileAClasses"])

            # --- 初期化済みマップから別タブで選択変更後に戻る: 最終断面まで非表示で反映 ---
            # 初期化済みの場合は初期化用 immediate を通さないが、一覧表から戻る間は
            # layout-relayouting で隠し、非アニメーションで選択を反映する。
            hidden_tab_selection = data["hiddenTabSelection"]
            self.assertTrue(hidden_tab_selection["hiddenSeen"])
            self.assertFalse(hidden_tab_selection["hiddenDroppedBeforeReady"])
            self.assertFalse(hidden_tab_selection["animationSeen"])
            self.assertFalse(hidden_tab_selection["final"]["hidden"])
            self.assertFalse(hidden_tab_selection["final"]["animationActive"])
            self.assertTrue(hidden_tab_selection["final"]["renderedMatchesCurrent"])
            self.assertIn("dep-selected-box", hidden_tab_selection["final"]["selectedFileClasses"])
            self.assertTrue(hidden_tab_selection["final"]["fileCMuted"])
            # この修正の中核: 復帰前後で非選択ファイル ノードが動かない。
            self.assertEqual(
                hidden_tab_selection["movedCount"], 0, msg=str(hidden_tab_selection["movedTop"])
            )
            self.assertLessEqual(hidden_tab_selection["maxMovedDelta"], 0.5)

            # --- 「レイアウト再実行」実行中の選択変更で状態が固着しない ---
            # ボタン連打: 2 回目は inert ツールバーに吸収され、選択は保持され、relayout は
            # 1 回だけ走り、待機後に操作ロック / inert が解除され、再度 relayout を起動できる。
            relayout_double_click = data["relayoutDoubleClick"]
            self.assertTrue(relayout_double_click["available"])
            self.assertEqual(relayout_double_click["selectionBefore"], _signature(file="src/file_a.c"))
            # 連打中も選択は外れない (貫通による背景タップが起きない)。
            self.assertEqual(
                relayout_double_click["afterDblClick"]["current"], _signature(file="src/file_a.c")
            )
            # 固着せず収束する。
            self.assertTrue(relayout_double_click["settled"])
            after_settle = relayout_double_click["afterSettle"]
            self.assertFalse(after_settle["isLayoutRunning"])
            self.assertFalse(after_settle["controlsInert"])
            self.assertTrue(after_settle["panningEnabled"])
            self.assertFalse(after_settle["autoungrabify"])
            self.assertEqual(after_settle["current"], _signature(file="src/file_a.c"))
            self.assertTrue(relayout_double_click["relayoutWorksAfter"])

            # ボタン -> 背景: 背景クリックなので選択解除は正しい挙動。固着せず復帰する。
            relayout_then_background = data["relayoutThenBackground"]
            self.assertTrue(relayout_then_background["available"])
            bg_settle = relayout_then_background["afterSettle"]
            self.assertFalse(bg_settle["isLayoutRunning"])
            self.assertFalse(bg_settle["controlsInert"])
            self.assertTrue(bg_settle["panningEnabled"])
            self.assertFalse(bg_settle["autoungrabify"])
            self.assertEqual(bg_settle["current"], _signature())
            self.assertTrue(relayout_then_background["relayoutWorksAfter"])

            # --- Phase B 中の連続選択: 古い Phase C が最新選択へ反映されない ---
            rapid_selection = data["rapidSelection"]
            self.assertIn("dep-selected-box", rapid_selection["immediate"]["selectedFileClasses"])
            self.assertFalse(rapid_selection["immediate"]["fileAMutedImmediate"])
            self.assertFalse(rapid_selection["immediate"]["fileCMutedImmediate"])
            self.assertTrue(rapid_selection["immediate"]["classPlan"]["deferStateClassChanges"])
            self.assertGreater(rapid_selection["immediate"]["classPlan"]["phaseC"], 0)
            self.assertTrue(rapid_selection["final"]["renderedMatchesCurrent"])
            self.assertIn("dep-selected-box", rapid_selection["final"]["selectedFileClasses"])
            self.assertTrue(rapid_selection["final"]["fileAMuted"])
            self.assertFalse(rapid_selection["final"]["fileCMuted"])

            # --- seed 窓内で関数選択へ割り込み: 進行中レイアウトを破棄し関数選択へ整定 ---
            # selectFile 直後 (Phase B 進行中) に selectElement で割り込む。修正前は停止されない
            # 旧 cola が走り続け全体が暴れたが、修正後は新しい選択へ clean に整定する。
            seed_fn = data["seedInterruptFunction"]
            self.assertTrue(
                seed_fn["interrupt"]["mid"]["layoutRunning"],
                msg="selectFile 直後にレイアウトが進行中でない (seed 窓を再現できていない)",
            )
            fn_id = seed_fn["interrupt"]["fnId"]
            self.assertTrue(fn_id, msg="file_a の関数ノードが取得できていない")
            self.assertTrue(seed_fn["final"]["renderedMatchesCurrent"])
            expected_fn_sig = _signature(fn_id, file="src/file_a.c")
            self.assertEqual(seed_fn["final"]["currentSignature"], expected_fn_sig)
            # 選択した関数が中心ノードとして強調され、ファイル選択強調は外れている。
            # 関数選択ビューは選択関数とその呼び出し関係に絞り込まれるため、ファイル全関数では
            # なく関係する関数のみを対象にレイアウトされる (進行中の旧レイアウトは破棄済み)。
            self.assertTrue(seed_fn["final"]["fnIsCenter"])
            self.assertFalse(seed_fn["final"]["fileSelectedFile"])
            self.assertGreaterEqual(seed_fn["final"]["functionNodeCount"], 1)

            # --- 実マウス seed 窓内関数クリック: 非選択ファイルは動かさない ---
            real_seed_fn = data["realSeedInterruptFunctionStability"]
            self.assertTrue(
                real_seed_fn["seed"]["layoutRunning"],
                msg="実マウス seed 窓を再現できていない",
            )
            self.assertTrue(real_seed_fn["seed"]["fnId"], msg="クリック対象の関数ノードが取得できていない")
            self.assertTrue(real_seed_fn["final"]["renderedMatchesCurrent"])
            self.assertEqual(real_seed_fn["movedCount"], 0, msg=str(real_seed_fn["movedTop"]))
            self.assertLessEqual(real_seed_fn["maxMovedDelta"], 0.5)

            # --- seed 窓内でファイルをドラッグ: アニメーション直前の中心位置を使う ---
            seed_drag = data["seedDragFile"]
            self.assertTrue(seed_drag["seed"]["layoutRunning"], msg="ファイル ドラッグの seed 窓を再現できていない")
            self.assertTrue(seed_drag["animationSeenAfterDrag"])
            self.assertTrue(seed_drag["final"]["renderedMatchesCurrent"])
            self.assertLessEqual(seed_drag["fileDriftFromDragged"], 8.0)
            self.assertLessEqual(seed_drag["childCenterDriftFromFile"], 90.0)
            self.assertAlmostEqual(seed_drag["seed"]["viewport"]["zoom"], seed_drag["final"]["viewport"]["zoom"], delta=0.001)
            self.assertAlmostEqual(seed_drag["seed"]["viewport"]["pan"]["x"], seed_drag["final"]["viewport"]["pan"]["x"], delta=0.5)
            self.assertAlmostEqual(seed_drag["seed"]["viewport"]["pan"]["y"], seed_drag["final"]["viewport"]["pan"]["y"], delta=0.5)

            # --- seed 窓内で関数をドラッグ: 親ファイル中心の変化を開始座標へ反映する ---
            seed_drag_fn = data["seedDragFunction"]
            self.assertTrue(seed_drag_fn["seed"]["layoutRunning"], msg="関数ドラッグの seed 窓を再現できていない")
            self.assertTrue(seed_drag_fn["seed"]["fnId"], msg="ドラッグ対象の関数ノードが取得できていない")
            self.assertEqual(len(seed_drag_fn["dragSamples"]), 5)
            self.assertFalse(any(sample["animationActive"] for sample in seed_drag_fn["dragSamples"]))
            self.assertLessEqual(
                max(sample["renderedDelta"] for sample in seed_drag_fn["dragSamples"]),
                2.0,
                msg=str(seed_drag_fn["dragSamples"]),
            )
            self.assertGreater(seed_drag_fn["fnMovedFromSeed"], 8.0)
            self.assertFalse(seed_drag_fn["afterDrag"]["animationActive"])
            self.assertTrue(seed_drag_fn["animationSeenAfterDrag"])
            self.assertTrue(seed_drag_fn["final"]["renderedMatchesCurrent"])
            self.assertLessEqual(seed_drag_fn["childCenterDriftFromFile"], 90.0)
            self.assertAlmostEqual(seed_drag_fn["seed"]["viewport"]["zoom"], seed_drag_fn["final"]["viewport"]["zoom"], delta=0.001)
            self.assertAlmostEqual(seed_drag_fn["seed"]["viewport"]["pan"]["x"], seed_drag_fn["final"]["viewport"]["pan"]["x"], delta=0.5)
            self.assertAlmostEqual(seed_drag_fn["seed"]["viewport"]["pan"]["y"], seed_drag_fn["final"]["viewport"]["pan"]["y"], delta=0.5)

            # --- drag 後に無選択化して同じファイルを再選択: 削除済み関数の旧 drag 座標を seed に使わない ---
            dragged_seed_reset = data["draggedFunctionSeedReset"]
            self.assertTrue(dragged_seed_reset["available"])
            self.assertTrue(dragged_seed_reset["reselectedSeed"]["layoutRunning"])
            self.assertGreater(dragged_seed_reset["minDraggedDistance"], 20.0, msg=str(dragged_seed_reset))
            self.assertTrue(dragged_seed_reset["final"]["renderedMatchesCurrent"])

            # --- seed 窓内で無選択化へ割り込み (Problem 2): マップも完全に無選択へ整定 ---
            # 修正前は詳細ペインだけ無選択になりマップはファイル選択のまま残った。
            seed_clear = data["seedInterruptClear"]
            self.assertTrue(
                seed_clear["interrupt"]["mid"]["layoutRunning"],
                msg="selectFile 直後にレイアウトが進行中でない (seed 窓を再現できていない)",
            )
            self.assertTrue(seed_clear["final"]["renderedMatchesCurrent"])
            self.assertEqual(
                seed_clear["final"]["currentSignature"],
                _signature(),
            )
            # マップ側も無選択へ整定: ファイル選択強調が外れ、関数ノードも消えていること。
            self.assertFalse(seed_clear["final"]["fileSelectedFile"])
            self.assertEqual(seed_clear["final"]["functionNodeCount"], 0)

            # --- ファイル選択 -> 選択解除の往復で、ファイル グループ中心を維持する ---
            center_stability = data["centerStability"]
            self.assertIsNotNone(center_stability["before"])
            self.assertIsNotNone(center_stability["selected"])
            self.assertIsNotNone(center_stability["cleared"])
            self.assertLess(center_stability["selectedDrift"], 2.0)
            self.assertLess(center_stability["clearedDrift"], 2.0)

            # --- 実マウス クリックで関数の位置補正 (Phase B) が効くこと ---
            # ノードの実タップは grab/free を発火する。これがドラッグ扱いされると
            # Phase B がスキップされ関数が seed のまま残る (修正前の不具合)。
            real_click = data["realClick"]
            self.assertTrue(real_click["available"])
            self.assertEqual(real_click["total"], len(file_a_functions))
            # 過半数の関数が初期配置 (seed) から移動していること。
            self.assertGreater(real_click["moved"], len(file_a_functions) // 2)

            # --- 右クリック非表示: 一般的な選択変更・背景クリックでは復活せず初期化で全復活 ---
            hide_persist = data["hidePersist"]
            # 非表示直後: ノードが消え、非表示集合とラベルに反映される。
            self.assertFalse(hide_persist["afterHide"]["fileCExists"])
            self.assertEqual(hide_persist["afterHide"]["hiddenBoxes"], ["src/file_c.c"])
            self.assertTrue(hide_persist["afterHide"]["noticeVisible"])
            # 背景クリック相当の無選択化では復活しない (要件どおり維持)。
            self.assertFalse(hide_persist["afterBgClear"]["fileCExists"])
            self.assertEqual(hide_persist["afterBgClear"]["hiddenBoxes"], ["src/file_c.c"])
            # 別ファイル選択でも復活しない (関連扱いに留まる)。
            self.assertFalse(hide_persist["afterOtherSelect"]["fileCExists"])
            self.assertEqual(hide_persist["afterOtherSelect"]["hiddenBoxes"], ["src/file_c.c"])
            # 初期化で全復活し、ラベルも消える。
            self.assertTrue(hide_persist["afterReset"]["fileCExists"])
            self.assertEqual(hide_persist["afterReset"]["hiddenBoxes"], [])
            self.assertFalse(hide_persist["afterReset"]["noticeVisible"])

            # --- 非表示ファイル自身の選択で復活し、元の位置近傍へ再表示 ---
            restore_select = data["hideRestoreBySelect"]
            self.assertTrue(restore_select["restored"]["fileCExists"])
            self.assertEqual(restore_select["restored"]["hiddenBoxes"], [])
            self.assertFalse(restore_select["restored"]["noticeVisible"])
            self.assertIsNotNone(restore_select["beforeHide"])
            self.assertIsNotNone(restore_select["restoreDrift"])
            # 元の位置近傍 (アンカー復元) へ戻ること。
            self.assertLess(restore_select["restoreDrift"], 2.0)

            # --- 非表示ファイルの関数選択で復活、ただし非循環の関連先では復活しない ---
            restore_fn = data["hideRestoreByFunction"]
            # a_main は b_entry を呼ぶが、関連先になっただけでは file_b は復活しない。
            self.assertFalse(restore_fn["afterRelated"]["fileBExists"])
            self.assertFalse(restore_fn["afterRelated"]["bEntryExists"])
            self.assertEqual(restore_fn["afterRelated"]["hiddenBoxes"], ["src/file_b.c"])
            # file_b 自身の関数 (b_entry) を選択すると復活する。
            self.assertTrue(restore_fn["afterOwn"]["fileBExists"])
            self.assertEqual(restore_fn["afterOwn"]["hiddenBoxes"], [])

            # --- 循環参照の例外: 循環関数選択で循環相手の所属ファイルを復活 ---
            restore_cycle = data["hideRestoreByCycle"]
            self.assertFalse(restore_cycle["afterHide"]["fileEExists"])
            self.assertEqual(restore_cycle["afterHide"]["hiddenBoxes"], ["src/file_e.c"])
            self.assertTrue(restore_cycle["afterCycleSelect"]["fileEExists"])
            self.assertTrue(restore_cycle["afterCycleSelect"]["eCycExists"])
            self.assertEqual(restore_cycle["afterCycleSelect"]["hiddenBoxes"], [])

            # --- 「非表示ファイルの再表示」ボタン: 選択を変えず全件復活 ---
            reveal_all = data["revealAll"]
            # ボタンとして押せる状態 (透過・hit test 無効ではない)。
            self.assertTrue(reveal_all["afterHide"]["noticeIsButton"])
            self.assertTrue(reveal_all["afterHide"]["noticeClickable"])
            self.assertTrue(reveal_all["afterHide"]["noticeVisible"])
            self.assertEqual(
                sorted(reveal_all["afterHide"]["hiddenBoxes"]),
                ["src/file_b.c", "src/file_c.c"],
            )
            self.assertFalse(reveal_all["afterHide"]["fileBExists"])
            self.assertFalse(reveal_all["afterHide"]["fileCExists"])
            # クリックで全件復活し、ラベルも消える。
            self.assertEqual(reveal_all["afterReveal"]["hiddenBoxes"], [])
            self.assertFalse(reveal_all["afterReveal"]["noticeVisible"])
            self.assertTrue(reveal_all["afterReveal"]["fileBExists"])
            self.assertTrue(reveal_all["afterReveal"]["fileCExists"])
            # 現在の選択状況に応じ、関連ファイルは通常表示、無関係ファイルは控えめ表示。
            self.assertFalse(reveal_all["afterReveal"]["fileBMuted"])
            self.assertTrue(reveal_all["afterReveal"]["fileCMuted"])
            # 選択状態 (file_a) は変わらない。
            self.assertTrue(reveal_all["afterReveal"]["selectedFileStillA"])
            self.assertEqual(
                reveal_all["afterReveal"]["currentSignature"],
                _signature(file="src/file_a.c"),
            )

            # --- 再表示時ちらつき防止: ミュート対象は生成直後 (Phase A 断面) からすでにミュート ---
            # 修正前は新規追加ノードが構造クラスのみ (通常表示) で生成され、ミュートが Phase C へ
            # 遅延していたため、再表示直後の 1 フレーム素の見た目が露出した。
            reveal_no_flash = data["revealMutedNoFlash"]
            self.assertEqual(reveal_no_flash["sample"]["hiddenBefore"], ["src/file_c.c"])
            self.assertTrue(reveal_no_flash["sample"]["fileCExists"])
            # 再表示同期 (Phase A) 完了直後のフレーム待機前断面で、すでにミュート済みであること。
            self.assertTrue(reveal_no_flash["sample"]["immediateMuted"])
            # 選択状態 (file_a) は変わらない。
            self.assertTrue(reveal_no_flash["sample"]["selectedStillA"])
            # 整定後もミュートのまま。
            self.assertTrue(reveal_no_flash["final"]["finalMuted"])
            self.assertEqual(reveal_no_flash["final"]["hiddenBoxes"], [])

            # --- seed 窓内で再表示に割り込み: 中止された関数レイアウトをやり直す ---
            # 非表示ファイルがある状態で表示中ファイルを選択し、seed の cola 計算中に再表示すると、
            # 進行中レイアウトは中止される。修正前は選択ファイルの関数が再レイアウトされず seed
            # 円形配置のまま残った。修正後は未整定の関数を再投入し Phase B をやり直す。
            seed_reveal = data["seedInterruptReveal"]
            self.assertTrue(seed_reveal["available"])
            self.assertTrue(
                seed_reveal["revealLayoutRunningBefore"],
                msg="再表示の時点でレイアウトが進行中でない (seed 窓を再現できていない)",
            )
            self.assertEqual(seed_reveal["total"], len(file_a_functions))
            self.assertEqual(seed_reveal["hiddenCount"], 0)
            self.assertTrue(seed_reveal["fileCRevealed"])
            self.assertTrue(seed_reveal["renderedMatchesCurrent"])
            self.assertTrue(seed_reveal["isReady"])
            # 過半数の関数が seed から移動している (レイアウトがやり直された)。
            self.assertGreater(seed_reveal["moved"], len(file_a_functions) // 2)

            # --- seed 窓内で別ファイルの非表示に割り込み: 同様に関数レイアウトをやり直す ---
            seed_hide = data["seedInterruptHide"]
            self.assertTrue(seed_hide["available"])
            self.assertTrue(
                seed_hide["hideLayoutRunningBefore"],
                msg="非表示の時点でレイアウトが進行中でない (seed 窓を再現できていない)",
            )
            self.assertEqual(seed_hide["total"], len(file_a_functions))
            self.assertTrue(seed_hide["fileBHidden"])
            self.assertTrue(seed_hide["renderedMatchesCurrent"])
            self.assertTrue(seed_hide["isReady"])
            self.assertGreater(seed_hide["moved"], len(file_a_functions) // 2)


def write_kinds_report(output_dir, with_groups=True):
    """7 種類の要素、4 つの範囲、4 種類の関係、中継のマクロ、親子のグループを持つレポートを作る。"""
    api, internal, core, other = "include/api.h", "include_internal/int.h", "libsrc/core.c", "libsrc/other.c"
    local = "libsrc/local.h"
    group_title = "<title>{}</title><sectiondef>{}</sectiondef>"
    documents = [
        file_xml(
            api,
            member_xml("function", "open_decl", "api_open", (api, 5), (core, 20, 29), (api, 5)),
            lines=[line_xml(12, "  int values[", ("API_MAX", "API_MAX"), "];")],
        ),
        file_xml(internal, member_xml("function", "abort_decl", "abort_at", (internal, 3), (other, 1, 4), (internal, 3))),
        file_xml(local, member_xml("define", "LOCAL_SIZE", "LOCAL_SIZE", (local, 1), (local, 1))),
        file_xml(
            core,
            member_xml(
                "function", "open_def", "api_open", (core, 20), (core, 20, 29),
                inner=references_xml(("helper", "helper"), ("API_ABORT", "API_ABORT"), ("mode_a", "MODE_A"),
                                     ("LOCAL_SIZE", "LOCAL_SIZE"), ("external", "printf"))
                + "<param><type>{} *</type></param><briefdescription><para>開きます。</para></briefdescription>".format(
                    ref_xml("structctx", "ctx")),
            ),
            member_xml("function", "helper", "helper", (core, 40), (core, 40, 44), static="yes",
                       inner=references_xml(("API_ABORT", "API_ABORT"), ("mode_a", "MODE_A"))),
            member_xml("variable", "table", "table", (core, 50), (core, 50, 53), static="yes",
                       inner="<type>const {}</type><initializer>{}</initializer>".format(
                           ref_xml("callback", "callback"), ref_xml("helper", "helper"))),
            member_xml("variable", "counter", "counter", (core, 55), (core, 55), inner="<type>int</type>"),
            member_xml("function", "external", "printf", ("", 1)).replace('<location file="" line="1"/>', ""),
        ),
        file_xml(other, member_xml("function", "abort_def", "abort_at", (other, 1), (other, 1, 4))),
        ("structctx.xml", compound_xml("struct", "structctx", "ctx", "<sectiondef>{}</sectiondef>".format(
            member_xml("variable", "ctx_mode", "mode", (api, 11), (api, 11), inner="<type>{}</type>".format(ref_xml("mode", "mode")))),
            (api, 10), (api, 10, 13))),
        ("structnode__a.xml", compound_xml("struct", "structnode__a", "ns::node_a", "<sectiondef>{}</sectiondef>".format(
            member_xml("variable", "a_b", "b", (other, 11), (other, 11), inner="<type>{} *</type>".format(ref_xml("structnode__b", "node_b")))),
            (other, 10), (other, 10, 12))),
        ("structnode__b.xml", compound_xml("struct", "structnode__b", "node_b", "<sectiondef>{}</sectiondef>".format(
            member_xml("variable", "b_a", "a", (other, 15), (other, 15), inner="<type>{} *</type>".format(ref_xml("structnode__a", "node_a")))),
            (other, 14), (other, 14, 16))),
    ]
    grouped = (
        member_xml("function", "open_decl", "api_open", (api, 5), (core, 20, 29), (api, 5))
        + member_xml("define", "API_MAX", "API_MAX", (api, 1), (api, 1))
        + member_xml("define", "API_ABORT", "API_ABORT", (api, 2), (api, 2),
                     inner="<initializer>{}(__FILE__)</initializer>".format(ref_xml("abort_decl", "abort_at")))
        + member_xml("enum", "mode", "mode", (api, 6), (api, 6, 8),
                     inner='<enumvalue id="mode_a"><name>MODE_A</name><initializer>= 1</initializer></enumvalue>'
                           '<enumvalue id="mode_b"><name>MODE_B</name></enumvalue>')
        + member_xml("typedef", "callback", "callback", (api, 9), (api, 9),
                     inner="<type>void(*</type><argsstring>)(void)</argsstring>")
    )
    if with_groups:
        documents += [
            ("group__TOP.xml", compound_xml("group", "group__TOP", "TOP", "<title>公開 API</title>"
                                            '<innergroup refid="group__CORE">x</innergroup><innergroup refid="group__EMPTY">x</innergroup>')),
            ("group__CORE.xml", compound_xml("group", "group__CORE", "CORE", '<innerclass refid="structctx">ctx</innerclass>'
                                             + group_title.format("中核", grouped))),
            ("group__EMPTY.xml", compound_xml("group", "group__EMPTY", "EMPTY", "<title>空</title>")),
        ]
    else:
        documents.append(("api__members_8h.xml", compound_xml("file", "api__members_8h", api, group_title.format("", grouped), api)))
    xml_dir = output_dir.parent / (output_dir.name + "-xml")
    xml_dir.mkdir()
    for name, content in documents:
        write_xml(xml_dir, name, content)
    with contextlib.redirect_stderr(io.StringIO()):
        data = generate_dependency_report.generate_report(
            xml_dir, output_dir, "kinds", None, "../../../{variant}/html/kinds", ["ja"]
        )
    return output_dir / "index.html", {row["name"]: row["id"] for row in data["elements"]}


ALL_KINDS = "function,macro,constant,variable,enum,type,alias"
ALL_SCOPES = "public,app,module,file"


@unittest.skipUnless(_node_binary(), "node が見つからないため Puppeteer テストをスキップ")
@unittest.skipUnless(_puppeteer_available(), "puppeteer が見つからないため Puppeteer テストをスキップ")
class ReportScreenTest(unittest.TestCase):
    """種類と範囲のボタン、グループ、凡例、詳細の欄を Puppeteer で検証する。"""

    maxDiff = None

    @classmethod
    def setUpClass(cls):
        temp_dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp_dir.cleanup)
        cls.report, cls.ids = write_kinds_report(Path(temp_dir.name) / "report")
        cls.report_without_groups, _ = write_kinds_report(Path(temp_dir.name) / "report2", with_groups=False)

    def _run_probe(self, script, *args):
        result = subprocess.run(
            [_node_binary(), str(script), *[str(arg) for arg in args]],
            capture_output=True, text=True, encoding="utf-8", timeout=180,
        )
        self.assertEqual(result.returncode, 0, msg="probe failed:\n{}\n{}".format(result.stdout, result.stderr))
        line = next((ln for ln in result.stdout.splitlines() if ln.startswith("RESULT ")), None)
        self.assertIsNotNone(line, msg="RESULT 行が見つからない:\n{}".format(result.stdout))
        data = json.loads(line[len("RESULT "):])
        self.assertEqual(data["pageErrors"], [], msg=str(data["pageErrors"]))
        return data

    def _names(self, ids):
        names = {element_id: name for name, element_id in self.ids.items()}
        return sorted(names.get(element_id, element_id) for element_id in ids)

    def _edges(self, edges):
        names = {element_id: name for name, element_id in self.ids.items()}
        return sorted(tuple(names[part] for part in edge.split("->")) for edge in edges)

    def test_kinds_and_scopes(self):
        data = self._run_probe(KINDS_PROBE_SCRIPT, self.report, json.dumps(self.ids))

        with self.subTest("最初は関数だけを表示する"):
            first = data["first"]
            self.assertEqual((first["kinds"], first["scopes"]), ("function", ALL_SCOPES))
            self.assertEqual(first["counts"], {
                "function": "3", "macro": "3", "constant": "1", "variable": "1", "enum": "1", "type": "3", "alias": "1",
                "public": "6", "app": "2", "module": "1", "file": "4",
            })
            self.assertEqual(first["metrics"], ["3 / 13 要素", "3 / 14 依存", "4 ファイル", "3 グループ", "1 循環グループ"])
            self.assertEqual(first["elementRows"], ["helper", "abort_at", "api_open"])
            self.assertEqual(first["fileRows"], [["libsrc/core.c", "2 (関数 2)"], ["libsrc/other.c", "1 (関数 1)"]])
            self.assertEqual(first["groupRows"], [["公開 API TOP", "0"], ["中核 CORE", "1 (関数 1)"]])
            self.assertEqual(first["hash"], "")

        with self.subTest("種類を押すと、一覧と箱と線が変わる"):
            macros = data["withMacros"]
            self.assertEqual(macros["metrics"][:2], ["6 / 13 要素", "5 / 14 依存"])
            self.assertEqual(macros["elementRows"], ["helper", "LOCAL_SIZE", "abort_at", "API_MAX", "API_ABORT", "api_open"])
            self.assertEqual(macros["kindCells"]["API_ABORT"], "マクロ (中継)")
            self.assertEqual(macros["fileRows"], [
                ["include/api.h", "2 (マクロ 2)"], ["libsrc/core.c", "2 (関数 2)"],
                ["libsrc/local.h", "1 (マクロ 1)"], ["libsrc/other.c", "1 (関数 1)"],
            ])
            self.assertEqual(macros["groupRows"], [["公開 API TOP", "0"], ["中核 CORE", "3 (関数 1、マクロ 2)"]])
            self.assertEqual(macros["stored"], {"kinds": "function,macro", "scopes": None, "box": None})
            self.assertIn("&kinds=function,macro&scopes=" + ALL_SCOPES, macros["hash"])

        with self.subTest("範囲を外すと、その範囲の要素が消える"):
            self.assertEqual(data["withoutFileScope"]["elementRows"], ["LOCAL_SIZE", "abort_at", "API_MAX", "API_ABORT", "api_open"])
            self.assertEqual(data["withoutFileScope"]["stored"]["scopes"], "public,app,module")

        with self.subTest("マクロを表示すると、直接の線がマクロを通る線に替わる"):
            hidden, shown, again = data["mapMacrosHidden"], data["mapMacrosShown"], data["mapMacrosHiddenAgain"]
            self.assertEqual(hidden["boxes"], ["libsrc/core.c", "libsrc/other.c"])
            self.assertEqual(hidden["boxEdges"], [["libsrc/core.c", "libsrc/other.c", "2"]])
            self.assertEqual(self._names(hidden["elements"]), ["abort_at", "api_open", "helper"])
            self.assertEqual(self._edges(hidden["elementEdges"]), [("api_open", "abort_at"), ("api_open", "helper"), ("helper", "abort_at")])
            self.assertEqual(shown["boxes"], ["include/api.h", "libsrc/core.c", "libsrc/local.h", "libsrc/other.c"])
            self.assertEqual(self._names(shown["elements"]), ["API_ABORT", "LOCAL_SIZE", "api_open", "helper"])
            self.assertEqual(self._edges(shown["elementEdges"]), [
                ("api_open", "API_ABORT"), ("api_open", "LOCAL_SIZE"), ("api_open", "helper"), ("helper", "API_ABORT")])
            self.assertEqual(shown["relayLabel"], "⇢ API_ABORT")
            for key in ("boxes", "boxEdges", "elements", "elementEdges"):
                self.assertEqual(again[key], hidden[key], msg=key)

        with self.subTest("1 つも押していないときの案内"):
            message = "表示する要素がありません。種類と範囲のボタンを確認してください。"
            self.assertEqual(data["nothingShown"]["listMessages"], [message] * 3)
            self.assertEqual(data["nothingShown"]["mapMessage"], message)
            self.assertEqual(data["nothingShown"]["boxes"], [])
            self.assertEqual(data["shownAgain"]["boxes"], ["libsrc/core.c", "libsrc/other.c"])
            self.assertEqual(data["shownAgain"]["mapMessage"], "")

        with self.subTest("開き直すと、前回の選択に戻る"):
            self.assertEqual(data["reopened"]["kinds"], "function,enum,type")
            self.assertEqual(data["reopened"]["scopes"], "public,app,file")
            self.assertEqual(data["reopened"]["box"], "group")

        with self.subTest("URL の表示条件を優先し、ボタンを押すまで保存しない"):
            self.assertEqual((data["fromUrl"]["kinds"], data["fromUrl"]["scopes"], data["fromUrl"]["box"]), ("macro", "public", "file"))
            self.assertEqual(data["fromUrl"]["stored"], {"kinds": "function,enum,type", "scopes": "public,app,file", "box": "group"})
            self.assertEqual(data["afterUrlClick"]["stored"], {"kinds": "macro,alias", "scopes": "public,app,file", "box": "group"})
            self.assertEqual(data["unknownValues"]["kinds"], "function")
            self.assertEqual(data["unknownValues"]["scopes"], "public")

        with self.subTest("変更前の URL では、何も選択しない"):
            self.assertEqual(data["oldUrl"]["selection"], ["", "", "", ""])
            self.assertEqual(data["oldUrl"]["activePanel"], "elementListPanel")

        with self.subTest("選択中の要素は、種類を隠してもマップに残る"):
            kept = data["selectedKindHidden"]
            self.assertIn(self.ids["API_ABORT"], kept["elements"])
            self.assertEqual(self._edges(kept["elementEdges"]), [
                ("API_ABORT", "abort_at"), ("api_open", "API_ABORT"), ("api_open", "abort_at"), ("api_open", "helper"),
                ("helper", "API_ABORT"), ("helper", "abort_at")])
            self.assertEqual(kept["notice"], "選択中の要素は、表示条件に合いません。")
            self.assertIn("include/api.h", kept["boxes"])
            self.assertEqual(data["selectedKindShown"]["notice"], "")
            row = data["hiddenRow"]
            self.assertEqual(row["notice"], "現在の表示条件では、選択中の行は非表示です。")
            self.assertEqual((row["afterClear"]["kinds"], row["afterClear"]["notice"]), ("function,macro", ""))
            self.assertEqual(row["afterClear"]["selectedRow"], "API_ABORT")

        with self.subTest("範囲の枠線、選択の輪郭線、関係の線、種類の形"):
            styles = data["styles"]
            self.assertEqual(styles["borders"], {"public": 5, "app": 3, "module": 2, "file": 1})
            self.assertEqual(styles["outline"], {"width": 3, "offset": 3})
            self.assertEqual(styles["outlineOfOthers"], 0)
            self.assertEqual(styles["relations"], {
                "call": ["solid", "none", "triangle"], "use": ["dashed", "triangle", "none"],
                "contain": ["solid", "diamond", "none"], "define": ["dotted", "triangle", "none"],
                "relay": ["dashed", "none", "triangle"],
            })
            self.assertEqual(styles["shapes"], {
                "function": "ellipse", "macro": "hexagon", "constant": "rectangle", "variable": "round-rectangle",
                "enum": "octagon", "type": "barrel", "alias": "rhomboid",
            })
            self.assertEqual(styles["cycleColor"], styles["dangerColor"])

        with self.subTest("画面から保存した CSV は、生成した CSV と同じになる"):
            for base_name in ("elements", "edges", "groups", "files"):
                generated = (self.report.parent / "dependency-{}.csv".format(base_name)).read_bytes().decode("utf-8")
                self.assertEqual(data["csv"][base_name], generated, msg=base_name)

    def test_groups(self):
        data = self._run_probe(GROUPS_PROBE_SCRIPT, self.report, self.report_without_groups, json.dumps(self.ids))

        with self.subTest("分け方の切り替えで箱が入れ替わる"):
            self.assertEqual(data["fileMode"]["boxes"], ["include/api.h", "libsrc/core.c", "libsrc/local.h", "libsrc/other.c"])
            mode = data["groupMode"]
            # 要素のない親は表示し、要素も子孫の要素もないグループは表示しない。属さない要素はファイルの箱に入る。
            self.assertEqual(mode["boxes"], ["group__CORE", "group__TOP", "libsrc/core.c", "libsrc/local.h", "libsrc/other.c"])
            self.assertEqual(mode["parentEdges"], [["group__TOP", "group__CORE"]])
            self.assertEqual(mode["parentEdgeStyle"], {"line-style": "dashed", "target-arrow-shape": "none", "width": 4})
            self.assertEqual(mode["boxShapes"]["group__CORE"], "round-rectangle")
            self.assertEqual(mode["labels"]["group__CORE"], "中核")
            self.assertEqual(mode["stored"], "group")
            self.assertEqual(sum(int(edge[2]) for edge in mode["boxEdges"]), 6)

        with self.subTest("要素の選択を維持し、箱の選択は同じ箱があるときだけ維持する"):
            self.assertEqual(data["elementKept"]["selection"][0], self.ids["api_open"])
            self.assertEqual(data["elementKept"]["parent"], "group__CORE")
            self.assertEqual(data["boxKept"]["selection"][1], "libsrc/core.c")
            self.assertEqual(data["boxCleared"]["selection"], ["", "", "", ""])
            self.assertEqual(data["edgeCleared"]["selection"], ["", "", "", ""])

        with self.subTest("一覧で選択してマップへ移ると、分け方が変わる"):
            self.assertEqual(data["fromGroupList"]["box"], "group")
            self.assertEqual(data["fromGroupList"]["selection"][2], "group__CORE")
            self.assertEqual(self._names(data["fromGroupList"]["elements"]), ["API_ABORT", "API_MAX", "api_open", "callback", "ctx", "mode"])
            self.assertEqual(data["fromFileList"]["box"], "file")
            self.assertEqual(data["fromFileList"]["selection"][1], "include/api.h")
            # 自動で切り替えた分け方は保存しない。
            self.assertEqual(data["fromFileList"]["stored"], "group")

        with self.subTest("グループの詳細と、右クリックのメニュー"):
            detail = data["groupDetail"]
            self.assertEqual(detail["title"], "中核")
            self.assertEqual(detail["items"]["親のグループ"], "公開 API")
            self.assertEqual(detail["items"]["グループ名"], "CORE")
            self.assertEqual(detail["items"]["要素"], "6 (関数 1、マクロ 2、enum 1、型 1、型の別名 1)")
            self.assertEqual(detail["items"]["リンク"], "Doxygen")
            self.assertEqual(detail["sections"], ["ファイル", "関数", "マクロ", "enum", "型", "型の別名"])
            self.assertEqual(data["parentDetail"]["items"]["子のグループ"], "中核、空")
            self.assertEqual(data["menuLabels"], {"group": "このグループを非表示", "file": "このファイルを非表示"})
            self.assertEqual(data["hidden"]["boxes"], ["group__TOP", "libsrc/core.c", "libsrc/local.h", "libsrc/other.c"])
            self.assertEqual(data["hidden"]["button"], "非表示の箱の再表示")
            self.assertIn("group__CORE", data["revealed"]["boxes"])

        with self.subTest("箱の間の線の詳細"):
            self.assertEqual(data["edgeDetail"]["title"], "箱の間の依存")
            self.assertEqual(data["edgeDetail"]["items"]["件数"], "3 (使用 3)")
            self.assertEqual(data["edgeDetail"]["sections"], ["使用"])

        with self.subTest("グループがないレポート"):
            without = data["withoutGroups"]
            self.assertTrue(without["groupButtonDisabled"])
            self.assertEqual(without["box"], "file")
            self.assertEqual(without["listMessage"], "グループはありません。")
            self.assertEqual(without["stored"], "group")

    def test_legend(self):
        data = self._run_probe(LEGEND_PROBE_SCRIPT, self.report)

        self.assertTrue(data["initial"]["hidden"])
        opened = data["opened"]
        self.assertFalse(opened["hidden"])
        self.assertEqual(opened["pressed"], "true")
        # マップの右上に開く。
        self.assertAlmostEqual(opened["rect"]["right"], opened["map"]["right"] - 10, delta=1)
        self.assertAlmostEqual(opened["rect"]["top"], opened["map"]["top"] + 10, delta=1)
        self.assertEqual(opened["headings"], [
            "要素の種類", "関数の色 (呼び出しの分類)", "循環", "影響しうる範囲 (枠線の太さ)",
            "要素の間の線 (左が使う側)", "箱の間の線 (左が使う側、数字は件数)", "そのほか"])
        self.assertEqual(opened["lines"], [
            ["呼び出し (矢印は呼び出し先)", "none", "triangle"],
            ["使用 (矢印は使う側)", "triangle", "none"],
            ["内包 (ひし形は使う側)", "diamond", "none"],
            ["定義 (矢印は使う側)", "triangle", "none"],
            ["中継のマクロの使用 (矢印はマクロ)", "none", "triangle"],
            ["3呼び出し (中継のマクロの使用を含む)", "none", "triangle"],
            ["3呼び出し以外 (矢印は使う側)", "triangle", "none"],
            ["グループの親子", "none", "none"],
        ])
        self.assertEqual(opened["itemCount"], opened["figureCount"])
        self.assertEqual(opened["scopeWidths"], ["1", "2", "3", "5"])
        self.assertAlmostEqual(data["dragged"]["rect"]["left"], opened["rect"]["left"] - 200, delta=1)
        self.assertAlmostEqual(data["dragged"]["rect"]["top"], opened["rect"]["top"] + 50, delta=1)
        for name in ("draggedOutTopLeft", "draggedOutBottomRight", "afterResize"):
            rect, window = data[name]["rect"], data[name]["window"]
            self.assertGreaterEqual(rect["left"], 0, msg=name)
            self.assertGreaterEqual(rect["top"], 0, msg=name)
            self.assertLessEqual(rect["right"], window["width"], msg=name)
            self.assertLessEqual(rect["bottom"], window["height"], msg=name)
        self.assertEqual(data["collapsed"]["bodyHeight"], 0)
        self.assertEqual(data["collapsed"]["expanded"], "false")
        self.assertGreater(data["expandedAgain"]["bodyHeight"], 0)
        self.assertNotEqual(data["dark"]["macroFill"], data["light"]["macroFill"])
        self.assertEqual((data["light"]["macroFill"], data["dark"]["macroFill"]), ("#ccfbf1", "#134e4a"))
        for theme in ("light", "dark"):
            with self.subTest("件数の文字のコントラスト比", theme=theme):
                self.assertEqual(data[theme]["countText"], "3")
                self.assertGreaterEqual(_contrast_ratio(data[theme]["countFill"], data[theme]["countBackground"]), 4.5)
        self.assertTrue(data["closed"]["hidden"])

    def test_element_detail(self):
        data = self._run_probe(ELEMENT_DETAIL_PROBE_SCRIPT, self.report, json.dumps(self.ids))
        common = ["種類", "範囲", "level", "深さ", "使用元", "間接使用元", "影響ファイル"]
        place = ["領域", "ファイル", "行", "static", "リンク"]
        expected_items = {
            "api_open": common + ["呼び出しの分類", "呼び出し種別", "グループ"] + place,
            "helper": common + ["呼び出しの分類", "呼び出し種別"] + place,
            "API_ABORT": common + ["グループ"] + place,
            "table": common + place,
            "counter": common + place,
            "mode": common + ["グループ"] + place,
            "ctx": common + ["グループ"] + place,
            "callback": common + ["グループ"] + place,
        }
        for name, items in expected_items.items():
            with self.subTest(name=name):
                self.assertEqual(list(data["elements"][name]["items"]), items)
        items = {name: value["items"] for name, value in data["elements"].items()}
        self.assertEqual(
            {name: values["種類"] for name, values in items.items()},
            {"api_open": "関数", "helper": "関数", "API_ABORT": "マクロ (中継)", "table": "定数", "counter": "変数",
             "mode": "enum", "ctx": "struct", "callback": "型の別名", "node_a": "struct"},
        )
        self.assertEqual(items["api_open"]["範囲"], "公開 (宣言: include/api.h)")
        self.assertEqual(items["helper"]["範囲"], "ファイル内")
        self.assertEqual((items["mode"]["使用元"], items["mode"]["深さ"]), ("3", "0"))
        self.assertEqual(items["node_a"]["全体の名前"], "ns::node_a")
        self.assertEqual({values["リンク"] for values in items.values()}, {"Page / Doxygen / Source"})
        page = "../../../ja/html/kinds/Files/"
        self.assertEqual(
            {name: data["elements"][name]["pageHref"] for name in ("API_ABORT", "ctx", "node_a")},
            {"API_ABORT": page + "include/api.h.html#api_abort", "ctx": page + "include/api.h.html#ctx",
             "node_a": page + "libsrc/other.c.html#nsnode_a"},
        )

        sections = {name: value["sections"] for name, value in data["elements"].items()}
        with self.subTest("関係の種類ごとの一覧 (すべての種類を表示)"):
            self.assertEqual(sections["api_open"], {
                "使用先 (呼び出し)": ["helper"],
                "使用先 (使用)": ["API_ABORT", "ctx", "mode", "LOCAL_SIZE"],
                "呼び出し先 (外部)": ["printf"],
                "使用元": [],
            })
            self.assertEqual(sections["table"], {"使用先 (使用)": ["callback"], "使用先 (定義)": ["helper"], "使用元": []})
            self.assertEqual(sections["ctx"], {"使用先 (内包)": ["mode"], "使用先 (定義)": ["API_MAX"], "使用元 (使用)": ["api_open"]})
            self.assertEqual(sections["node_a"], {
                "使用先 (内包)": ["node_b"], "使用元 (内包)": ["node_b"], "循環グループ": ["node_a", "node_b"]})

        with self.subTest("enum の値ごとの使用元と、中継の一覧は、表示条件によらない"):
            for view in ("elements", "functionsOnly"):
                self.assertEqual(data[view]["mode"]["values"], [["MODE_A = 1", ["api_open", "helper"]], ["MODE_B", []]], msg=view)
            relay = data["functionsOnly"]["API_ABORT"]["sections"]
            self.assertEqual(relay["中継 (このマクロを通って呼び出している関数)"], ["api_open", "helper"])
            self.assertEqual(relay["中継 (呼び出される関数)"], ["abort_at"])

        with self.subTest("マクロを隠すと、マクロの先を直接の使用先とし、隠した要素の数を示す"):
            only = data["functionsOnly"]["api_open"]
            self.assertEqual(only["sections"]["使用先 (呼び出し)"], ["helper", "abort_at"])
            self.assertEqual(only["hiddenNotes"], ["ほかに、非表示の要素が 4 個 (マクロ 2、enum 1、型 1)"])
            self.assertEqual(data["functionsOnly"]["counter"]["hiddenNotes"], [])

        with self.subTest("詳細の要素、ファイル、グループを押すと、選択が移る"):
            self.assertEqual(data["clickElement"], {"selection": [self.ids["helper"], "libsrc/core.c", "", ""], "panel": "elementListPanel"})
            self.assertEqual(data["clickGroup"], {"selection": ["", "", "group__CORE", ""], "panel": "groupListPanel"})
            self.assertEqual(data["clickFile"], {"selection": ["", "libsrc/core.c", "", ""], "panel": "fileListPanel"})

        with self.subTest("値ごとの使用元をコピーすると、字下げした一覧になる"):
            self.assertIn("\n## 値\n\n- MODE_A = 1 使用元 2\n  - [api_open](", data["enumCopy"])
            self.assertIn("\n- MODE_B 使用元 0\n", data["enumCopy"])

    def _generate_grid_report(self, temp_dir):
        """300 個を超える要素を表示する選択を、確かめるためのレポートを作る。"""
        def function(name, path, line, *targets, **attributes):
            return member_xml("function", name, name, (path, line), (path, line, line + 1),
                              inner=references_xml(*[(target, target) for target in targets]), **attributes)

        def macro(name, path, line, *targets):
            references = "".join(ref_xml(target, target) for target in targets)
            return member_xml("define", name, name, (path, line), (path, line), inner="<initializer>{}</initializer>".format(references))

        hub = "libsrc/hub.c"
        documents = [
            file_xml(hub, *[function(name, hub, line) for line, name in ((1, "many"), (5, "second"), (9, "few"), (13, "whole"))]),
            file_xml("libsrc/huge.c", *[function("huge_{:03d}".format(i), "libsrc/huge.c", i * 3 + 1, static="yes") for i in range(310)]),
            file_xml("libsrc/enums.c", member_xml("enum", "mode", "mode", ("include_internal/mode.h", 1), ("libsrc/enums.c", 1, 2),
                                                 inner='<enumvalue id="mode_a"><name>MODE_A</name></enumvalue>')),
        ]
        for index in range(8):
            path = "libsrc/lonely_{}.c".format(index)
            documents.append(file_xml(path, function("lonely_{}".format(index), path, 1, *(["mode_a"] if index == 3 else []))))
        # 使用元の数は、many が 328、second が 318、few が 299 になる。few を選ぶと、自分を含めて
        # ちょうど 300 個になる。マクロを隠すと、many の使用元は関数の 288 個だけになる。
        # whole の使用元は、user_0.c のすべての要素である。
        grouped = {}
        for file_index in range(4):
            whole = ["whole"] if file_index == 0 else []
            path = "libsrc/user_{}.c".format(file_index)
            functions = []
            for i in range(72):
                name = "user_{}_{:02d}".format(file_index, i)
                if file_index == 3 and i >= 70:
                    # 名前が長く、要素が 1 個だけの箱。名前の幅の分も離して並べることを確かめる。
                    long_path = "libsrc/file_with_a_name_much_wider_than_the_box_{}.c".format(i)
                    documents.append(file_xml(long_path, function(name, long_path, 1, "many", "second", "few")))
                    continue
                functions.append(function(name, path, i * 3 + 100, "many", "second", "few", *whole))
            macros = []
            for i in range(10):
                number = file_index * 10 + i
                targets = ["many"] + (["second"] if number < 30 else []) + (["few"] if number < 11 else []) + whole
                macros.append(macro("USER_{}_{}".format(file_index, i), path, i + 1, *targets))
            documents.append(file_xml(path, *functions, *macros))
            grouped[file_index] = "".join(functions)
        for group_id, title, members, child in (
            ("group__PARENT", "親", grouped[1], '<innergroup refid="group__CHILD">x</innergroup>'),
            ("group__CHILD", "子", grouped[0], ""),
        ):
            inner = "<title>{}</title>{}<sectiondef>{}</sectiondef>".format(title, child, members)
            documents.append((group_id + ".xml", compound_xml("group", group_id, group_id[7:], inner)))
        xml_dir, output_dir = temp_dir / "xml", temp_dir / "report"
        xml_dir.mkdir()
        for name, content in documents:
            write_xml(xml_dir, name, content)
        generate_dependency_report.generate_report(xml_dir, output_dir, "grid")
        return output_dir / "index.html"

    def test_grid_layout_for_many_elements(self):
        """要素が 300 個を超えると、要素を箱ごとに並べ、箱を重ならないように並べ直す。解除すると元へ戻す。"""
        with tempfile.TemporaryDirectory() as temp_dir_text:
            index_html = self._generate_grid_report(Path(temp_dir_text))
            data = self._run_probe(LARGE_LAYOUT_PROBE_SCRIPT, index_html, "--grid")

        def assert_packed(state, element_count, box_count, expanded_count):
            """配置の計算をせず、要素も、名前を含む箱も重ならず、全体がマップに近い形になっている。"""
            self.assertEqual(state["layoutRuns"], 0, msg=str(state))
            self.assertEqual(
                (state["elementCount"], state["boxCount"], state["expandedCount"]),
                (element_count, box_count, expanded_count), msg=str(state),
            )
            self.assertEqual((state["boxOverlaps"], state["elementOverlaps"], state["outsideElements"]), ([], 0, 0), msg=str(state))
            self.assertEqual(state["closeBoxes"], [], msg=str(state))
            self.assertGreater(state["aspect"], 0.6, msg=str(state))
            self.assertLess(state["aspect"], 1.7, msg=str(state))
            # 全体を画面に収めたときに、箱の名前を読み取れる大きさで表示する。
            self.assertEqual(len(state["labelSizes"]), 1, msg=str(state))
            self.assertGreaterEqual(state["fittedLabelSize"], 8.5, msg=str(state))

        self.assertEqual(data["gridElementCount"], 300)
        with self.subTest("300 個を超える要素の選択"):
            assert_packed(data["many"], 329, 16, 7)
            self.assertEqual(data["many"]["gridBoxes"], ["libsrc/user_{}.c".format(index) for index in range(4)])
            self.assertTrue(data["many"]["viewportKept"])
            self.assertGreater(data["many"]["moved"], 100)
        with self.subTest("続けて別の要素を選ぶと、もう一度並べ直す"):
            assert_packed(data["second"], 319, 16, 7)
        with self.subTest("箱を動かした後のレイアウト再実行"):
            self.assertGreater(data["draggedDistance"], 50)
            assert_packed(data["relayout"], 319, 16, 7)
            self.assertLess(data["relayout"]["moved"], 0.5)
        with self.subTest("解除すると、最初に並べ直す前の位置へ戻る"):
            self.assertLess(data["cleared"]["moved"], 0.5)
            self.assertEqual((data["cleared"]["elementCount"], data["cleared"]["collapsedLabelSizes"]), (0, [11]))
        with self.subTest("300 個以下の要素を選ぶと、元の位置で配置を計算する"):
            few = data["few"]
            self.assertEqual((few["elementCount"], few["layoutRuns"], few["labelSizes"]), (300, 1, [12]), msg=str(few))
            self.assertLess(few["moved"], 1)
            self.assertEqual(few["gridBoxes"], [])
            self.assertLess(data["fewCleared"]["moved"], 0.5)
            # 選択の前後で要素が変わらない箱も、格子状のままにせず、配置を計算する。
            whole = data["whole"]
            self.assertEqual((whole["elementCount"], whole["layoutRuns"], whole["gridBoxes"]), (83, 1, []), msg=str(whole))
            self.assertLess(whole["moved"], 1)
        with self.subTest("300 個を超える要素がある箱の選択"):
            assert_packed(data["huge"], 310, 16, 1)
            self.assertLess(data["hugeCleared"]["moved"], 0.5)
        with self.subTest("種類のボタンで、300 個を超えたままの場合"):
            assert_packed(data["withEnum"], 329, 17, 7)
            self.assertLess(data["enumCleared"]["moved"], 0.5)
            # 並べ直している間に現れた箱は、線でつながる箱の元の位置の近くの、ほかの箱と重ならない場所に置く。
            self.assertLess(data["enumCleared"]["newBoxDistance"], 400)
            self.assertEqual([pair for pair in data["enumCleared"]["boxOverlaps"] if "libsrc/enums.c" in pair], [])
        with self.subTest("種類のボタンで 300 個以下になると、元の位置へ戻してから配置を計算する"):
            without = data["withoutMacro"]
            self.assertEqual((without["elementCount"], without["layoutRuns"]), (289, 2), msg=str(without))
            # 箱が元の位置にそろうのは、2 回の計算 (箱の中の要素、箱の配置) が終わる前である。
            self.assertTrue(without["passedHome"], msg=str(without))
            self.assertLess(without["runsAtHome"], 2, msg=str(without))
            self.assertEqual(without["labelSizes"], [12])
        with self.subTest("種類のボタンで 300 個を超えた場合"):
            assert_packed(data["withMacro"], 329, 17, 7)
            self.assertLess(data["withMacroCleared"]["moved"], 0.5)
        with self.subTest("途中で割り込んでも、覚えた位置を保つ"):
            for name, state in data["interrupts"].items():
                self.assertLess(state["moved"], 1, msg=name)
                self.assertEqual(state.get("closeBoxes", []), [], msg=name)
            self.assertTrue(data["interrupts"]["tapWhilePacking"]["tapped"])
            self.assertGreater(data["interrupts"]["packWhileMoving"]["movedFromBase"], 1)
        with self.subTest("ほかのタブでの解除と、箱の非表示"):
            self.assertLess(data["clearedInList"]["moved"], 0.5)
            assert_packed(data["revealed"], 329, 17, 7)
            self.assertEqual(data["revealedAfterClear"]["boxCount"], 17)
            self.assertLess(data["revealedAfterClear"]["moved"], 0.5)
        with self.subTest("分け方の切り替えと初期化では、前の位置を持ち越さない"):
            # 親と子のグループの箱も、互いに含まれず、重ならない。
            assert_packed(data["grouped"], 329, 19, 9)
            self.assertLess(data["groupedCleared"]["moved"], 0.5)
            assert_packed(data["backToFile"], 329, 17, 7)
            self.assertLess(data["reset"]["moved"], 0.5)
            self.assertEqual(data["reset"]["collapsedLabelSizes"], [11])

    def _generate_arrow_report(self, temp_dir, relay="relay"):
        """4 種類の関係、中継のマクロ、種類が混ざる循環と、呼び出しとそれ以外が混ざる箱の組があるレポートを作る。

        relay は、中継のマクロの名前である。
        """
        def function(name, path, line, *targets):
            return member_xml("function", name, name, (path, line), (path, line, line + 1),
                              inner=references_xml(*[(target, target) for target in targets]))

        def macro(name, path, line, *targets):
            return member_xml("define", name, name, (path, line), (path, line), inner="<initializer>{}</initializer>".format(
                "".join(ref_xml(target, target) for target in targets)))

        def constant(name, path, line, *targets, **attributes):
            return member_xml("variable", name, name, (path, line), (path, line, line + 1), **attributes,
                              inner="<type>const int</type><initializer>{}</initializer>".format(
                                  "".join(ref_xml(target, target) for target in targets)))

        # src/a.c と src/b.h の間には、a.c から b.h への呼び出しと使用、b.h から a.c への使用がある。
        # src/d.c から src/b.h へは、中継のマクロの使用だけがある。
        a, b, c, d = "src/a.c", "src/b.h", "src/c.c", "src/d.c"
        documents = [
            file_xml(a, function("user", a, 1, "callee", "limit", relay), function("caller", a, 5, "callee"),
                     constant("a_limit", a, 9)),
            file_xml(b, function("callee", b, 1, "a_limit"), macro("limit", b, 5), macro(relay, b, 6, "deep"),
                     member_xml("enum", "mode", "mode", (b, 7), (b, 7, 8))),
            file_xml(d, function("remote", d, 1, relay)),
            file_xml(c, function("deep", c, 1, "limit"), constant("table", c, 5, "deep"), constant("sizes", c, 25, "limit"),
                     # 循環の中に、呼び出し、使用、定義が混ざる。
                     function("loop_a", c, 11, "loop_b"), function("loop_b", c, 14, "loop_table"), constant("loop_table", c, 17, "loop_a")),
            ("structrecord.xml", compound_xml("struct", "record", "record", "<sectiondef>{}</sectiondef>".format(
                member_xml("variable", "record_mode", "mode", (c, 21), (c, 21), inner="<type>{}</type>".format(ref_xml("mode", "mode")))),
                (c, 20), (c, 20, 22))),
        ]
        xml_dir, output_dir = temp_dir / "xml", temp_dir / "report"
        xml_dir.mkdir()
        for name, content in documents:
            write_xml(xml_dir, name, content)
        generate_dependency_report.generate_report(xml_dir, output_dir, "arrow")
        return output_dir / "index.html"

    def test_arrow_directions(self):
        """呼び出しは呼び出し先へ、それ以外は宣言から使う側へ矢印を向ける。"""
        with tempfile.TemporaryDirectory() as temp_dir_text:
            data = self._run_probe(ARROW_PROBE_SCRIPT, self._generate_arrow_report(Path(temp_dir_text)))

        def svg_arrows(edges):
            return sorted([*edge[:3], edge[4] != "none", edge[5] != "none"] for edge in edges)

        a, b, c, d = "src/a.c", "src/b.h", "src/c.c", "src/d.c"
        call, use = ["solid", "none", "triangle"], ["dashed", "triangle", "none"]
        relay, define, contain = ["dashed", "none", "triangle"], ["dotted", "triangle", "none"], ["solid", "diamond", "none"]
        with self.subTest("箱の間の線は、呼び出しとそれ以外で分ける"):
            # 中継のマクロの使用は、呼び出しの線に入る。
            box_edges = [
                [a, b, "1", *use], [a, b, "3", *call], [b, a, "1", *use], [b, c, "1", *call], [c, b, "3", *use], [d, b, "1", *call]]
            self.assertEqual(data["boxEdges"], box_edges)
            # 3 桁の件数の文字と、その地の幅より離れる。
            self.assertGreater(data["labelDistance"], 21)
            for scope in ("full", "viewport"):
                self.assertEqual(data["boxSvg"][scope]["edges"], svg_arrows(box_edges), msg=scope)
                self.assertEqual(data["boxSvg"][scope]["paths"], len(box_edges), msg=scope)
                self.assertTrue(data["boxSvg"][scope]["isPlaced"], msg=scope)
        with self.subTest("関数だけの表示では、呼び出しの線だけになる"):
            self.assertEqual(data["functionsOnly"], [[a, b, "2", *call], [a, c, "1", *call], [d, c, "1", *call]])
        with self.subTest("配置の計算には、線を分ける前と同じ 1 本の線を使う"):
            self.assertEqual(data["layoutEdges"], [[a, b, 4], [b, a, 1], [b, c, 1], [c, b, 3], [d, b, 1]])
        with self.subTest("分けた線のどちらを押しても、URL から開いても、2 つの箱の間の依存を選択する"):
            for name, state in (("call", data["taps"]["call"]), ("others", data["taps"]["others"]), ("fromUrl", data["fromUrl"])):
                self.assertEqual((state["selected"], state["muted"]), (["1", "3"], 4), msg=name)
                self.assertEqual(state["detail"], ["src/a.c src", "src/b.h src", "4 (呼び出し 2、使用 2)"], msg=name)
                self.assertEqual(state["sections"], {
                    "呼び出し": ["caller -> callee", "user -> callee"], "使用": ["limit -> user", "user -> relay"]}, msg=name)
                self.assertTrue(state["hash"].endswith("&edge=src%2Fa.c~src%2Fb.h"), msg=state["hash"])
                self.assertEqual(state["sameColors"], state["total"], msg=name)
            self.assertEqual(data["dark"]["sameColors"], data["dark"]["total"])
        with self.subTest("詳細の欄とコピーした文の要素の組は、マップの矢印と同じ向きになる"):
            self.assertEqual(data["fromUrl"]["copied"], ["caller -> callee", "user -> callee", "limit -> user", "user -> relay"])
            self.assertEqual(data["othersOnly"]["detail"][2], "3 (使用 1、内包 1、定義 1)")
            self.assertEqual(data["othersOnly"]["sections"], {
                "使用": ["limit -> deep"], "内包": ["record ◆- mode"], "定義": ["limit -> sizes"]})
            self.assertEqual(data["othersOnly"]["copied"], ["limit -> deep", "record ◆- mode", "limit -> sizes"])
        with self.subTest("要素の間の線"):
            expected = {
                "user": [["user", "callee", "", *call], ["user", "limit", "", *use], ["user", "relay", "", *relay]],
                "relay": [["relay", "deep", "", *call], ["remote", "relay", "", *relay], ["user", "relay", "", *relay]],
                "table": [["table", "deep", "", *define]],
                "record": [["record", "mode", "", *contain]],
                "loop_a": [
                    ["loop_a", "loop_b", "", *call], ["loop_b", "loop_table", "", *use], ["loop_table", "loop_a", "", *define]],
            }
            for element, edges in expected.items():
                self.assertEqual(data["elementEdges"][element], edges, msg=element)
                self.assertEqual(data["elementSvg"][element], svg_arrows(edges), msg=element)
        with self.subTest("マクロを隠すと、呼び出し先への線になる"):
            self.assertEqual(data["macrosHidden"], [["user", "callee", "", *call], ["user", "deep", "", *call]])

    def _assert_svg_matches(self, data, name):
        """4 つの状態と 2 つの範囲で、保存した SVG が PNG と一致することを確かめる。"""
        self.assertEqual(list(data["states"]), ["none", "selected", "zoomed", "dark"])
        for state, scopes in data["states"].items():
            for scope, compared in scopes.items():
                with self.subTest("SVG と PNG の一致", state=state, scope=scope):
                    file_name = "dependency-map-{}-{}".format(name, scope)
                    self.assertEqual(compared["names"], [file_name + ".png", file_name + ".svg"])
                    self.assertEqual(compared["sizes"][0], compared["sizes"][1])
                    self.assertGreater(compared["paintedRatio"], 0.01)
                    # 縁をなめらかにする処理の差だけを許す。
                    self.assertLessEqual(compared["differentRatio"], 0.002)
                    self.assertEqual(compared["miterLimits"][0], compared["miterLimits"][1])
                    self.assertEqual(compared["repeatedPaths"], 0)
        # SVG を作った後も、画面と PNG は変わらない。
        self.assertTrue(data["isScreenKept"])

    def test_svg_matches_screen(self):
        """保存した SVG は、画面と同じ処理で描いた PNG と一致する。"""
        with tempfile.TemporaryDirectory() as temp_dir_text:
            # 長い名前は折り返され、1 行目の「⇢ 」の末尾に空白が残る。
            report = self._generate_arrow_report(Path(temp_dir_text), relay="RELAY_MACRO_WITH_LONG_NAME")
            data = self._run_probe(SVG_MATCH_PROBE_SCRIPT, report, "user", "file", "all")

        self._assert_svg_matches(data, "arrow")
        with self.subTest("表示範囲の SVG には、範囲の外の要素が入らない"):
            zoomed = data["states"]["zoomed"]
            self.assertIn("callee", zoomed["viewport"]["outside"])
            self.assertIn("callee", zoomed["full"]["outsideInSvg"])
            self.assertEqual(zoomed["viewport"]["outsideInSvg"], [])
            # 範囲の中の要素の文字は、文字のまま入る。
            self.assertGreater(zoomed["viewport"]["textCount"], 0)
        with self.subTest("折り返した行の末尾の空白は、canvas と同じ幅になる"):
            gaps = data["states"]["selected"]["full"]["trailingSpaceGaps"]
            self.assertEqual(len(gaps), 1)
            self.assertLess(gaps[0], 0.5)
        with self.subTest("描画先にない操作はエラーになり、Path2D の設定は元に戻る"):
            for name, state in data["unsupported"].items():
                self.assertEqual(state, {
                    "isThrown": True, "wasEnabled": True, "isEnabledWhileDrawing": False, "isEnabledAfter": True}, msg=name)

    def test_svg_matches_screen_for_all_shapes(self):
        """すべての種類の要素の形と、グループの箱と親子の線も、PNG と一致する。"""
        shapes = set()
        for element, box_mode in (("api_open", "file"), ("table", "group")):
            data = self._run_probe(SVG_MATCH_PROBE_SCRIPT, self.report, self.ids[element], box_mode, "shapes")
            self._assert_svg_matches(data, "kinds")
            shapes.update(data["states"]["selected"]["full"]["shapes"])
        self.assertEqual(shapes, {"ellipse", "hexagon", "rectangle", "octagon", "barrel", "rhomboid", "round-rectangle"})

    def _generate_interrupt_report(self, temp_dir):
        """要素が動いている間の操作を確かめるための、300 個以下と 300 個を超える選択があるレポートを作る。"""
        def function(name, path, line, *targets):
            return member_xml("function", name, name, (path, line), (path, line, line + 1),
                              inner=references_xml(*[(target, target) for target in targets]))

        hub, target, huge, limits = "libsrc/hub.c", "libsrc/target.c", "libsrc/huge.c", "libsrc/limits.c"
        documents = [
            # few と many は、箱の中に 1 個だけある要素である。
            file_xml(hub, function("few", hub, 1, "many")),
            file_xml(target, function("many", target, 1)),
            file_xml(huge, *[function("huge_{:03d}".format(i), huge, i * 3 + 1, "many") for i in range(310)]),
            file_xml(limits, member_xml("define", "LIMIT", "LIMIT", (limits, 1), (limits, 1),
                                        inner="<initializer>{}</initializer>".format(ref_xml("few", "few")))),
        ]
        for index in range(3):
            path = "libsrc/user_{}.c".format(index)
            documents.append(file_xml(path, *[
                function("user_{}_{}".format(index, i), path, i * 3 + 1, "few") for i in range(8)]))
        xml_dir, output_dir = temp_dir / "xml", temp_dir / "report"
        xml_dir.mkdir()
        for name, content in documents:
            write_xml(xml_dir, name, content)
        generate_dependency_report.generate_report(xml_dir, output_dir, "interrupt")
        return output_dir / "index.html"

    def test_interrupted_layout(self):
        """要素が動いている間に操作しても、配置が最後まで終わり、ほかのタブから戻るとマップが見える。"""
        with tempfile.TemporaryDirectory() as temp_dir_text:
            data = self._run_probe(INTERRUPT_PROBE_SCRIPT, self._generate_interrupt_report(Path(temp_dir_text)))

        with self.subTest("選択を変えずに、ほかのタブから戻る"):
            self.assertTrue(data["returnedWithoutSelection"])
            self.assertTrue(data["returnedWithSelection"])

        def assert_completed(state, selected, element_count):
            self.assertTrue(state["caught"], msg=str(state))
            self.assertTrue(state["isDone"], msg=str(state))
            self.assertTrue(state["isVisibleAfterReturn"], msg=str(state))
            self.assertEqual((state["selected"], state["elementCount"]), (selected, element_count), msg=str(state))
            # 途中の位置に残った要素は、箱の中央に集まったままで重なる。
            self.assertEqual(state["overlaps"], 0, msg=str(state))

        with self.subTest("動いている要素を押すと、放した後に元の移動先まで動く"):
            assert_completed(data["pressSelected"], "few", 26)
            self.assertTrue(data["pressSelected"]["stopped"])
            self.assertGreater(data["pressSelected"]["remaining"], 5)
            self.assertLess(data["pressSelected"]["fromTarget"], 1)
        with self.subTest("動いているほかの要素を押す"):
            assert_completed(data["pressOther"], "user_1_3", 2)
            self.assertTrue(data["pressOther"]["stopped"])
        with self.subTest("配置の計算中に要素を押す"):
            assert_completed(data["pressDuringLayout"], "few", 26)
            self.assertTrue(data["pressDuringLayout"]["stopped"])
        with self.subTest("300 個を超える選択に変わる要素を押すと、箱を並べ直す"):
            assert_completed(data["pressMany"], "many", 312)
            self.assertEqual(data["pressMany"]["hugeColumns"], 18)
        with self.subTest("動いている要素をドラッグする"):
            assert_completed(data["drag"], "few", 26)
            # ドラッグした要素とは別の箱の要素も、止まった位置に残らず、配置し直される。
            self.assertGreater(data["drag"]["movedAfterStop"], 5)
        with self.subTest("動いている間に画像を保存すると、移動先の位置になる"):
            assert_completed(data["save"], "few", 26)
            self.assertGreater(data["save"]["remaining"], 5)
            self.assertFalse(data["save"]["movingAfter"])
            self.assertLess(data["save"]["fromTarget"], 1)
        for name, selected, element_count in (
                ("relayoutWhileMoving", "few", 26), ("relayoutDuringLayout", "few", 26), ("relayoutAfterKindChange", "", 0)):
            with self.subTest("レイアウト再実行", name=name):
                assert_completed(data[name], selected, element_count)

    def test_overview_wheel_zoom(self):
        data = self._run_probe(WHEEL_PROBE_SCRIPT, self.report)
        count = data["wheelCount"]

        def assert_zoomed(state, pixels):
            """量の合計に比例して拡大、縮小し、カーソルの下の座標とページの位置が変わらない。"""
            self.assertEqual(len(state["events"]), count)
            self.assertAlmostEqual(
                state["after"]["zoom"] / state["before"]["zoom"], 10 ** (pixels * count / -250 * 0.18), places=6)
            for before, after in zip(state["before"]["under"], state["after"]["under"]):
                self.assertAlmostEqual(after, before, places=6)
            assert_page_kept(state)

        def assert_page_kept(state):
            self.assertEqual([event["prevented"] for event in state["events"]], [True] * count)
            self.assertEqual(state["after"]["scrollY"], state["before"]["scrollY"])

        for name, state in data["wheels"].items():
            unit, delta = name.split(" ")
            with self.subTest("ホイールの量に比例して、カーソルの位置を中心に拡大、縮小する", name=name):
                self.assertEqual(
                    {(event["deltaMode"], event["deltaY"]) for event in state["events"]},
                    {(1 if unit == "line" else 0, int(delta))})
                assert_zoomed(state, int(delta) * (33 if unit == "line" else 1))
        self.assertEqual(len(data["wheels"]), 8)

        for name, buttons in (("left", 1), ("dragging", 1), ("middle", 4), ("right", 2)):
            with self.subTest("ボタンを押している間は、マップもページも動かない", name=name):
                state = data["buttons"][name]
                self.assertEqual([event["buttons"] for event in state["events"]], [buttons] * count)
                self.assertEqual(state["after"], state["before"])
                assert_page_kept(state)
        with self.subTest("ボタンを離すと、また拡大する"):
            assert_zoomed(data["released"], -120)

        with self.subTest("ページのスクロール中は、マップを動かさず、スクロールを続ける"):
            state = data["scrolling"]
            self.assertEqual([event["prevented"] for event in state["events"]], [False])
            self.assertEqual((state["after"]["zoom"], state["after"]["pan"]), (state["before"]["zoom"], state["before"]["pan"]))
            self.assertGreater(state["after"]["scrollY"], state["before"]["scrollY"] + 1)
        with self.subTest("ページのスクロールが終わると、また拡大する"):
            assert_zoomed(data["scrolled"], -120)

    def test_text_contrast(self):
        """文字と地の色の比が 4.5 以上、枠線と背景の比が 3 以上になる。"""
        html_text = self.report.read_text(encoding="utf-8")
        light, dark = (
            dict(re.findall(r"(--dep-[\w-]+): (#[0-9a-f]{6});", block))
            for block in re.findall(r":root(?:\[data-theme=\"dark\"\])? \{(.*?)\n    \}", html_text, re.DOTALL)
        )

        names = ("leaf", "local", "caller", "danger", "macro", "value", "enum", "type", "group")
        for theme, colors in (("light", light), ("dark", dark)):
            for name in names:
                with self.subTest(theme=theme, name=name):
                    self.assertGreaterEqual(
                        _contrast_ratio(colors["--dep-graph-text"], colors["--dep-graph-{}-bg".format(name)]), 4.5)
                    self.assertGreaterEqual(
                        _contrast_ratio(colors["--dep-graph-{}-border".format(name)], colors["--dep-graph-bg"]), 3)


if __name__ == "__main__":
    unittest.main()
