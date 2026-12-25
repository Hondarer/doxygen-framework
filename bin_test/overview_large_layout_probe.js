'use strict';

const path = require('path');

const { resolvePuppeteer } = require('./resolve-puppeteer');

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function distance(a, b) {
  if (!a || !b) return null;
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function childLayoutStats(children) {
  const xs = children.map((child) => child.x);
  const ys = children.map((child) => child.y);
  const width = Math.max(...xs) - Math.min(...xs);
  const height = Math.max(...ys) - Math.min(...ys);
  return {
    count: children.length,
    width,
    height,
    aspectRatio: Math.max(width, height) / Math.max(1, Math.min(width, height))
  };
}

async function waitOverviewReady(page) {
  await page.waitForFunction(
    () => !window.depReportOverviewTestApi.isLayoutRunning()
      && window.depReportOverviewTestApi.renderedSignature() === window.depReportOverviewTestApi.currentSignature(),
    { timeout: 50000 }
  );
  await sleep(100);
}

// page.evaluate に注入する、関数群のスナップショット (幅と中心からファイルへの距離) を返す式。
const CHILD_SNAPSHOT_FN = `(function (p) {
  const api = window.depReportOverviewTestApi;
  const children = api.childPositions(p) || [];
  if (!children.length) return { count: 0, span: 0, childCenterToFile: null };
  const xs = children.map((c) => c.x);
  const ys = children.map((c) => c.y);
  const cc = {
    x: children.reduce((a, c) => a + c.x, 0) / children.length,
    y: children.reduce((a, c) => a + c.y, 0) / children.length
  };
  const fp = api.positionOf(p);
  return {
    count: children.length,
    span: Math.max(...xs) - Math.min(...xs),
    childCenterToFile: fp ? Math.hypot(fp.x - cc.x, fp.y - cc.y) : null
  };
})`;

// 位置アニメーション窓 (cola 後) でファイルを実マウスでドラッグし、固着せずレイアウト結果が
// 採用され、関数群がファイルへ追従しつつ収束することを確認する。
async function runFileDragDuringAnimationScenario(page, filePath) {
  const childSnapshot = (p) => page.evaluate(`(${CHILD_SNAPSHOT_FN})(${JSON.stringify(p)})`);

  // 非ドラッグ時の関数群の広がり (収束の基準)。
  await page.evaluate(() => window.depReportOverviewTestApi.clearSelection());
  await waitOverviewReady(page);
  await page.evaluate((p) => window.depReportOverviewTestApi.selectFile(p), filePath);
  await waitOverviewReady(page);
  const baseline = await childSnapshot(filePath);

  // もう一度選択し直してアニメーション窓を捉える。
  await page.evaluate(() => window.depReportOverviewTestApi.clearSelection());
  await waitOverviewReady(page);
  const viewportBefore = await page.evaluate(() => window.depReportOverviewTestApi.viewport());
  await page.evaluate((p) => window.depReportOverviewTestApi.selectFile(p), filePath);
  for (let i = 0; i < 600; i++) {
    if (await page.evaluate(() => window.depReportOverviewTestApi.isPositionAnimationActive())) break;
    if (!(await page.evaluate(() => window.depReportOverviewTestApi.isLayoutRunning()))) break;
    await sleep(4);
  }
  const animationCaught = await page.evaluate(() => window.depReportOverviewTestApi.isPositionAnimationActive());
  const grabPoint = await page.evaluate((p) => window.depReportOverviewTestApi.renderedPositionOf(p), filePath);

  const dragSamples = [];
  if (grabPoint) {
    await page.mouse.move(grabPoint.x, grabPoint.y);
    await page.mouse.down();
    for (const step of [1, 2, 3, 4, 5, 6]) {
      await page.mouse.move(grabPoint.x + step * 45, grabPoint.y + step * 28, { steps: 3 });
      await sleep(70);
      dragSamples.push(Object.assign({ step }, await childSnapshot(filePath)));
    }
    await page.mouse.up();
  }

  let stuck = true;
  for (let i = 0; i < 320; i++) {
    const s = await page.evaluate(() => {
      const api = window.depReportOverviewTestApi;
      return { lr: api.isLayoutRunning(), m: api.renderedSignature() === api.currentSignature() };
    });
    if (!s.lr && s.m) { stuck = false; break; }
    await sleep(25);
  }
  await sleep(150);

  const finalChild = await childSnapshot(filePath);
  const finalState = await page.evaluate(() => {
    const api = window.depReportOverviewTestApi;
    return { renderedMatchesCurrent: api.renderedSignature() === api.currentSignature(), viewport: api.viewport() };
  });

  return {
    animationCaught,
    baselineSpan: baseline.span,
    dragSamples,
    stuck,
    final: Object.assign({}, finalChild, finalState),
    viewportBefore,
    viewportAfter: finalState.viewport
  };
}

// Phase B (cola) の単一子ゼロコスト化を検証するシナリオ。
//   - 単一関数ファイルを選択したとき cola 起動回数 (layoutRunCount) が増えないこと。
//   - 無選択遷移でも増えないこと。
//   - 複数関数ファイルを選択したときは増えること (Phase B が本来必要なケースの担保)。
//   - 単一子は親ファイル中心に配置されること。
// 実行後は無選択状態に戻し、後続シナリオへ影響を残さない。
async function runLayoutSkipScenario(page, singleChildFile, multiChildFile) {
  const readCount = () => page.evaluate(() => window.depReportOverviewTestApi.layoutRunCount());
  const childSnapshot = (p) => page.evaluate(`(${CHILD_SNAPSHOT_FN})(${JSON.stringify(p)})`);

  await page.evaluate(() => window.depReportOverviewTestApi.clearSelection());
  await waitOverviewReady(page);
  const countBeforeSingle = await readCount();

  await page.evaluate((p) => window.depReportOverviewTestApi.selectFile(p), singleChildFile);
  await waitOverviewReady(page);
  const countAfterSingle = await readCount();
  const singleChild = await childSnapshot(singleChildFile);

  await page.evaluate(() => window.depReportOverviewTestApi.clearSelection());
  await waitOverviewReady(page);
  const countAfterDeselect = await readCount();

  await page.evaluate((p) => window.depReportOverviewTestApi.selectFile(p), multiChildFile);
  await waitOverviewReady(page);
  const countAfterMulti = await readCount();

  await page.evaluate(() => window.depReportOverviewTestApi.clearSelection());
  await waitOverviewReady(page);

  return {
    singleChildFile,
    multiChildFile,
    countBeforeSingle,
    countAfterSingle,
    countAfterDeselect,
    countAfterMulti,
    singleChildCount: singleChild.count,
    singleChildCenterToFile: singleChild.childCenterToFile
  };
}

async function run(reportPath, filePath) {
  const puppeteer = resolvePuppeteer();
  const browser = await puppeteer.launch({ args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1600, height: 1100 });
    const errors = [];
    page.on('pageerror', (e) => errors.push(String(e)));
    page.on('console', (m) => { if (m.type() === 'error' && m.text().indexOf('ERR_FILE_NOT_FOUND') === -1) errors.push('console:' + m.text()); });
    await page.evaluateOnNewDocument(() => { window.__DEP_REPORT_TEST__ = true; });
    await page.goto('file://' + reportPath, { waitUntil: 'load' });

    await page.waitForFunction(() => window.depReportOverviewTestApi, { timeout: 15000 });
    await page.evaluate(() => window.depReportOverviewTestApi.activateOverview());
    await waitOverviewReady(page);

    // 単一子ゼロコスト化の検証は、後続シナリオが選択状態を変える前に行い、
    // 終了時に無選択へ戻す (後続シナリオはクリーンな状態から始まる)。
    const layoutSkip = await runLayoutSkipScenario(page, 'src/other_1.c', filePath);

    const before = await page.evaluate(() => {
      const api = window.depReportOverviewTestApi;
      const fileIds = api.nodeIds().filter((id) => id.indexOf('src/') === 0);
      return {
        fileIds,
        filePositions: Object.fromEntries(fileIds.map((id) => [id, api.positionOf(id)])),
        viewport: api.viewport()
      };
    });

    await page.evaluate((p) => window.depReportOverviewTestApi.selectFile(p), filePath);
    await waitOverviewReady(page);

    const after = await page.evaluate((args) => {
      const api = window.depReportOverviewTestApi;
      return {
        children: api.childPositions(args.filePath),
        selectedFileBox: api.renderedBoundingBoxOf(args.filePath),
        graphSize: api.graphSize(),
        viewport: api.viewport(),
        filePositions: Object.fromEntries(args.fileIds.map((id) => [id, api.positionOf(id)])),
        renderedMatchesCurrent: api.renderedSignature() === api.currentSignature()
      };
    }, { filePath, fileIds: before.fileIds });

    const moved = before.fileIds
      .filter((id) => id !== filePath)
      .map((id) => ({ id, delta: distance(before.filePositions[id], after.filePositions[id]) }))
      .filter((entry) => entry.delta !== null && entry.delta > 0.5)
      .sort((a, b) => b.delta - a.delta);

    const fileDragDuringAnimation = await runFileDragDuringAnimationScenario(page, filePath);

    return {
      pageErrors: errors,
      childLayout: childLayoutStats(after.children || []),
      selectedFileBox: after.selectedFileBox,
      graphSize: after.graphSize,
      viewportBefore: before.viewport,
      viewportAfter: after.viewport,
      renderedMatchesCurrent: after.renderedMatchesCurrent,
      movedFileCount: moved.length,
      movedTop: moved.slice(0, 5),
      fileDragDuringAnimation,
      layoutSkip
    };
  } finally {
    await browser.close();
  }
}

