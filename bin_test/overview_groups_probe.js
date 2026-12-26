'use strict';

// 全体マップの分け方 (ファイルとグループ) を確認するプローブ。
//
// 確認内容:
//   1. 分け方の切り替えで箱が入れ替わり、グループに属さない要素はファイルの箱に入る。親子の線がある。
//   2. 要素の選択を維持する。箱と線の選択は、同じ箱や線があるときだけ維持する。
//   3. グループ一覧かファイル一覧で選択してマップへ移ると、分け方が変わる。
//   4. グループの詳細、箱の間の線の詳細、右クリックのメニュー、非表示と再表示。
//   5. グループがないレポートでは、グループを選択できない。
//
// argv: index.html パス、グループがないレポートの index.html パス、要素の名前から id を引く JSON。
// 結果は "RESULT " 接頭辞付き JSON 1 行。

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

async function readDetail(page, paneId) {
  return page.evaluate((id) => {
    const pane = document.getElementById(id);
    const items = {};
    for (const term of pane.querySelectorAll('dt')) items[term.textContent] = term.nextElementSibling.textContent;
    return {
      title: pane.querySelector('h2') ? pane.querySelector('h2').textContent : '',
      items,
      sections: Array.from(pane.querySelectorAll('section > strong')).map((heading) => heading.textContent)
    };
  }, paneId);
}

async function menuLabelOf(page, boxId) {
  const point = await page.evaluate((id) => window.depReportOverviewTestApi.renderedPositionOf(id), boxId);
  await page.mouse.click(point.x, point.y, { button: 'right' });
  await sleep(150);
  const label = await page.evaluate(() => {
    const item = document.getElementById('overviewHideBox');
    return item.offsetParent === null ? '' : item.textContent;
  });
  await page.keyboard.press('Escape');
  return label;
}

async function run(reportPath, withoutGroupsPath, idsText) {
  const ids = JSON.parse(idsText);
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox'] });
  const errors = [];
  const result = { pageErrors: errors };
  const allKinds = '#tab=overview&kinds=function,macro,constant,variable,enum,type,alias&box=file';
  try {
    const context = await browser.createBrowserContext();
    const page = await openReport(context, reportPath, allKinds, errors);
    const api = (name, ...args) => page.evaluate((method, values) => window.depReportOverviewTestApi[method](...values), name, args);

    // --- 分け方の切り替え ---
    result.fileMode = await readMap(page);
    await press(page, 'data-box-mode', 'group');
    result.groupMode = await readMap(page);
    result.groupMode.stored = (await readState(page)).stored.box;
    result.groupMode.boxShapes = {};
    result.groupMode.labels = {};
    for (const boxId of result.groupMode.boxes) {
      const style = await api('styleOf', boxId, ['shape', 'label']);
      result.groupMode.boxShapes[boxId] = style.shape;
      result.groupMode.labels[boxId] = style.label;
    }
    const parentStyle = await api('styleOf', ['parent', 'group__TOP', 'group__CORE'].join('\n'), ['line-style', 'target-arrow-shape', 'width']);
    result.groupMode.parentEdgeStyle = Object.assign(parentStyle, { width: Number(String(parentStyle.width).replace('px', '')) });

    // --- 選択の維持 ---
    await api('selectElement', ids.api_open);
    await waitForMap(page);
    await press(page, 'data-box-mode', 'file');
    await waitForMap(page);
    await press(page, 'data-box-mode', 'group');
    await waitForMap(page);
    result.elementKept = Object.assign(await readState(page), {
      parent: await page.evaluate((id) => {
        const boxes = window.depReportOverviewTestApi.boxIds();
        return boxes.find((box) => (window.depReportOverviewTestApi.childPositions(box) || []).some((child) => child.id === id));
      }, ids.api_open)
    });
    await api('selectFile', 'libsrc/core.c');
    await waitForMap(page);
    await press(page, 'data-box-mode', 'file');
    await waitForMap(page);
    result.boxKept = await readState(page);
    await api('selectFile', 'include/api.h');
    await waitForMap(page);
    await press(page, 'data-box-mode', 'group');
    await waitForMap(page);
    result.boxCleared = await readState(page);
    await api('selectEdge', ['libsrc/core.c', 'group__CORE'].join('\n'));
    await waitForMap(page);
    result.edgeDetail = await readDetail(page, 'overviewDetail');
    await press(page, 'data-box-mode', 'file');
    await waitForMap(page);
    result.edgeCleared = await readState(page);

    // --- 一覧からの移動 ---
    await api('activateGroupList');
    await api('selectGroup', 'group__TOP');
    result.parentDetail = await readDetail(page, 'groupDetail');
    await api('selectGroup', 'group__CORE');
    result.groupDetail = await readDetail(page, 'groupDetail');
    await api('activateOverview');
    result.fromGroupList = Object.assign(await readMap(page), await readState(page));
    await press(page, 'data-box-mode', 'file');
    await waitForMap(page);
    await press(page, 'data-box-mode', 'group');
    await waitForMap(page);
    await api('activateFileList');
    await api('selectFile', 'include/api.h');
    await api('activateOverview');
    const fromFileList = Object.assign(await readMap(page), await readState(page));
    result.fromFileList = Object.assign(fromFileList, { stored: fromFileList.stored.box });

    // --- 右クリックのメニューと非表示 ---
    await api('clearSelection');
    await waitForMap(page);
    await page.evaluate(() => document.getElementById('overviewFit').click());
    result.menuLabels = { file: await menuLabelOf(page, 'include/api.h') };
    await press(page, 'data-box-mode', 'group');
    await waitForMap(page);
    result.menuLabels.group = await menuLabelOf(page, 'group__CORE');
    await api('hideBox', 'group__CORE');
    result.hidden = Object.assign(await readMap(page), {
      button: await page.evaluate(() => {
        const button = document.querySelector('.dep-graph-hidden-notice.visible');
        return button ? button.textContent : '';
      })
    });
    await api('revealAll');
    result.revealed = await readMap(page);

    // --- グループがないレポート (保存した分け方はグループのまま) ---
    const other = await openReport(context, withoutGroupsPath, '#tab=groups', errors);
    result.withoutGroups = await readState(other);
    Object.assign(result.withoutGroups, { stored: result.withoutGroups.stored.box }, await other.evaluate(() => ({
      groupButtonDisabled: document.querySelector('[data-box-mode="group"]').disabled,
      listMessage: document.querySelector('#groupRows .dep-table-empty').textContent
    })));
    await context.close();
    return result;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  if (!process.argv[2]) {
    console.error('usage: node overview_groups_probe.js <index.html path> <index.html path without groups> <ids json>');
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
