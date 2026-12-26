'use strict';

// 全体マップの凡例の枠を確認するプローブ。
//
// 確認内容:
//   1. ボタンで開閉し、マップの右上に開く。
//   2. 見出しをドラッグすると動き、ウィンドウの外へ出ない。ウィンドウを小さくしても外へ出ない。
//   3. 折りたためる。
//   4. テーマを切り替えると、図の色が変わる。件数の文字は、どちらのテーマでも読み取れる色になる。
//
// argv: index.html パス。結果は "RESULT " 接頭辞付き JSON 1 行。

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

async function readLegend(page) {
  return page.evaluate(() => {
    const legend = document.getElementById('overviewLegend');
    const body = document.getElementById('overviewLegendBody');
    const rectOf = (element) => {
      const rect = element.getBoundingClientRect();
      return { left: rect.left, top: rect.top, right: rect.right, bottom: rect.bottom };
    };
    const sections = Array.from(body.querySelectorAll('h3'));
    const widthsOf = (heading) => Array.from(heading.nextElementSibling.querySelectorAll('ellipse')).map((item) => item.getAttribute('stroke-width'));
    const scopeHeading = sections.find((heading) => heading.textContent.indexOf('範囲') !== -1);
    const macro = body.querySelector('polygon');
    const count = body.querySelector('svg line ~ text');
    // 線の見本を [説明、左の端の印、右の端の印] の並びで読む。左の端が使う側である。
    const lines = Array.from(body.querySelectorAll('li')).filter((item) => item.querySelector('line')).map((item) => {
      const tips = Array.from(item.querySelectorAll('polygon')).map((polygon) => polygon.getAttribute('points').split(' '));
      const markAt = (x) => {
        const tip = tips.find((points) => points[0] === x + ',12');
        return tip ? (tip.length === 3 ? 'triangle' : 'diamond') : 'none';
      };
      return [item.textContent.trim(), markAt(2), markAt(62)];
    });
    return {
      hidden: legend.hidden,
      pressed: document.getElementById('overviewLegendToggle').getAttribute('aria-pressed'),
      expanded: document.getElementById('overviewLegendCollapse').getAttribute('aria-expanded'),
      rect: rectOf(legend),
      map: rectOf(document.getElementById('overviewGraph')),
      window: { width: window.innerWidth, height: window.innerHeight },
      bodyHeight: body.getBoundingClientRect().height,
      headings: sections.map((heading) => heading.textContent),
      itemCount: body.querySelectorAll('li').length,
      figureCount: body.querySelectorAll('li > svg').length,
      scopeWidths: scopeHeading ? widthsOf(scopeHeading) : [],
      macroFill: macro ? macro.getAttribute('fill') : '',
      lines,
      countText: count ? count.textContent : '',
      countFill: count ? count.getAttribute('fill') : '',
      countBackground: count ? count.previousElementSibling.getAttribute('fill') : ''
    };
  });
}

async function dragHeader(page, dx, dy) {
  const rect = (await readLegend(page)).rect;
  const from = { x: rect.left + 40, y: rect.top + 14 };
  await page.mouse.move(from.x, from.y);
  await page.mouse.down();
  await page.mouse.move(from.x + dx / 2, from.y + dy / 2);
  await page.mouse.move(from.x + dx, from.y + dy);
  await page.mouse.up();
}

async function run(reportPath) {
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox'] });
  const errors = [];
  const result = { pageErrors: errors };
  try {
    const page = await openReport(browser, reportPath, '#tab=overview', errors);
    await waitForMap(page);
    const click = (id) => page.evaluate((target) => document.getElementById(target).click(), id);
    result.initial = await readLegend(page);
    await click('overviewLegendToggle');
    result.opened = await readLegend(page);
    await dragHeader(page, -200, 50);
    result.dragged = await readLegend(page);
    await dragHeader(page, -3000, -3000);
    result.draggedOutTopLeft = await readLegend(page);
    await dragHeader(page, 1300, 900);
    result.draggedOutBottomRight = await readLegend(page);
    await click('overviewLegendCollapse');
    result.collapsed = await readLegend(page);
    await click('overviewLegendCollapse');
    result.expandedAgain = await readLegend(page);
    await page.setViewport({ width: 1000, height: 700 });
    await sleep(200);
    result.afterResize = await readLegend(page);
    await page.evaluate(() => window.depReportOverviewTestApi.applyThemeForTest('light'));
    result.light = await readLegend(page);
    await page.evaluate(() => window.depReportOverviewTestApi.applyThemeForTest('dark'));
    result.dark = await readLegend(page);
    await click('overviewLegendToggle');
    result.closed = await readLegend(page);
    return result;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  if (!process.argv[2]) {
    console.error('usage: node legend_probe.js <index.html path>');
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
