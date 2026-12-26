'use strict';

// 全体マップの線の矢印の向きを確認するプローブ。
//
// 確認内容:
//   1. 要素の間の線の矢印が、関係の種類と、中継のマクロかどうかで決まる向きになる。
//   2. 箱の間の線が、呼び出しとそれ以外で分かれる。件数も分かれ、線と件数の文字が重ならない。
//   3. 分けた線のどちらを押しても、2 つの箱の間の依存を選択する。URL から開いても同じになる。
//      詳細の欄とコピーした文の要素の組が、マップの矢印と同じ向きになる。
//   4. 配置の計算には、2 つの箱の間のすべての件数を持つ 1 本の線を使う。
//   5. 保存する SVG の矢印と線の位置が、マップと同じになる。範囲ごとの位置と倍率も、マップと同じになる。
//
// argv: index.html パス。結果は "RESULT " 接頭辞付き JSON 1 行。

const path = require('path');

const { resolvePuppeteer } = require('./resolve-puppeteer');

// 全体マップの配置の計算と動きが終わり、いまの選択と表示条件を反映するまで待つ。
async function waitForMap(page) {
  await page.waitForFunction(() => {
    const api = window.depReportOverviewTestApi;
    return api && api.elementCount() > 0 && !api.isInitializing() && !api.isRelayoutHidden() && !api.isLayoutRunning() &&
      !api.isPositionAnimationActive() && api.renderedSignature() === api.currentSignature();
  }, { timeout: 30000, polling: 50 });
}

// 線を [使う側、使われる側、件数、線の形、使う側の印、使われる側の印] の並びで返す。
async function readEdges(page) {
  await waitForMap(page);
  return page.evaluate(() => {
    const cy = document.getElementById('overviewGraph')._cyreg.cy;
    const isPull = (edge) => edge.hasClass('dep-pull-edge');
    return cy.edges().filter((edge) => !isPull(edge)).map((edge) => [
      edge.source().id(), edge.target().id(), edge.data('label') || '',
      edge.style('line-style'), edge.style('source-arrow-shape'), edge.style('target-arrow-shape')
    ]).sort();
  });
}

// 2 つの箱の間の線の、真ん中の距離の最小。件数の文字は、線の真ん中に付く。
async function minimumLabelDistance(page) {
  return page.evaluate(() => {
    const cy = document.getElementById('overviewGraph')._cyreg.cy;
    const middles = new Map();
    cy.edges().filter((edge) => edge.data('kind') === 'box-edge').forEach((edge) => {
      const key = [edge.source().id(), edge.target().id()].sort().join('\n');
      middles.set(key, (middles.get(key) || []).concat([edge.midpoint()]));
    });
    let minimum = Infinity;
    for (const points of middles.values()) {
      points.forEach((a, index) => points.slice(index + 1).forEach((b) => {
        minimum = Math.min(minimum, Math.hypot(a.x - b.x, a.y - b.y));
      }));
    }
    return minimum;
  });
}

