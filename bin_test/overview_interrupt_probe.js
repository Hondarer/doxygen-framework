'use strict';

// 全体マップの要素が動いている間に操作しても、配置が最後まで終わることを確認するプローブ。
//
// 確認内容:
//   1. ほかのタブから戻ると、選択を変えていなくても、マップが表示される。
//   2. 要素が動いている間か、配置の計算中に要素を押しても、配置が最後まで終わる。
//   3. 要素が動いている間に要素をドラッグしても、ほかの箱の要素が途中の位置に残らない。
//   4. 要素が動いている間に画像を保存すると、移動先の位置で保存し、配置が終わる。
//   5. 要素が動いている間か、配置の計算中に「レイアウト再実行」を押しても、配置が最後まで終わる。
//
// 使うレポート (test_interrupted_layout が作る) の要素:
//   - few: 使用元が、user_0.c から user_2.c までの 24 個。使用先が many。
//   - many: 使用元が、few と、huge.c の 310 個。300 個を超えるため、箱を並べ直す。
//   - LIMIT: マクロ。種類のボタンで表示を切り替えて、全体の配置を計算し直させる。
//
// マウスの操作は、決まった描画の時点で行うため、ページの中からマウスのイベントを送る。
//
// argv: index.html パス。結果は "RESULT " 接頭辞付き JSON 1 行。

const path = require('path');

const { resolvePuppeteer } = require('./resolve-puppeteer');

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// ページの中で、start の操作を行い、phase の状態になった時点で action を行う。
//   start: 選択する要素の id。"[" で始まる場合は、押すボタンのセレクター。
//   phase: "moving" (要素が動いている間) か "layout" (配置の計算中)。
//   action: { type: "press", id, drag }、{ type: "relayout" }、{ type: "save" }。
// 返り値の caught は、phase の状態で操作でき、押す場合は、目的の要素に当たったかどうか。
function interruptInPage(start, phase, action) {
  const map = window.depReportOverviewTestApi;
  const container = document.getElementById('overviewGraph');
  const cy = container._cyreg.cy;
  const isCaught = () => (phase === 'moving'
    ? map.isPositionAnimationActive() : map.isLayoutRunning() && !map.isPositionAnimationActive());

  // 要素が重なっていても、目的の要素に当たる位置を探す。
  const hitPoint = (id) => {
    const node = cy.getElementById(id);
    if (!node.length) return null;
    const center = node.position();
    const radius = node.width() / 2;
    for (let step = 0; step <= 6; step++) {
      for (let turn = 0; turn < 12; turn++) {
        const x = center.x + Math.cos(turn * Math.PI / 6) * radius * step / 7;
        const y = center.y + Math.sin(turn * Math.PI / 6) * radius * step / 7;
        const hit = cy.renderer().findNearestElement(x, y, true, false);
        if (hit && hit.id() === id) {
          const rect = container.getBoundingClientRect();
          return { x: rect.left + x * cy.zoom() + cy.pan().x, y: rect.top + y * cy.zoom() + cy.pan().y };
        }
      }
    }
    return null;
  };
  const send = (target, type, point, isDown) => target.dispatchEvent(new MouseEvent(type, {
    bubbles: true, cancelable: true, view: window, button: 0, buttons: isDown ? 1 : 0, clientX: point.x, clientY: point.y
  }));

  return new Promise((resolve) => {
    const deadline = performance.now() + 5000;
    let frames = 0;
    const act = async () => {
      const ids = map.nodeIds();
      const targets = Object.fromEntries(ids.map((id) => [id, map.animationTargetOf(id)]));
      const moving = ids.filter((id) => targets[id]);
      const state = {
        caught: isCaught(),
        targets: moving.length > 0 ? targets : null,
        // 動き終わるまでの残りの距離。
        remaining: Math.max(0, ...moving.map((id) => {
          const position = map.positionOf(id);
          return Math.hypot(position.x - targets[id].x, position.y - targets[id].y);
        }))
      };
      if (state.caught && action.type === 'relayout') document.getElementById('overviewRelayout').click();
      if (state.caught && action.type === 'save') map.buildSvg('full');
      state.movingAfter = map.isPositionAnimationActive();
      if (state.caught && action.type === 'press') {
        const point = hitPoint(action.id);
        let grabbed = '';
        cy.one('grab', 'node', (event) => { grabbed = event.target.id(); });
        if (point) send(container.querySelector('canvas'), 'mousedown', point, true);
        state.caught = grabbed === action.id;
        state.stopped = !map.isLayoutRunning() && map.renderedSignature() !== map.currentSignature();
        state.stoppedPositions = Object.fromEntries(map.elementIds().map((id) => [id, map.positionOf(id)]));
        await new Promise((next) => setTimeout(next, 50));
        if (point && action.drag) {
          for (let step = 1; step <= 5; step++) {
            send(window, 'mousemove', { x: point.x + action.drag.x * step / 5, y: point.y + action.drag.y * step / 5 }, true);
            await new Promise((next) => requestAnimationFrame(next));
          }
        }
        if (point) {
          send(window, 'mouseup', action.drag ? { x: point.x + action.drag.x, y: point.y + action.drag.y } : point, false);
        }
      }
      resolve(state);
    };
    const check = () => {
      frames = isCaught() ? frames + 1 : 0;
      if (frames < (phase === 'moving' ? 3 : 1) && performance.now() < deadline) {
        requestAnimationFrame(check);
        return;
      }
      act();
    };
    if (start.startsWith('[')) document.querySelector(start).click(); else map.selectElement(start);
    requestAnimationFrame(check);
  });
}

