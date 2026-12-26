'use strict';

// 種類と範囲のボタンの動作を確認するプローブ。
//
// 確認内容:
//   1. 最初は関数だけを表示し、ボタンを押すと 3 つの一覧とマップの箱、線、要素が変わる。
//   2. マクロを表示すると直接の線が消え、マクロを通る線になる。隠すと元に戻る。
//   3. 1 つも押していないときに、一覧とマップに案内を表示する。
//   4. 開き直すと前回の設定に戻る。URL の表示条件を優先し、ボタンを押すまで保存しない。
//   5. 選択中の要素の種類を隠しても、要素がマップに残り、案内を表示する。
//   6. 範囲の枠線の太さ、選択中の輪郭線、関係の線の形、種類の形。
//   7. 画面から保存する CSV の内容。
//
// argv: index.html パス、要素の名前から id を引く JSON。結果は "RESULT " 接頭辞付き JSON 1 行。

const path = require('path');

const { resolvePuppeteer } = require('./resolve-puppeteer');

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function openReport(context, reportPath, hash, errors) {
  const page = await context.newPage();
  await page.setViewport({ width: 1400, height: 1000 });
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => {
    if (m.type() === 'error' && m.text().indexOf('ERR_FILE_NOT_FOUND') === -1) errors.push('console:' + m.text());
  });
  await page.evaluateOnNewDocument(() => { window.__DEP_REPORT_TEST__ = true; });
  await page.goto('file://' + path.resolve(reportPath) + hash, { waitUntil: 'load' });
  await page.waitForFunction(() => window.depReportOverviewTestApi, { timeout: 15000 });
  return page;
}

// 全体マップの配置の計算と動きが終わり、いまの選択と表示条件を反映するまで待つ。
async function waitForMap(page) {
  await page.waitForFunction(() => {
    const api = window.depReportOverviewTestApi;
    return !api.isInitializing() && !api.isRelayoutHidden() && !api.isLayoutRunning() &&
      !api.isPositionAnimationActive() && api.renderedSignature() === api.currentSignature();
  }, { timeout: 30000, polling: 50 });
}

// ボタン、保存した設定、選択の状態を読み取る。
async function readState(page) {
  return page.evaluate(() => {
    const pressed = (attribute) => Array.from(document.querySelectorAll('[' + attribute + '][aria-pressed="true"]'))
      .map((button) => button.getAttribute(attribute)).join(',');
    const selection = JSON.parse(window.depReportOverviewTestApi.currentSignature());
    return {
      kinds: pressed('data-kind'),
      scopes: pressed('data-scope'),
      box: pressed('data-box-mode'),
      stored: {
        kinds: window.localStorage.getItem('doxyfw-dependency-kinds'),
        scopes: window.localStorage.getItem('doxyfw-dependency-scopes'),
        box: window.localStorage.getItem('doxyfw-dependency-box')
      },
      activePanel: document.querySelector('.dep-tab.active').getAttribute('data-tab-target'),
      selection: selection.slice(0, 4),
      hash: window.location.hash
    };
  });
}

// 全体マップの箱、箱の間の線、要素、要素の間の線を読み取る。
async function readMap(page) {
  await waitForMap(page);
  return page.evaluate(() => {
    const api = window.depReportOverviewTestApi;
    const boxes = api.boxIds();
    const edges = api.edgeIds();
    const notice = document.getElementById('overviewSelectionNotice');
    const empty = document.getElementById('overviewEmptyNotice');
    return {
      boxes: boxes.slice().sort(),
      boxEdges: edges.filter((id) => id.indexOf('\n') !== -1 && id.indexOf('parent\n') !== 0)
        .map((id) => id.split('\n').slice(0, 2).concat(api.styleOf(id, ['label']).label)).sort(),
      parentEdges: edges.filter((id) => id.indexOf('parent\n') === 0).map((id) => id.split('\n').slice(1)),
      elements: api.elementIds(),
      elementEdges: edges.filter((id) => id.indexOf('->') !== -1),
      notice: notice.hidden ? '' : notice.textContent,
      mapMessage: empty.hidden ? '' : empty.textContent
    };
  });
}

async function press(page, attribute, ...values) {
  for (const value of values) {
    await page.evaluate((name, item) => document.querySelector('[' + name + '="' + item + '"]').click(), attribute, value);
  }
}

