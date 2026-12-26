'use strict';

// 依存関係レポートの URL ハッシュ (#tab=...&el=... / &file=...) によるタブ・選択状態の
// 復元と、操作に応じたハッシュの追従更新を確認するプローブ。
//
// 確認内容:
//   1. #tab=overview&el=<id> で開く -> 全体マップ タブがアクティブで要素が選択済み。
//   2. #tab=files&file=<パス> で開く -> ファイル一覧タブがアクティブでファイルが選択済み。
//   3. ハッシュなしで開く -> 要素一覧タブ。ハッシュは書き込まれない。
//   4. ページ内でタブ切り替えと選択を行う -> location.hash が追従する。
//   5. ページ表示後にハッシュを書き換える (hashchange) -> 状態が追従する。
//   6. #tab=...&edge=<from>~<to> で開く -> 箱の間の線 選択が復元される。
//
// argv: index.html パス、要素 id、ファイル パス。結果は "RESULT " 接頭辞付き JSON 1 行。

const path = require('path');

const { resolvePuppeteer } = require('./resolve-puppeteer');

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function newReportPage(browser, url, errors) {
  const page = await browser.newPage();
  await page.setViewport({ width: 1400, height: 1000 });
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => {
    if (m.type() === 'error' && m.text().indexOf('ERR_FILE_NOT_FOUND') === -1) errors.push('console:' + m.text());
  });
  await page.evaluateOnNewDocument(() => { window.__DEP_REPORT_TEST__ = true; });
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForFunction(() => window.depReportOverviewTestApi, { timeout: 15000 });
  return page;
}

async function pageState(page) {
  return page.evaluate(() => {
    const activeButton = document.querySelector('.dep-tab.active');
    let selection = ['', '', '', ''];
    try {
      selection = JSON.parse(window.depReportOverviewTestApi.selectionSignature
        ? window.depReportOverviewTestApi.selectionSignature()
        : window.depReportOverviewTestApi.currentSignature());
    } catch (err) {
      selection = ['', '', '', ''];
    }
    return {
      activePanel: activeButton ? activeButton.getAttribute('data-tab-target') : '',
      selectedId: selection[0] || '',
      selectedFilePath: selection[1] || '',
      selectedGroupId: selection[2] || '',
      selectedEdgeKey: selection[3] || '',
      hash: window.location.hash,
      title: document.title
    };
  });
}

function edgeHashValue(edgeKey) {
  const parts = String(edgeKey || '').split('\n');
  if (parts.length < 2 || !parts[0] || !parts[1]) return '';
  const encodePart = (value) => encodeURIComponent(value).replace(/~/g, '%7E');
  return encodePart(parts[0]) + '~' + encodePart(parts[1]);
}

async function run(reportPath, elementId, filePath) {
  const puppeteer = resolvePuppeteer();
  const browser = await puppeteer.launch({ args: ['--no-sandbox'] });
  const errors = [];
  const baseUrl = 'file://' + reportPath;
  try {
    // 1. 関数指定 + 全体マップ
    const encodedId = encodeURIComponent(elementId);
    let page = await newReportPage(browser, baseUrl + '#tab=overview&el=' + encodedId, errors);
    await sleep(400);
    const elementScenario = await pageState(page);
    const edgeKeys = await page.evaluate(() => window.depReportOverviewTestApi.boxEdgeKeys());
    const edgeKey = edgeKeys[0] || '';
    const edgeValue = edgeHashValue(edgeKey);
    await page.close();

    // 2. ファイル指定 + ファイル一覧
    let pageFile = await newReportPage(browser, baseUrl + '#tab=files&file=' + encodeURIComponent(filePath), errors);
    await sleep(400);
    const fileScenario = await pageState(pageFile);
    await pageFile.close();

    // 3. 箱の間の線 指定 + 全体マップ
    let pageEdge = await newReportPage(browser, baseUrl + '#tab=overview&edge=' + edgeValue, errors);
    await sleep(400);
    const edgeScenario = await pageState(pageEdge);
    await pageEdge.close();

    // 4. 箱の間の線 指定 + 要素一覧
    let pageElementListEdge = await newReportPage(browser, baseUrl + '#tab=elements&edge=' + edgeValue, errors);
    await sleep(400);
    const elementListEdgeScenario = await pageState(pageElementListEdge);
    await pageElementListEdge.close();

    // 5. ハッシュなし (後方互換) + 6. 操作に応じたハッシュ追従 + 7. hashchange 追従
    const pagePlain = await newReportPage(browser, baseUrl, errors);
    await sleep(400);
    const plainScenario = await pageState(pagePlain);
    await pagePlain.evaluate((id) => window.depReportOverviewTestApi.selectElement(id), elementId);
    await pagePlain.evaluate(() => window.depReportOverviewTestApi.activateOverview());
    await sleep(200);
    const afterInteraction = await pageState(pagePlain);
    await pagePlain.evaluate((fp) => {
      window.location.hash = 'tab=files&file=' + encodeURIComponent(fp);
    }, filePath);
    await sleep(400);
    const afterHashChange = await pageState(pagePlain);
    await pagePlain.evaluate((edge) => window.depReportOverviewTestApi.selectEdge(edge), edgeKey);
    await sleep(200);
    const afterEdgeInteraction = await pageState(pagePlain);
    await pagePlain.close();

    return {
      pageErrors: errors,
      elementScenario,
      fileScenario,
      edgeKey,
      edgeScenario,
      elementListEdgeScenario,
      plainScenario,
      afterInteraction,
      afterHashChange,
      afterEdgeInteraction
    };
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  const reportPath = process.argv[2];
  const elementId = process.argv[3] || 'f_01';
  const filePath = process.argv[4] || 'src/ext_a.c';
  if (!reportPath) {
    console.error('usage: node url_state_probe.js <index.html path> [element id] [file path]');
    process.exit(2);
  }
  run(path.resolve(reportPath), elementId, filePath)
    .then((result) => {
      console.log('RESULT ' + JSON.stringify(result));
    })
    .catch((err) => {
      console.error('PROBE_ERROR ' + (err && err.stack ? err.stack : String(err)));
      process.exit(1);
    });
}