// 要素の数が境の値を超えると、配置の計算をせずに、箱ごとに格子状に並べることを確認するシナリオ。
//   - manyId: 境の値を超える数の要素を表示する選択。cola を起動せず、箱の中の要素が重ならないこと。
//   - fewId: 境の値と同じ数の要素を表示する選択。これまでどおり cola を起動すること。
//   - 「レイアウト再実行」では、箱の配置だけを計算し、箱どうしも重ならないこと。
async function runGrid(reportPath, manyId, fewId) {
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1600, height: 1100 });
    const errors = [];
    page.on('pageerror', (e) => errors.push(String(e)));
    await page.evaluateOnNewDocument(() => { window.__DEP_REPORT_TEST__ = true; });
    await page.goto('file://' + reportPath, { waitUntil: 'load' });
    await page.evaluate(() => window.depReportOverviewTestApi.activateOverview());
    await waitOverviewReady(page);
    const readState = () => page.evaluate(() => {
      const api = window.depReportOverviewTestApi;
      const sizeOf = (id) => {
        const style = api.styleOf(id, ['width', 'height']);
        return { width: parseFloat(style.width), height: parseFloat(style.height) };
      };
      return {
        layoutRunCount: api.layoutRunCount(),
        lastLayoutNodeCount: api.lastLayoutNodeCount(),
        boxCount: api.boxIds().length,
        elementCount: api.elementIds().length,
        boxes: api.boxIds().map((id) => ({
          id,
          children: (api.childPositions(id) || []).map((child) => Object.assign(child, sizeOf(child.id)))
        })).filter((box) => box.children.length > 0)
      };
    });
    const overlaps = (items) => {
      let count = 0;
      for (let i = 0; i < items.length; i++) {
        for (let j = i + 1; j < items.length; j++) {
          const a = items[i];
          const b = items[j];
          if (Math.abs(a.x - b.x) < (a.width + b.width) / 2 && Math.abs(a.y - b.y) < (a.height + b.height) / 2) count += 1;
        }
      }
      return count;
    };
    const extentOf = (box) => {
      const edges = (axis, size) => box.children.map((child) => [child[axis] - child[size] / 2, child[axis] + child[size] / 2]);
      const xs = edges('x', 'width');
      const ys = edges('y', 'height');
      const left = Math.min(...xs.map((edge) => edge[0]));
      const right = Math.max(...xs.map((edge) => edge[1]));
      const top = Math.min(...ys.map((edge) => edge[0]));
      const bottom = Math.max(...ys.map((edge) => edge[1]));
      return { x: (left + right) / 2, y: (top + bottom) / 2, width: right - left, height: bottom - top };
    };
    const summary = (before, after) => ({
      layoutRuns: after.layoutRunCount - before.layoutRunCount,
      lastLayoutNodeCount: after.lastLayoutNodeCount,
      boxCount: after.boxCount,
      elementCount: after.elementCount,
      elementOverlaps: after.boxes.reduce((sum, box) => sum + overlaps(box.children), 0),
      boxOverlaps: overlaps(after.boxes.map(extentOf)),
      columnCounts: after.boxes.map((box) => new Set(box.children.map((child) => child.x)).size)
    });

    const initial = await readState();
    await page.evaluate((id) => window.depReportOverviewTestApi.selectElement(id), manyId);
    await waitOverviewReady(page);
    const many = await readState();
    await page.evaluate(() => document.getElementById('overviewRelayout').click());
    await sleep(100);
    await waitOverviewReady(page);
    const relayout = await readState();
    await page.evaluate(() => window.depReportOverviewTestApi.clearSelection());
    await waitOverviewReady(page);
    const cleared = await readState();
    await page.evaluate((id) => window.depReportOverviewTestApi.selectElement(id), fewId);
    await waitOverviewReady(page);
    const few = await readState();
    return {
      pageErrors: errors,
      gridElementCount: await page.evaluate(() => window.depReportOverviewTestApi.gridElementCount()),
      many: summary(initial, many),
      relayout: summary(many, relayout),
      few: summary(cleared, few)
    };
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  const reportPath = process.argv[2];
  const filePath = process.argv[3] || 'src/big_file.c';
  if (!reportPath) {
    console.error('usage: node overview_large_layout_probe.js <index.html path> [file path | --grid <element id> <element id>]');
    process.exit(2);
  }
  const probe = filePath === '--grid'
    ? runGrid(path.resolve(reportPath), process.argv[4], process.argv[5])
    : run(path.resolve(reportPath), filePath);
  probe
    .then((result) => {
      console.log('RESULT ' + JSON.stringify(result));
    })
    .catch((err) => {
      console.error('PROBE_ERROR ' + (err && err.stack ? err.stack : String(err)));
      process.exit(1);
    });
}