async function readLists(page) {
  // 一覧はタブを開いたときに作り直すため、3 つのタブを順に開いてから読む。
  const state = await page.evaluate(() => {
    const cells = (row) => Array.from(row.children).map((cell) => cell.textContent.trim());
    const rowsOf = (panelId, bodyId) => {
      document.querySelector('[data-tab-target="' + panelId + '"]').click();
      return Array.from(document.querySelectorAll('#' + bodyId + ' tr:not(.dep-table-empty)')).map(cells);
    };
    const fileRows = rowsOf('fileListPanel', 'fileRows');
    const groupRows = rowsOf('groupListPanel', 'groupRows');
    const elementRows = rowsOf('elementListPanel', 'elementRows');
    const counts = {};
    for (const button of document.querySelectorAll('[data-kind], [data-scope]')) {
      const key = button.getAttribute('data-kind') || button.getAttribute('data-scope');
      counts[key] = button.querySelector('.dep-toggle-count').textContent;
    }
    return {
      metrics: Array.from(document.querySelectorAll('.dep-metric')).map((item) => (
        item.querySelector('strong').textContent + ' ' + item.querySelector('span').textContent
      )),
      counts,
      elementRows: elementRows.map((row) => row[3]),
      kindCells: Object.fromEntries(elementRows.map((row) => [row[3], row[1]])),
      fileRows: fileRows.map((row) => [row[1], row[2]]),
      groupRows: groupRows.map((row) => [row[0], row[2]]),
      listMessages: Array.from(document.querySelectorAll('.dep-table-empty')).map((row) => row.textContent)
    };
  });
  return state;
}

async function readStyles(page, ids) {
  const select = async (name) => {
    await page.evaluate((id) => window.depReportOverviewTestApi.selectElement(id), ids[name]);
    await waitForMap(page);
  };
  const styleOf = (id, names) => page.evaluate((element, keys) => window.depReportOverviewTestApi.styleOf(element, keys), id, names);
  const number = (value) => Number(String(value).replace('px', ''));
  const lineOf = async (from, to) => {
    const style = await styleOf(ids[from] + '->' + ids[to], ['line-style', 'source-arrow-shape', 'target-arrow-shape']);
    return [style['line-style'], style['source-arrow-shape'], style['target-arrow-shape']];
  };
  const shapeOf = async (name) => (await styleOf(ids[name], ['shape'])).shape;
  const borderOf = async (name) => number((await styleOf(ids[name], ['border-width']))['border-width']);
  const result = { borders: {}, relations: {}, shapes: {} };

  await select('api_open');
  result.borders.public = await borderOf('api_open');
  result.borders.module = await borderOf('LOCAL_SIZE');
  result.borders.file = await borderOf('helper');
  const outline = await styleOf(ids.api_open, ['outline-width', 'outline-offset']);
  result.outline = { width: number(outline['outline-width']), offset: number(outline['outline-offset']) };
  result.outlineOfOthers = number((await styleOf(ids.helper, ['outline-width']))['outline-width']);
  result.relations.call = await lineOf('api_open', 'helper');
  result.relations.use = await lineOf('api_open', 'mode');
  result.relations.relay = await lineOf('api_open', 'API_ABORT');
  result.relations.contain = await lineOf('ctx', 'mode');
  result.shapes.function = await shapeOf('api_open');
  result.shapes.macro = await shapeOf('API_ABORT');
  result.shapes.enum = await shapeOf('mode');
  result.shapes.type = await shapeOf('ctx');
  await select('table');
  result.relations.define = await lineOf('table', 'helper');
  result.shapes.constant = await shapeOf('table');
  result.shapes.alias = await shapeOf('callback');
  await select('counter');
  result.borders.app = await borderOf('counter');
  result.shapes.variable = await shapeOf('counter');
  await select('node_a');
  result.cycleColor = (await styleOf(ids.node_a, ['border-color']))['border-color'];
  result.dangerColor = await page.evaluate(() => {
    const value = getComputedStyle(document.documentElement).getPropertyValue('--dep-graph-danger-border').trim();
    const parts = [1, 3, 5].map((index) => parseInt(value.slice(index, index + 2), 16));
    return 'rgb(' + parts.join(',') + ')';
  });
  return result;
}