// 保存する SVG に、線の両端の印がマップと同じ位置にあるかどうか。
// 線を [使う側、使われる側、件数、使う側の印があるか、使われる側の印があるか] の並びで返す。
async function readSvgArrows(page, scope) {
  await waitForMap(page);
  return page.evaluate((target) => {
    const cy = document.getElementById('overviewGraph')._cyreg.cy;
    const svg = new DOMParser().parseFromString(window.depReportOverviewTestApi.buildSvg(target), 'image/svg+xml');
    const paths = Array.from(svg.querySelectorAll('path')).map((item) => ({ d: item.getAttribute('d'), fill: item.getAttribute('fill') }));
    // 塗りのある形の頂点。形の座標はマップの座標で書かれ、範囲ごとの位置と倍率は、全体をまとめる要素が持つ。
    const corners = paths.filter((item) => item.fill !== 'none')
      .flatMap((item) => item.d.match(/[ML][-\d.]+ [-\d.]+/g) || []).map((corner) => corner.slice(1).split(' ').map(Number));
    const hasTip = (point) => corners.some((corner) => Math.hypot(corner[0] - point.x, corner[1] - point.y) < 0.05);
    const box = cy.elements().boundingBox();
    const transform = target === 'viewport' ? [cy.zoom(), 0, 0, cy.zoom(), cy.pan().x, cy.pan().y] : [1, 0, 0, 1, -box.x1, -box.y1];
    return {
      isPlaced: svg.querySelector('g').getAttribute('transform') === 'matrix(' + transform.join(' ') + ')',
      // 閉じていない線の数。選択中の輪郭線は、閉じている。
      paths: new Set(paths.filter((item) => item.fill === 'none' && !item.d.endsWith('Z')).map((item) => item.d)).size,
      edges: cy.edges().filter((edge) => !edge.hasClass('dep-pull-edge')).map((edge) => [
        edge.source().id(), edge.target().id(), edge.data('label') || '', hasTip(edge.sourceEndpoint()), hasTip(edge.targetEndpoint())
      ]).sort()
    };
  }, scope);
}

// 選択中の箱の間の線、薄く表示していない箱、詳細の欄、URL。
async function readEdgeSelection(page) {
  await waitForMap(page);
  return page.evaluate(() => {
    const cy = document.getElementById('overviewGraph')._cyreg.cy;
    const detail = document.getElementById('overviewDetail');
    const colorsOf = (edge) => new Set(['line-color', 'source-arrow-color', 'target-arrow-color'].map((name) => edge.style(name))).size;
    return {
      selected: cy.edges('.dep-selected-edge').map((edge) => edge.data('label')).sort(),
      muted: cy.edges('.dep-base-edge-muted').length,
      // 線と両端の矢印の色が同じ線の数。
      sameColors: cy.edges().filter((edge) => colorsOf(edge) === 1).length,
      total: cy.edges().length,
      detail: Array.from(detail.querySelectorAll('dd')).slice(0, 3).map((item) => item.textContent.trim()),
      sections: Object.fromEntries(Array.from(detail.querySelectorAll('section')).map((section) => [
        section.querySelector('strong').textContent, Array.from(section.querySelectorAll('li')).map((item) => item.textContent)])),
      hash: window.location.hash
    };
  });
}

// 全体マップの詳細の欄を「コピー」ボタンでコピーした文の、一覧の行。リンクは名前だけにする。
async function copyDetailLines(page) {
  return page.evaluate(async () => {
    window.__copiedText = null;
    document.querySelector('.dep-detail-copy[data-copy-source="overviewDetail"]').click();
    for (let i = 0; i < 50 && window.__copiedText === null; i++) await new Promise((next) => setTimeout(next, 20));
    return (window.__copiedText || '').split('\n').filter((line) => line.startsWith('- ['))
      .map((line) => line.slice(2).replace(/\[([^\]]*)\]\([^)]*\)/g, '$1'));
  });
}

