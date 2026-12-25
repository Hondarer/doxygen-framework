'use strict';

// 依存関係レポートの操作の時間を測るプローブ。機械の状態で値が変わるため、合否は判定しない。
//
// 測る操作 (単位はミリ秒。関数だけを表示した状態と、全種類を表示した状態で、それぞれ測る):
//   - load: レポートを開く
//   - sort: 要素一覧の並べ替え
//   - search: 検索の反映
//   - firstMap: 全体マップの最初の表示
//   - toggleKind: 全体マップで、種類のボタンを押す
//   - switchBox: 分け方の切り替え (グループがあるレポートだけ)
//   - selectBox: 要素が最も多い箱の選択
//   - selectElement: 使用元が最も多い要素の選択
//   - allUsers: 同じ要素の使用元を「すべて」にする
// 全体マップの操作は、箱と要素の位置が決まり、動きが止まるまでの時間とする。
//
// argv: index.html パス、繰り返しの回数 (既定は 3)。結果は "RESULT " 接頭辞付き JSON 1 行。
// medians が中央値、samples が測った値。

const path = require('path');

const { resolvePuppeteer } = require('./resolve-puppeteer');

const FUNCTIONS_ONLY = 'function';
const ALL_KINDS = 'function,macro,constant,variable,enum,type,alias';

async function openReport(browser, reportPath, kinds) {
  const page = await browser.newPage();
  await page.setViewport({ width: 1400, height: 1000 });
  await page.evaluateOnNewDocument(() => { window.__DEP_REPORT_TEST__ = true; });
  await page.goto('file://' + reportPath + '#kinds=' + kinds + '&scopes=public,app,module,file&box=file', { waitUntil: 'load' });
  return page;
}

async function waitForMap(page) {
  await page.waitForFunction(() => {
    const api = window.depReportOverviewTestApi;
    return !api.isInitializing() && !api.isRelayoutHidden() && !api.isLayoutRunning() &&
      !api.isPositionAnimationActive() && api.renderedSignature() === api.currentSignature();
  }, { timeout: 120000, polling: 20 });
}

// 操作を始めてから、全体マップの動きが止まるまでの時間を測る。
async function timeMap(page, operation, ...args) {
  const start = Date.now();
  await page.evaluate(operation, ...args);
  await waitForMap(page);
  return Date.now() - start;
}

async function timeSort(page) {
  return page.evaluate(() => new Promise((resolve) => {
    const start = performance.now();
    document.querySelector('[data-sort-key="name"]').click();
    requestAnimationFrame(() => setTimeout(() => resolve(performance.now() - start), 0));
  }));
}

async function timeSearch(page) {
  return page.evaluate(() => new Promise((resolve) => {
    const search = document.getElementById('search');
    const start = performance.now();
    new MutationObserver((records, observer) => {
      observer.disconnect();
      requestAnimationFrame(() => setTimeout(() => resolve(performance.now() - start), 0));
    }).observe(document.getElementById('elementRows'), { childList: true });
    search.value = 'open';
    search.dispatchEvent(new Event('input'));
  }));
}

async function measureOnce(browser, reportPath, kinds) {
  const page = await openReport(browser, reportPath, kinds);
  try {
    const times = {};
    times.load = await page.evaluate(() => performance.getEntriesByType('navigation')[0].loadEventEnd);
    times.sort = await timeSort(page);
    times.search = await timeSearch(page);
    const targets = await page.evaluate((shown) => {
      const data = window.DoxyfwDependencyData;
      const elements = data.elements.filter((element) => shown.indexOf(element.kind) !== -1);
      const counts = {};
      for (const element of elements) counts[element.file] = (counts[element.file] || 0) + 1;
      const users = {};
      const ids = new Set(elements.map((element) => element.id));
      const edges = shown.indexOf('macro') === -1 ? data.edges.concat(data.macroEdges) : data.edges;
      for (const edge of edges) if (ids.has(edge.from) && ids.has(edge.to)) users[edge.to] = (users[edge.to] || 0) + 1;
      const largest = (values) => Object.keys(values).sort((a, b) => values[b] - values[a])[0];
      return { box: largest(counts), element: largest(users), hasGroups: data.groups.length > 0 };
    }, kinds.split(','));
    times.firstMap = await timeMap(page, () => window.depReportOverviewTestApi.activateOverview());
    const toggle = (kind) => document.querySelector('[data-kind="' + kind + '"]').click();
    times.toggleKind = await timeMap(page, toggle, 'macro');
    await timeMap(page, toggle, 'macro');
    if (targets.hasGroups) {
      const switchBox = (mode) => document.querySelector('[data-box-mode="' + mode + '"]').click();
      times.switchBox = await timeMap(page, switchBox, 'group');
      await timeMap(page, switchBox, 'file');
    }
    times.selectBox = await timeMap(page, (id) => window.depReportOverviewTestApi.selectFile(id), targets.box);
    await timeMap(page, () => window.depReportOverviewTestApi.clearSelection());
    times.selectElement = await timeMap(page, (id) => window.depReportOverviewTestApi.selectElement(id), targets.element);
    times.allUsers = await timeMap(page, () => window.depReportOverviewTestApi.setOverviewDepth('user', 'all'));
    return times;
  } finally {
    await page.close();
  }
}

function median(values) {
  const sorted = values.slice().sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

async function run(reportPath, repeat) {
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox'] });
  const result = { samples: {}, medians: {} };
  try {
    for (const [name, kinds] of [['functions', FUNCTIONS_ONLY], ['allKinds', ALL_KINDS]]) {
      const samples = {};
      for (let i = 0; i < repeat; i++) {
        const times = await measureOnce(browser, reportPath, kinds);
        for (const key of Object.keys(times)) (samples[key] = samples[key] || []).push(Math.round(times[key]));
      }
      result.samples[name] = samples;
      result.medians[name] = Object.fromEntries(Object.keys(samples).map((key) => [key, median(samples[key])]));
    }
    return result;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  const reportPath = process.argv[2];
  const repeat = Number(process.argv[3] || 3);
  if (!reportPath || !(repeat > 0)) {
    console.error('usage: node report_speed_probe.js <index.html path> [repeat]');
    process.exit(2);
  }
  run(path.resolve(reportPath), repeat)
    .then((result) => {
      console.log('RESULT ' + JSON.stringify(result));
    })
    .catch((err) => {
      console.error('PROBE_ERROR ' + (err && err.stack ? err.stack : String(err)));
      process.exit(1);
    });
}