async function run(reportPath, idsText) {
  const ids = JSON.parse(idsText);
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox'] });
  const errors = [];
  const result = { pageErrors: errors };
  try {
    // --- 一覧 ---
    let context = await browser.createBrowserContext();
    let page = await openReport(context, reportPath, '', errors);
    const initialState = await readState(page);
    result.first = Object.assign(await readLists(page), initialState);
    await press(page, 'data-kind', 'macro');
    result.withMacros = Object.assign(await readLists(page), await readState(page));
    await press(page, 'data-scope', 'file');
    result.withoutFileScope = Object.assign(await readLists(page), await readState(page));
    await press(page, 'data-scope', 'file');
    await press(page, 'data-kind', 'macro');

    // --- マップ: マクロの表示と非表示 ---
    await page.evaluate(() => window.depReportOverviewTestApi.activateOverview());
    await waitForMap(page);
    await page.evaluate((id) => window.depReportOverviewTestApi.selectElement(id), ids.api_open);
    result.mapMacrosHidden = await readMap(page);
    await press(page, 'data-kind', 'macro');
    result.mapMacrosShown = await readMap(page);
    result.mapMacrosShown.relayLabel = await page.evaluate((id) => (
      window.depReportOverviewTestApi.styleOf(id, ['label']).label
    ), ids.API_ABORT);
    await press(page, 'data-kind', 'macro');
    result.mapMacrosHiddenAgain = await readMap(page);

    // --- 1 つも押していないとき ---
    await page.evaluate(() => window.depReportOverviewTestApi.clearSelection());
    await waitForMap(page);
    await press(page, 'data-kind', 'function');
    const emptyMap = await readMap(page);
    result.nothingShown = Object.assign(await readLists(page), emptyMap);
    await page.evaluate(() => window.depReportOverviewTestApi.activateOverview());
    await press(page, 'data-kind', 'function');
    result.shownAgain = await readMap(page);
    result.csv = {};
    for (const name of ['elements', 'edges', 'groups', 'files']) {
      result.csv[name] = await page.evaluate((kind) => window.depReportOverviewTestApi.downloadText(kind + '-csv'), name);
    }

    // --- 保存した設定と URL ---
    await press(page, 'data-kind', 'enum', 'type');
    await press(page, 'data-scope', 'module');
    await press(page, 'data-box-mode', 'group');
    await page.close();
    page = await openReport(context, reportPath, '', errors);
    result.reopened = await readState(page);
    await page.close();
    page = await openReport(context, reportPath, '#tab=elements&box=file&kinds=macro&scopes=public', errors);
    result.fromUrl = await readState(page);
    await press(page, 'data-kind', 'alias');
    result.afterUrlClick = await readState(page);
    await page.close();
    page = await openReport(context, reportPath, '#tab=elements&kinds=unknown&scopes=public,unknown', errors);
    result.unknownValues = await readState(page);
    await page.close();
    page = await openReport(context, reportPath, '#tab=functions&fn=' + encodeURIComponent(ids.helper), errors);
    result.oldUrl = await readState(page);
    await page.close();
    await context.close();

    // --- 選択中の要素の種類を隠す ---
    context = await browser.createBrowserContext();
    page = await openReport(context, reportPath, '', errors);
    await press(page, 'data-kind', 'macro');
    await page.evaluate((id) => window.depReportOverviewTestApi.selectElement(id), ids.API_ABORT);
    await page.evaluate(() => window.depReportOverviewTestApi.activateOverview());
    result.selectedKindShown = await readMap(page);
    await press(page, 'data-kind', 'macro');
    result.selectedKindHidden = await readMap(page);
    await page.evaluate(() => window.depReportOverviewTestApi.activateElementList());
    const readNotice = () => page.evaluate(() => {
      const notice = document.getElementById('filterNotice');
      const row = document.querySelector('#elementRows tr.selected');
      return {
        notice: notice.classList.contains('visible') ? notice.querySelector('span').textContent : '',
        selectedRow: row ? row.children[3].textContent : ''
      };
    });
    result.hiddenRow = await readNotice();
    await page.evaluate(() => document.getElementById('clearHiddenElementFilters').click());
    result.hiddenRow.afterClear = Object.assign(await readState(page), await readNotice());

    // --- 見た目 ---
    await press(page, 'data-kind', 'constant', 'variable', 'enum', 'type', 'alias');
    await page.evaluate(() => window.depReportOverviewTestApi.activateOverview());
    await waitForMap(page);
    result.styles = await readStyles(page, ids);
    await context.close();
    return result;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  if (!process.argv[2]) {
    console.error('usage: node overview_kinds_probe.js <index.html path> <ids json>');
    process.exit(2);
  }
  run(...process.argv.slice(2))
    .then((result) => {
      console.log('RESULT ' + JSON.stringify(result));
    })
    .catch((err) => {
      console.error('PROBE_ERROR ' + (err && err.stack ? err.stack : String(err)));
      process.exit(1);
    });
}