async function run(reportPath) {
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox'] });
  const errors = [];
  const result = { pageErrors: errors };
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1400, height: 1000 });
    page.on('pageerror', (e) => errors.push(String(e)));
    await page.evaluateOnNewDocument(() => { window.__DEP_REPORT_TEST__ = true; });
    await page.goto('file://' + path.resolve(reportPath) + '#tab=overview', { waitUntil: 'load' });

    const api = (name, ...args) => page.evaluate((method, values) => window.depReportOverviewTestApi[method](...values), name, args);

    // 配置が終わり、いまの選択を反映してマップが見えるまで待つ。終わらなければ false を返す。
    const waitDone = async (timeout) => {
      try {
        await page.waitForFunction(() => {
          const map = window.depReportOverviewTestApi;
          return map && map.elementCount() > 0 && !map.isInitializing() && !map.isRelayoutHidden() && !map.isLayoutRunning() &&
            !map.isPositionAnimationActive() && map.renderedSignature() === map.currentSignature();
        }, { timeout: timeout || 5000, polling: 30 });
        return true;
      } catch (err) {
        if (err.name !== 'TimeoutError') throw err;
        return false;
      }
    };
    // ほかのタブへ移り、戻った後に、マップが見えるかどうか。
    const returnFromList = async () => {
      await api('activateElementList');
      await sleep(100);
      await api('activateOverview');
      return waitDone();
    };
    // 操作の後の状態。
    const settle = async (interrupted) => {
      const isDone = await waitDone();
      const state = await page.evaluate((targets, stoppedPositions) => {
        const map = window.depReportOverviewTestApi;
        const sizeOf = (id) => parseFloat(map.styleOf(id, ['width']).width);
        let overlaps = 0;
        for (const box of map.boxIds()) {
          const children = (map.childPositions(box) || []).map((child) => Object.assign({ size: sizeOf(child.id) }, child));
          children.forEach((a, index) => children.slice(index + 1).forEach((b) => {
            if (Math.hypot(a.x - b.x, a.y - b.y) < (a.size + b.size) / 2) overlaps += 1;
          }));
        }
        const distances = Object.keys(targets || {}).filter((id) => targets[id] && map.positionOf(id))
          .map((id) => Math.hypot(map.positionOf(id).x - targets[id].x, map.positionOf(id).y - targets[id].y));
        // user_N.c の要素の、止めた位置からの移動量の最大。箱の位置が変わる分は除く。
        const movedInBoxes = [0, 1, 2].map((index) => {
          const children = (map.childPositions('libsrc/user_' + index + '.c') || []).filter((child) => (stoppedPositions || {})[child.id]);
          const center = (positions) => ({
            x: positions.reduce((sum, position) => sum + position.x, 0) / positions.length,
            y: positions.reduce((sum, position) => sum + position.y, 0) / positions.length
          });
          if (children.length === 0) return 0;
          const before = center(children.map((child) => stoppedPositions[child.id]));
          const after = center(children);
          return Math.max(...children.map((child) => Math.hypot(
            child.x - after.x - stoppedPositions[child.id].x + before.x, child.y - after.y - stoppedPositions[child.id].y + before.y)));
        });
        return {
          selected: JSON.parse(map.currentSignature())[0],
          movedAfterStop: Math.min(...movedInBoxes),
          elementCount: map.elementIds().length,
          // 重なっている要素の組の数。計算前の要素は、箱の中央に集まっていて重なる。
          overlaps,
          // 止める前の移動先との差の最大。
          fromTarget: distances.length > 0 ? Math.max(...distances) : null,
          // 並べ直した huge.c の箱の、要素の列の数。
          hugeColumns: new Set((map.childPositions('libsrc/huge.c') || []).map((child) => Math.round(child.x))).size
        };
      }, interrupted.targets || null, interrupted.stoppedPositions || null);
      const isVisibleAfterReturn = await returnFromList();
      return Object.assign({
        caught: interrupted.caught, stopped: interrupted.stopped, remaining: interrupted.remaining, movingAfter: interrupted.movingAfter
      }, state, { isDone, isVisibleAfterReturn });
    };
    // 選択を解除した状態から interruptInPage を行う。操作の時機を逃した場合は、やり直す。
    const interrupt = async (start, phase, action) => {
      let interrupted = null;
      for (let attempt = 0; attempt < 5 && !(interrupted && interrupted.caught); attempt++) {
        await waitDone();
        await api('clearSelection');
        await waitDone();
        interrupted = await page.evaluate(interruptInPage, start, phase, action);
      }
      return settle(interrupted);
    };

    await waitDone(30000);
    result.returnedWithoutSelection = await returnFromList();
    await api('selectElement', 'few');
    await waitDone();
    result.returnedWithSelection = await returnFromList();

    result.pressSelected = await interrupt('few', 'moving', { type: 'press', id: 'few' });
    result.pressOther = await interrupt('few', 'moving', { type: 'press', id: 'user_1_3' });
    result.pressDuringLayout = await interrupt('few', 'layout', { type: 'press', id: 'few' });
    // 300 個を超える要素へ選択が変わるときも、箱を並べ直し終わる。
    result.pressMany = await interrupt('few', 'moving', { type: 'press', id: 'many' });
    result.drag = await interrupt('few', 'moving', { type: 'press', id: 'few', drag: { x: 40, y: 30 } });
    result.save = await interrupt('few', 'moving', { type: 'save' });
    result.relayoutWhileMoving = await interrupt('few', 'moving', { type: 'relayout' });
    result.relayoutDuringLayout = await interrupt('few', 'layout', { type: 'relayout' });
    result.relayoutAfterKindChange = await interrupt('[data-kind="macro"]', 'moving', { type: 'relayout' });
    return result;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  if (!process.argv[2]) {
    console.error('usage: node overview_interrupt_probe.js <index.html path>');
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