async function run(reportPath) {
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox'] });
  const errors = [];
  const result = { pageErrors: errors };
  const open = async (hash) => {
    const page = await browser.newPage();
    await page.setViewport({ width: 1400, height: 1000 });
    page.on('pageerror', (e) => errors.push(String(e)));
    await page.evaluateOnNewDocument(() => {
      window.__DEP_REPORT_TEST__ = true;
      Object.defineProperty(navigator, 'clipboard', {
        value: { writeText: (text) => { window.__copiedText = text; return Promise.resolve(); } }, configurable: true
      });
    });
    await page.goto('file://' + path.resolve(reportPath) + hash, { waitUntil: 'load' });
    await waitForMap(page);
    return page;
  };
  const allKinds = '&kinds=function,macro,constant,variable,enum,type,alias&scopes=public,app,module,file&box=file';
  try {
    const page = await open('#tab=overview' + allKinds);
    const api = (name, ...args) => page.evaluate((method, values) => window.depReportOverviewTestApi[method](...values), name, args);

    // --- 箱の間の線 ---
    result.boxEdges = await readEdges(page);
    result.labelDistance = await minimumLabelDistance(page);
    // 配置の計算に使う線。[使う側、使われる側、件数]。
    result.layoutEdges = await page.evaluate(() => document.getElementById('overviewGraph')._cyreg.cy.edges()
      .filter((edge) => !edge.data('isExtra')).map((edge) => [edge.source().id(), edge.target().id(), edge.data('layoutWeight')]).sort());
    result.boxSvg = { full: await readSvgArrows(page, 'full'), viewport: await readSvgArrows(page, 'viewport') };

    // --- 分けた線の選択 ---
    result.taps = {};
    for (const [name, isExtra] of [['call', false], ['others', true]]) {
      // 線の真ん中には件数の文字があるため、真ん中から外れた位置を押す。
      const point = await page.evaluate((extra) => {
        const cy = document.getElementById('overviewGraph')._cyreg.cy;
        const edge = cy.edges().filter((item) => item.source().id() === 'src/a.c' && item.target().id() === 'src/b.h' &&
          Boolean(item.data('isExtra')) === extra)[0];
        // 3 本の線が並ぶ場合の真ん中の線は、曲がらず、曲げる点がない。
        const control = (edge.controlPoints() || [edge.midpoint()])[0];
        const [start, end] = [edge.sourceEndpoint(), edge.targetEndpoint()];
        const t = 0.3;
        const at = (axis) => (1 - t) * (1 - t) * start[axis] + 2 * t * (1 - t) * control[axis] + t * t * end[axis];
        const rect = document.getElementById('overviewGraph').getBoundingClientRect();
        return { x: rect.left + at('x') * cy.zoom() + cy.pan().x, y: rect.top + at('y') * cy.zoom() + cy.pan().y };
      }, isExtra);
      await page.mouse.click(point.x, point.y);
      await waitForMap(page);
      result.taps[name] = await readEdgeSelection(page);
      await api('clearSelection');
      await waitForMap(page);
    }
    const opened = await open('#tab=overview' + allKinds + '&edge=src%2Fa.c~src%2Fb.h');
    result.fromUrl = await readEdgeSelection(opened);
    result.fromUrl.copied = await copyDetailLines(opened);
    await opened.close();
    await api('selectEdge', 'src/c.c\nsrc/b.h');
    result.othersOnly = await readEdgeSelection(page);
    result.othersOnly.copied = await copyDetailLines(page);
    await api('clearSelection');
    await api('applyThemeForTest', 'dark');
    await api('selectFile', 'src/b.h');
    result.dark = await readEdgeSelection(page);
    await api('clearSelection');
    await waitForMap(page);

    // --- 要素の間の線 ---
    result.elementEdges = {};
    result.elementSvg = {};
    for (const id of ['user', 'relay', 'table', 'record', 'loop_a']) {
      await api('selectElement', id);
      result.elementEdges[id] = (await readEdges(page)).filter((edge) => edge[2] === '');
      result.elementSvg[id] = (await readSvgArrows(page, 'full')).edges.filter((edge) => edge[2] === '');
    }
    // マクロを隠すと、マクロの先への線を直接引く。
    await page.evaluate(() => document.querySelector('[data-kind="macro"]').click());
    await api('selectElement', 'user');
    result.macrosHidden = (await readEdges(page)).filter((edge) => edge[2] === '');
    await api('clearSelection');

    // --- 関数だけの表示 ---
    const functionsOnly = await open('#tab=overview&kinds=function');
    result.functionsOnly = await readEdges(functionsOnly);
    return result;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  if (!process.argv[2]) {
    console.error('usage: node overview_arrow_probe.js <index.html path>');
    process.exit(2);
  }
  run(process.argv[2])
    .then((result) => {
      console.log('RESULT ' + JSON.stringify(result));
    })
    .catch((err) => {
      console.error('PROBE_ERROR ' + (err && err.stack ? err.stack : String(err)));
      process.exit(1);
    });
}
