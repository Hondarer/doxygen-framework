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

// 要素の数が境の値を超えると、要素を箱ごとに格子状に並べ、箱を重ならないように並べ直すこと、
// 選択を解除するか、境の値以下の要素を選ぶと、箱が元の位置へ戻ることを確認するシナリオ。
//
// 使うレポート (test_grid_layout_for_many_elements が作る) の要素:
//   - many、second: 使用元が境の値を超える。使用元の組はそれぞれ違う。
//   - few: 使用元が 299 個で、自分を含めてちょうど 300 個になる。
//   - whole: 使用元が、user_0.c のすべての要素である。
//   - huge.c: 310 個の要素があるファイル。lonely_N.c: ほかと関係がないファイル。
async function runGrid(reportPath) {
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox'] });
  const errors = [];
  const HASH = '#tab=overview&kinds=function,macro&scopes=public,app,module,file&box=';

  async function openMap(boxMode) {
    const page = await browser.newPage();
    await page.setViewport({ width: 1400, height: 1000 });
    page.on('pageerror', (e) => errors.push(String(e)));
    await page.evaluateOnNewDocument(() => { window.__DEP_REPORT_TEST__ = true; });
    await page.goto('file://' + reportPath + HASH + boxMode, { waitUntil: 'load' });
    await waitMap(page);
    return page;
  }

  async function waitMap(page) {
    await page.waitForFunction(() => {
      const api = window.depReportOverviewTestApi;
      return api && !api.isInitializing() && !api.isRelayoutHidden() && !api.isLayoutRunning() &&
        !api.isPositionAnimationActive() && api.renderedSignature() === api.currentSignature();
    }, { timeout: 30000, polling: 50 });
  }

  // マップの状態。箱の範囲は、名前を含めて、画面の拡大率によらない座標で返す。
  const readMap = (page) => page.evaluate(() => {
    const api = window.depReportOverviewTestApi;
    const viewport = api.viewport();
    const numberOf = (id, name) => parseFloat(api.styleOf(id, [name])[name]);
    return {
      layoutRunCount: api.layoutRunCount(),
      viewport,
      graphSize: api.graphSize(),
      boxes: api.boxIds().map((id) => {
        const bounds = api.renderedBoundingBoxOf(id);
        return {
          id,
          position: api.positionOf(id),
          left: (bounds.x1 - viewport.pan.x) / viewport.zoom,
          right: (bounds.x2 - viewport.pan.x) / viewport.zoom,
          top: (bounds.y1 - viewport.pan.y) / viewport.zoom,
          bottom: (bounds.y2 - viewport.pan.y) / viewport.zoom,
          labelSize: numberOf(id, 'font-size'),
          children: (api.childPositions(id) || []).map((child) => Object.assign(child, {
            width: numberOf(child.id, 'width'), height: numberOf(child.id, 'height')
          }))
        };
      })
    };
  });

  // 間隔が spacing 未満の組も、重なっているものとして数える。
  function overlapsOf(rects, spacing) {
    const result = [];
    for (let i = 0; i < rects.length; i++) {
      for (let j = i + 1; j < rects.length; j++) {
        const a = rects[i];
        const b = rects[j];
        if (a.left < b.right + spacing && b.left < a.right + spacing && a.top < b.bottom + spacing && b.top < a.bottom + spacing) {
          result.push([a.id, b.id]);
        }
      }
    }
    return result;
  }

  function summary(map, before) {
    const elements = [].concat(...map.boxes.map((box) => box.children.map((child) => ({
      id: child.id, box,
      left: child.x - child.width / 2, right: child.x + child.width / 2,
      top: child.y - child.height / 2, bottom: child.y + child.height / 2
    }))));
    const width = Math.max(...map.boxes.map((box) => box.right)) - Math.min(...map.boxes.map((box) => box.left));
    const height = Math.max(...map.boxes.map((box) => box.bottom)) - Math.min(...map.boxes.map((box) => box.top));
    const expanded = map.boxes.filter((box) => box.children.length > 0);
    const fitZoom = Math.min((map.graphSize.width - 60) / width, (map.graphSize.height - 60) / height);
    return {
      layoutRuns: before ? map.layoutRunCount - before.layoutRunCount : 0,
      elementCount: elements.length,
      boxCount: map.boxes.length,
      expandedCount: expanded.length,
      // 要素が格子状に並んでいる箱。要素が 1 列か 2 列に収まる小さい箱は、見分けられないため数えない。
      gridBoxes: expanded.filter((box) => box.children.length > 4 &&
        new Set(box.children.map((child) => child.x)).size === Math.ceil(Math.sqrt(box.children.length))).map((box) => box.id).sort(),
      boxOverlaps: overlapsOf(map.boxes, 0),
      // 並べ直した箱は、名前を含めて 28 px 離す。文字の大きさの見積もりの差を見込んで確かめる。
      closeBoxes: overlapsOf(map.boxes, 18),
      elementOverlaps: overlapsOf(elements, 0).length,
      outsideElements: elements.filter((item) => (
        item.left < item.box.left - 1 || item.right > item.box.right + 1 || item.top < item.box.top - 1 || item.bottom > item.box.bottom + 1
      )).length,
      // 全体の縦横の比を、マップの縦横の比で割った値。1 に近いほど、マップの形に近い。
      aspect: (width / height) / (map.graphSize.width / map.graphSize.height),
      labelSizes: Array.from(new Set(expanded.map((box) => box.labelSize))),
      collapsedLabelSizes: Array.from(new Set(map.boxes.filter((box) => box.children.length === 0).map((box) => box.labelSize))),
      fittedLabelSize: expanded.length > 0 ? expanded[0].labelSize * fitZoom : 0,
      viewportKept: before ? Math.abs(map.viewport.zoom - before.viewport.zoom) < 0.001 &&
        distance(map.viewport.pan, before.viewport.pan) < 0.5 : null
    };
  }

  // 2 つの状態の間で、最も動いた箱の移動量。片方にしかない箱は数えない。
  function movedDistance(before, after) {
    const positions = new Map(before.boxes.map((box) => [box.id, box.position]));
    return Math.max(...after.boxes.filter((box) => positions.has(box.id)).map((box) => distance(positions.get(box.id), box.position)));
  }

  try {
    const result = { pageErrors: errors };
    const page = await openMap('file');
    const api = (name, ...args) => page.evaluate((method, values) => window.depReportOverviewTestApi[method](...values), name, args);
    const click = (selector) => page.evaluate((target) => document.querySelector(target).click(), selector);
    const select = async (id) => {
      await api('selectElement', id);
      await waitMap(page);
      return readMap(page);
    };
    const clear = async () => {
      await api('clearSelection');
      await waitMap(page);
      return readMap(page);
    };
    // first の操作で箱が動き始めてから 2 回目の描画の時点で、second の操作を行う。操作は API の名前と
    // 引数、または "click" とセレクターで指定する。返り値は、割り込んだ時点で箱が動いていたかどうか。
    const interrupt = async (first, second) => {
      const moving = await page.evaluate((start, action) => new Promise((resolve, reject) => {
        const map = window.depReportOverviewTestApi;
        const perform = ([name, ...args]) => (name === 'click' ? document.querySelector(args[0]).click() : map[name](...args));
        const deadline = performance.now() + 10000;
        let frames = 0;
        const check = () => {
          if (performance.now() > deadline) {
            reject(new Error('箱が動き始めない'));
            return;
          }
          frames = map.isPositionAnimationActive() ? frames + 1 : 0;
          if (frames < 2) {
            requestAnimationFrame(check);
            return;
          }
          const targets = map.boxIds().map((id) => ({ id, position: map.animationTargetOf(id) }));
          if (action) perform(action);
          resolve({ frames, targets });
        };
        perform(start);
        requestAnimationFrame(check);
      }), first, second);
      if (second) {
        await sleep(50);
        await waitMap(page);
      }
      return moving;
    };
    result.gridElementCount = await api('gridElementCount');

    // --- 選択、続けての選択、箱のドラッグ、レイアウト再実行、解除 ---
    const initial = await readMap(page);
    const many = await select('many');
    result.many = Object.assign(summary(many, initial), { moved: movedDistance(initial, many) });
    const second = await select('second');
    result.second = summary(second, many);
    await click('#overviewFit');
    const point = await api('renderedPositionOf', 'libsrc/lonely_0.c');
    await page.mouse.move(point.x, point.y);
    await page.mouse.down();
    await page.mouse.move(point.x + 30, point.y - 20, { steps: 4 });
    await page.mouse.up();
    await sleep(100);
    const dragged = await readMap(page);
    result.draggedDistance = movedDistance(second, dragged);
    await click('#overviewRelayout');
    await sleep(100);
    await waitMap(page);
    const relayout = await readMap(page);
    result.relayout = Object.assign(summary(relayout, dragged), { moved: movedDistance(second, relayout) });
    await api('selectElement', 'many');
    await waitMap(page);
    const draggedAgain = await api('renderedPositionOf', 'libsrc/lonely_1.c');
    await page.mouse.move(draggedAgain.x, draggedAgain.y);
    await page.mouse.down();
    await page.mouse.move(draggedAgain.x + 30, draggedAgain.y - 20, { steps: 4 });
    await page.mouse.up();
    const cleared = await clear();
    result.cleared = Object.assign(summary(cleared, dragged), { moved: movedDistance(initial, cleared) });

    // --- 300 個以下の要素の選択 ---
    const manyAgain = await select('many');
    const few = await select('few');
    result.few = Object.assign(summary(few, manyAgain), { moved: movedDistance(initial, few) });
    result.fewCleared = { moved: movedDistance(initial, await clear()) };
    // many から whole へ移ると、user_0.c の要素は変わらず、ほかのファイルの要素はすべて消える。
    const manyBeforeWhole = await select('many');
    const whole = await select('whole');
    result.whole = Object.assign(summary(whole, manyBeforeWhole), { moved: movedDistance(initial, whole) });
    const beforeHuge = await clear();

    // --- 300 個を超える要素がある箱の選択 ---
    await api('selectFile', 'libsrc/huge.c');
    await waitMap(page);
    const huge = await readMap(page);
    result.huge = summary(huge, beforeHuge);
    result.hugeCleared = { moved: movedDistance(initial, await clear()) };

    // --- 種類のボタン ---
    const beforeKind = await select('many');
    await click('[data-kind="enum"]');
    await waitMap(page);
    const withEnum = await readMap(page);
    result.withEnum = summary(withEnum, beforeKind);
    const enumCleared = await clear();
    const positionIn = (map, id) => map.boxes.find((box) => box.id === id).position;
    result.enumCleared = Object.assign(summary(enumCleared), {
      moved: movedDistance(initial, enumCleared),
      // 並べ直している間に現れた箱と、線でつながる箱との距離。
      newBoxDistance: distance(positionIn(enumCleared, 'libsrc/enums.c'), positionIn(enumCleared, 'libsrc/lonely_3.c'))
    });
    await select('many');
    // 元の位置へ戻してから配置を計算することを、箱が動く間の位置で確かめる。
    await page.evaluate((home) => {
      const map = window.depReportOverviewTestApi;
      const watch = { passedHome: false, runsAtHome: null, active: true };
      window.depReportHomeWatch = watch;
      const runs = map.layoutRunCount();
      const check = () => {
        const moved = home.map((box) => {
          const position = map.positionOf(box.id);
          return position ? Math.hypot(position.x - box.position.x, position.y - box.position.y) : 0;
        });
        if (!watch.passedHome && Math.max(...moved) < 1) {
          watch.passedHome = true;
          watch.runsAtHome = map.layoutRunCount() - runs;
        }
        if (watch.active) requestAnimationFrame(check);
      };
      check();
    }, enumCleared.boxes.map((box) => ({ id: box.id, position: box.position })));
    await click('[data-kind="macro"]');
    await waitMap(page);
    const withoutMacro = await readMap(page);
    result.withoutMacro = Object.assign(summary(withoutMacro, enumCleared), await page.evaluate(() => {
      window.depReportHomeWatch.active = false;
      return { passedHome: window.depReportHomeWatch.passedHome, runsAtHome: window.depReportHomeWatch.runsAtHome };
    }));
    await click('[data-kind="macro"]');
    await waitMap(page);
    result.withMacro = summary(await readMap(page));
    result.withMacroCleared = { moved: movedDistance(withoutMacro, await clear()) };

    // --- 途中の割り込み ---
    const base = await readMap(page);
    const interrupts = {};
    const pack = ['selectElement', 'many'];
    await interrupt(pack, ['clearSelection']);
    interrupts.clearWhilePacking = { moved: movedDistance(base, await readMap(page)) };
    await select('many');
    await interrupt(['clearSelection'], pack);
    interrupts.selectWhileReturning = { closeBoxes: summary(await readMap(page)).closeBoxes, moved: movedDistance(base, await clear()) };
    await interrupt(pack, ['selectElement', 'few']);
    interrupts.fewWhilePacking = { moved: movedDistance(base, await readMap(page)) };
    interrupts.fewClearedAfterPacking = { moved: movedDistance(base, await clear()) };
    await interrupt(pack, ['click', '#overviewRelayout']);
    interrupts.relayoutWhilePacking = { closeBoxes: summary(await readMap(page)).closeBoxes, moved: movedDistance(base, await clear()) };
    // 表示する要素が変わらない操作で割り込まれても、並べ直しを最後まで行う (many には使用先がない)。
    await interrupt(pack, ['setOverviewDepth', 'dependency', '0']);
    interrupts.sameElementsWhilePacking = { closeBoxes: summary(await readMap(page)).closeBoxes };
    await api('setOverviewDepth', 'dependency', '1');
    interrupts.sameElementsWhilePacking.moved = movedDistance(base, await clear());
    // 選択中の要素を、動き終わる直前に押す。選択は変わらないが、途中の位置で止まらず、並べ直しを
    // 最後まで行う。位置を調べてから押すまでに動きが終わらないように、ページの中で続けて行う。
    await select('many');
    await click('#overviewFit');
    await clear();
    const tapped = await page.evaluate(() => new Promise((resolve) => {
      const map = window.depReportOverviewTestApi;
      const deadline = performance.now() + 5000;
      const press = () => {
        const point = map.renderedPositionOf('many');
        const send = (type, buttons) => document.elementFromPoint(point.x, point.y).dispatchEvent(new MouseEvent(type, {
          bubbles: true, cancelable: true, view: window, clientX: point.x, clientY: point.y, button: 0, buttons,
        }));
        send('mousemove', 0);
        const movingBefore = map.isPositionAnimationActive();
        send('mousedown', 1);
        // 動きが止まり、選択の反映がまだ終わっていなければ、押したことで途中で止まっている。
        const stopped = movingBefore && !map.isPositionAnimationActive() && map.renderedSignature() !== map.currentSignature();
        send('mouseup', 0);
        return stopped;
      };
      const check = () => {
        const target = map.animationTargetOf('many');
        const position = map.positionOf('many');
        const isNear = target && position && Math.hypot(target.x - position.x, target.y - position.y) < 30;
        if (isNear || performance.now() > deadline) {
          resolve(Boolean(isNear) && press());
          return;
        }
        requestAnimationFrame(check);
      };
      map.selectElement('many');
      requestAnimationFrame(check);
    }));
    await sleep(100);
    const tappedSelection = JSON.parse(await api('currentSignature'))[0];
    await waitMap(page);
    interrupts.tapWhilePacking = { tapped: tapped && tappedSelection === 'many', closeBoxes: summary(await readMap(page)).closeBoxes, moved: movedDistance(base, await clear()) };
    // 通常の「レイアウト再実行」で箱が動いている間に選ぶと、移動先の位置へ戻る。
    const relayoutMoving = await interrupt(['click', '#overviewRelayout'], pack);
    const afterMoving = await clear();
    interrupts.packWhileMoving = { moved: movedDistance({ boxes: relayoutMoving.targets }, afterMoving) };
    interrupts.packWhileMoving.movedFromBase = movedDistance(base, afterMoving);
    result.interrupts = interrupts;

    // --- ほかのタブでの解除、箱の非表示 ---
    await select('many');
    await api('activateElementList');
    await api('clearSelection');
    await api('activateOverview');
    await waitMap(page);
    result.clearedInList = { moved: movedDistance(afterMoving, await readMap(page)) };
    await select('many');
    await api('hideBox', 'libsrc/user_0.c');
    await api('hideBox', 'libsrc/lonely_2.c');
    await api('revealAll');
    await waitMap(page);
    const revealed = await readMap(page);
    result.revealed = summary(revealed);
    await api('hideBox', 'libsrc/user_1.c');
    await clear();
    await api('revealAll');
    await waitMap(page);
    const revealedAfterClear = await readMap(page);
    result.revealedAfterClear = { boxCount: revealedAfterClear.boxes.length, moved: movedDistance(afterMoving, revealedAfterClear) };

    // --- 分け方の切り替えと初期化。前の位置を持ち越さず、最初から開いたときと同じ配置になる ---
    const control = {};
    for (const mode of ['file', 'group']) {
      const fresh = await openMap(mode);
      await fresh.evaluate(() => document.querySelector('[data-kind="enum"]').click());
      await waitMap(fresh);
      await fresh.evaluate(() => document.getElementById('overviewReset').click());
      await sleep(100);
      await waitMap(fresh);
      control[mode] = await readMap(fresh);
      await fresh.close();
    }
    await select('many');
    await click('[data-box-mode="group"]');
    await sleep(100);
    await waitMap(page);
    const grouped = await readMap(page);
    result.grouped = summary(grouped);
    result.groupedCleared = { moved: movedDistance(control.group, await clear()) };
    await select('many');
    await click('[data-box-mode="file"]');
    await sleep(100);
    await waitMap(page);
    result.backToFile = summary(await readMap(page));
    await click('#overviewReset');
    await sleep(100);
    await waitMap(page);
    const reset = await readMap(page);
    result.reset = Object.assign(summary(reset), { moved: movedDistance(control.file, reset) });
    return result;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  const reportPath = process.argv[2];
  const filePath = process.argv[3] || 'src/big_file.c';
  if (!reportPath) {
    console.error('usage: node overview_large_layout_probe.js <index.html path> [file path | --grid]');
    process.exit(2);
  }
  const probe = filePath === '--grid'
    ? runGrid(path.resolve(reportPath))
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
