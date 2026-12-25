'use strict';

// 種類ごとの詳細の欄を確認するプローブ。
//
// 確認内容:
//   1. 種類ごとの項目と、関係の種類ごとの使用先と使用元。
//   2. enum の値ごとの使用元と、中継のマクロの一覧。表示条件によらず、すべて表示する。
//   3. マクロを隠したときの直接の使用先と、非表示の要素の件数。
//   4. 詳細の要素、ファイル、グループを押すと、選択が移る。
//   5. enum の値ごとの使用元をコピーした内容。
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

async function readDetail(page, id) {
  return page.evaluate((elementId) => {
    const api = window.depReportOverviewTestApi;
    api.selectElement(elementId);
    const pane = document.getElementById('detail');
    const items = {};
    for (const term of pane.querySelectorAll('dt')) items[term.textContent] = term.nextElementSibling.textContent;
    const nameOf = (item) => (item.querySelector('button, .dep-external-callee') || item).textContent;
    const pageLink = pane.querySelector('a[target="doxyfw-dependency-page"]');
    const result = { items, pageHref: pageLink ? pageLink.getAttribute('href') : '', sections: {}, values: [], hiddenNotes: [] };
    for (const section of pane.querySelectorAll('section')) {
      const title = section.querySelector('strong').textContent;
      const rows = section.querySelector('ul') ? Array.from(section.querySelector('ul').children) : [];
      if (title === '値') {
        result.values = rows.map((row) => [row.querySelector('span').textContent, Array.from(row.querySelectorAll('ul > li')).map(nameOf)]);
      } else {
        result.sections[title] = rows.map(nameOf);
      }
    }
    result.hiddenNotes = Array.from(pane.querySelectorAll('.dep-hidden-count')).map((note) => note.textContent);
    return result;
  }, id);
}

async function clickInDetail(page, id, selector) {
  return page.evaluate((elementId, target) => {
    const api = window.depReportOverviewTestApi;
    api.activateElementList();
    api.clearSelection();
    api.selectElement(elementId);
    document.querySelector('#detail ' + target).click();
    return {
      selection: JSON.parse(api.currentSignature()).slice(0, 4),
      panel: document.querySelector('.dep-tab.active').getAttribute('data-tab-target')
    };
  }, id, selector);
}

async function run(reportPath, idsText) {
  const ids = JSON.parse(idsText);
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox'] });
  const errors = [];
  const result = { pageErrors: errors, elements: {}, functionsOnly: {} };
  try {
    const page = await openReport(browser, reportPath, '#kinds=function,macro,constant,variable,enum,type,alias', errors);
    for (const name of ['api_open', 'helper', 'API_ABORT', 'table', 'counter', 'mode', 'ctx', 'callback', 'node_a']) {
      result.elements[name] = await readDetail(page, ids[name]);
    }
    await readDetail(page, ids.mode);
    result.enumCopy = await page.evaluate(() => new Promise((resolve) => {
      Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: (text) => {
        resolve(text);
        return Promise.resolve();
      } } });
      document.querySelector('[data-copy-source="detail"]').click();
    }));
    result.clickElement = await clickInDetail(page, ids.api_open, 'button[data-element-id="' + ids.helper + '"]');
    result.clickFile = await clickInDetail(page, ids.helper, 'dd [data-file-path]');
    result.clickGroup = await clickInDetail(page, ids.mode, 'dd [data-group-id]');
    await page.close();

    const functionsOnly = await openReport(browser, reportPath, '#kinds=function', errors);
    for (const name of ['api_open', 'API_ABORT', 'counter', 'mode']) {
      result.functionsOnly[name] = await readDetail(functionsOnly, ids[name]);
    }
    return result;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  if (!process.argv[2]) {
    console.error('usage: node element_detail_probe.js <index.html path> <ids json>');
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
