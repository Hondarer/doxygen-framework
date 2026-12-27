'use strict';

// 全体マップを、マウスのホイールとトラック パッドで拡大、縮小できることを確認するプローブ。
//
// 検証内容:
//   1. ホイールの量に比例して、カーソルの位置を中心に拡大、縮小する。
//      量が 120 と 100 のマウス、量が小さいトラック パッド、量の単位が行 (deltaMode が 1) のイベントで調べる。
//   2. ボタンを押している間は、マップが動かない。離した後は、また拡大する。
//   3. 1 と 2 のどちらでも、ページがスクロールしない。ページは、縦にスクロールする幅で開く。
//   4. ページのスクロール中にカーソルがマップの上にあっても、マップは動かず、ページのスクロールが続く。
//
// argv: index.html パス。結果は "RESULT " 接頭辞付き JSON 1 行。

const path = require('path');

const { resolvePuppeteer } = require('./resolve-puppeteer');

// 1 つの場合で、ホイールを動かす回数。
const WHEEL_COUNT = 5;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function run(reportPath) {
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox'] });
  const errors = [];
  const result = { pageErrors: errors, wheelCount: WHEEL_COUNT, wheels: {}, buttons: {} };
  try {
    const page = await browser.newPage();
    // 幅が 980 以下のとき、ページが縦にスクロールする。
    await page.setViewport({ width: 900, height: 700 });
    page.on('pageerror', (e) => errors.push(String(e)));
    await page.evaluateOnNewDocument(() => {
      window.__DEP_REPORT_TEST__ = true;
      window.__wheelEvents = [];
      window.addEventListener('wheel', (event) => window.__wheelEvents.push(event), { capture: true, passive: true });
    });
    await page.goto('file://' + path.resolve(reportPath) + '#tab=overview&box=file', { waitUntil: 'load' });
    await page.waitForFunction(() => {
      const api = window.depReportOverviewTestApi;
      return api && api.elementCount() > 0 && !api.isInitializing() && !api.isRelayoutHidden() && !api.isLayoutRunning() &&
        !api.isPositionAnimationActive() && api.renderedSignature() === api.currentSignature();
    }, { timeout: 30000, polling: 50 });

    // カーソルを、マップの中心から外れた位置に置く。ページは、上下のどちらにもスクロールできる位置にする。
    const point = await page.evaluate(() => {
      window.scrollTo(0, (document.documentElement.scrollHeight - window.innerHeight) / 2);
      const rect = document.getElementById('overviewGraph').getBoundingClientRect();
      const top = Math.max(rect.top, 0);
      const bottom = Math.min(rect.bottom, window.innerHeight);
      return { x: Math.round(rect.left + rect.width * 0.3), y: Math.round(top + (bottom - top) * 0.7) };
    });
    await page.mouse.move(point.x, point.y);
    // Cytoscape.js は、ページのスクロールの後 0.25 秒の間、ホイールを無視する。
    const waitScrollEnd = () => sleep(500);
    await waitScrollEnd();

    // 倍率、位置、カーソルの下にあるマップの座標、ページのスクロールの位置。
    const readState = () => page.evaluate(({ x, y }) => {
      const cy = document.getElementById('overviewGraph')._cyreg.cy;
      return {
        zoom: cy.zoom(), pan: cy.pan(), under: cy.renderer().projectIntoViewport(x, y), scrollY: window.scrollY
      };
    }, point);
    const resetMap = () => page.evaluate(() => {
      const cy = document.getElementById('overviewGraph')._cyreg.cy;
      cy.zoom(1);
      cy.center();
      window.__wheelEvents = [];
    });
    const readEvents = () => page.evaluate(() => window.__wheelEvents.map((event) => ({
      deltaY: event.deltaY, deltaMode: event.deltaMode, buttons: event.buttons, prevented: event.defaultPrevented
    })));
    const spin = async (deltaY) => {
      for (let count = 0; count < WHEEL_COUNT; count += 1) {
        await page.mouse.wheel({ deltaY });
      }
      // ページがスクロールする場合に、その動きが終わるまで待つ。
      await sleep(300);
    };
    const measure = async (operation) => {
      const before = await readState();
      await operation();
      return { before, after: await readState(), events: await readEvents() };
    };

    for (const deltaY of [-120, 120, -100, 100, -4, 4]) {
      await resetMap();
      result.wheels['pixel ' + deltaY] = await measure(() => spin(deltaY));
    }
    // ブラウザーの操作では deltaMode を選べないため、イベントを作って送る。
    for (const deltaY of [-3, 3]) {
      await resetMap();
      result.wheels['line ' + deltaY] = await measure(() => page.evaluate(({ x, y }, delta, count) => {
        for (let index = 0; index < count; index += 1) {
          document.elementFromPoint(x, y).dispatchEvent(new WheelEvent('wheel', {
            deltaY: delta, deltaMode: WheelEvent.DOM_DELTA_LINE, clientX: x, clientY: y, bubbles: true, cancelable: true
          }));
        }
      }, point, deltaY, WHEEL_COUNT));
    }

    for (const button of ['left', 'middle', 'right']) {
      await resetMap();
      await page.mouse.down({ button });
      result.buttons[button] = await measure(() => spin(-120));
      if (button === 'left') {
        await page.mouse.move(point.x + 40, point.y + 30, { steps: 4 });
        await page.evaluate(() => { window.__wheelEvents = []; });
        result.buttons.dragging = await measure(() => spin(-120));
        await page.mouse.move(point.x, point.y, { steps: 4 });
      }
      await page.mouse.up({ button });
      await page.keyboard.press('Escape');
    }
    await resetMap();
    result.released = await measure(() => spin(-120));

    await resetMap();
    result.scrolling = await measure(async () => {
      await page.evaluate(() => new Promise((resolve) => {
        window.addEventListener('scroll', () => resolve(), { once: true });
        window.scrollBy(0, 1);
      }));
      await page.mouse.wheel({ deltaY: 40 });
      await sleep(300);
    });
    await waitScrollEnd();
    await resetMap();
    result.scrolled = await measure(() => spin(-120));
    return result;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  if (process.argv.length !== 3) {
    console.error('usage: node overview_wheel_probe.js <index.html path>');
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
