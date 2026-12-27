'use strict';

// 全体マップを保存する SVG が、画面と PNG に一致することを確認するプローブ。
//
// 確認内容:
//   1. 背景のメニューから保存した PNG と SVG を、マップ全体と表示範囲のそれぞれで、点ごとに比べる。
//      選択なし、要素を選択して「すべて」を表示、同じ状態で 3 倍に拡大、暗いテーマの 4 通りで比べる。
//   2. 表示範囲の SVG に、範囲の外の要素の文字が含まれない。
//   3. 折り返した行の末尾に残る空白が、SVG でも canvas と同じ幅を取る。
//   4. SVG を作った後も、画面のマップと PNG が変わらない。
//   5. SVG の描画先にない操作が呼ばれるとエラーになり、Path2D の設定が元に戻る。
//
// argv: index.html パス、選択する要素の id、箱の分け方 (file か group)、比べる対象 (all か shapes)。
// shapes では文字を隠し、図形と線だけを比べる。結果は "RESULT " 接頭辞付き JSON 1 行。

const path = require('path');

const { resolvePuppeteer } = require('./resolve-puppeteer');

// 色の成分のどれかが、この値を超えて違う点を数える。縁をなめらかにする処理の差は、これより小さいことが多い。
const COLOR_TOLERANCE = 48;

// 全体マップの配置の計算と動きが終わり、いまの選択と表示条件を反映するまで待つ。
async function waitForMap(page) {
  await page.waitForFunction(() => {
    const api = window.depReportOverviewTestApi;
    return api && api.elementCount() > 0 && !api.isInitializing() && !api.isRelayoutHidden() && !api.isLayoutRunning() &&
      !api.isPositionAnimationActive() && api.renderedSignature() === api.currentSignature();
  }, { timeout: 30000, polling: 50 });
  // 色が変わる動きも終わるまで待つ。
  await page.waitForFunction(() => !document.getElementById('overviewGraph')._cyreg.cy.elements().is(':animated'),
    { timeout: 30000, polling: 50 });
}

// メニューの項目を押して保存し、保存したファイルの名前と中身の URL を window.__saved に残す。
async function hookDownloads(page) {
  await page.evaluateOnNewDocument(() => {
    window.__DEP_REPORT_TEST__ = true;
    window.__saved = [];
    window.__blobs = new Map();
    const createObjectURL = URL.createObjectURL.bind(URL);
    URL.createObjectURL = (blob) => {
      const url = createObjectURL(blob);
      window.__blobs.set(url, blob);
      return url;
    };
    HTMLAnchorElement.prototype.click = function click() {
      window.__saved.push({ name: this.getAttribute('download'), url: this.href });
    };
    window.__save = (format, scope) => {
      window.__saved = [];
      document.querySelector('#overviewGraphMenu [data-' + format + '-scope="' + scope + '"]').click();
      if (window.__saved.length !== 1) throw new Error('保存したファイルが 1 つではありません: ' + window.__saved.length);
      return window.__saved[0];
    };
  });
}

// PNG と SVG を保存し、同じ大きさに描いて比べる。
async function compareImages(page, scope) {
  return page.evaluate(async (target, tolerance) => {
    const cy = document.getElementById('overviewGraph')._cyreg.cy;
    const png = window.__save('png', target);
    const svg = window.__save('svg', target);
    const markup = await window.__blobs.get(svg.url).text();
    const load = (url) => new Promise((resolve, reject) => {
      const image = new Image();
      image.onload = () => resolve(image);
      image.onerror = () => reject(new Error('画像を開けません: ' + target));
      image.src = url;
    });
    const pixels = (image) => {
      const canvas = document.createElement('canvas');
      canvas.width = image.naturalWidth;
      canvas.height = image.naturalHeight;
      const context = canvas.getContext('2d', { willReadFrequently: true });
      context.drawImage(image, 0, 0);
      return context.getImageData(0, 0, canvas.width, canvas.height).data;
    };
    const images = [await load(png.url), await load(svg.url)];
    const [first, second] = images.map(pixels);
    let different = 0;
    let painted = 0;
    for (let i = 0; i < first.length; i += 4) {
      const isFar = (a, b, c) => [0, 1, 2].some((channel) => Math.abs(a[i + channel] - b[c + channel]) > tolerance);
      if (first.length === second.length && isFar(first, second, i)) different += 1;
      // 左上の点は背景の色である。背景と違う点の数で、マップが描かれていることを確かめる。
      if (isFar(first, first, 0)) painted += 1;
    }
    const svgDocument = new DOMParser().parseFromString(markup, 'image/svg+xml');
    const texts = new Set(Array.from(svgDocument.querySelectorAll('text')).map((item) => item.textContent));
    // 末尾に空白がある文字の、SVG と canvas での幅の差。
    const measuring = document.createElement('canvas').getContext('2d');
    const placed = document.body.appendChild(document.importNode(svgDocument.documentElement, true));
    const trailingSpaceGaps = Array.from(placed.querySelectorAll('text')).filter((item) => item.textContent.endsWith(' ')).map((item) => {
      measuring.font = item.getAttribute('font-size') + 'px ' + item.getAttribute('font-family');
      return Math.abs(item.getComputedTextLength() - measuring.measureText(item.textContent).width);
    });
    placed.remove();
    const shapePaths = Array.from(svgDocument.querySelectorAll('g > *')).map((item) => item.getAttribute('d'));
    const nodes = cy.nodes(':visible').toArray();
    // 名前を折り返さない要素だけを、名前で探す。
    const hasText = (node) => texts.has(node.data('label'));
    const isOutside = (node) => {
      const box = node.renderedBoundingBox();
      return box.x2 < 0 || box.y2 < 0 || box.x1 > cy.width() || box.y1 > cy.height();
    };
    return {
      names: [png.name, svg.name],
      sizes: images.map((image) => [image.naturalWidth, image.naturalHeight]),
      differentRatio: different / (first.length / 4),
      paintedRatio: painted / (first.length / 4),
      // 線の角を伸ばす長さの上限。小さなマップでは点の差に現れにくいため、canvas の既定値と直接比べる。
      miterLimits: [measuring.miterLimit, Number(svgDocument.querySelector('g').getAttribute('stroke-miterlimit'))],
      // 塗りと枠線に分かれたまま続く、同じ形の数。
      repeatedPaths: shapePaths.filter((shape, index) => shape && shape === shapePaths[index - 1]).length,
      shapes: Array.from(new Set(nodes.map((node) => node.style('shape')))).sort(),
      outside: nodes.filter(isOutside).map((node) => node.data('label')).sort(),
      outsideInSvg: nodes.filter((node) => isOutside(node) && hasText(node)).map((node) => node.data('label')).sort(),
      textCount: texts.size,
      trailingSpaceGaps
    };
  }, scope, COLOR_TOLERANCE);
}

// 描き直しても変わらなくなってからの、画面の canvas と PNG の中身。
// Cytoscape.js は、倍率や色を変えた直後の描画と、要素の画像を作り直した後の描画で、1 点未満ずれることがある。
async function readSettledScreen(page) {
  let previous = await readScreen(page);
  for (let count = 0; count < 10; count += 1) {
    const current = await readScreen(page);
    if (current === previous) return current;
    previous = current;
  }
  throw new Error('画面の描画が落ち着きません');
}

// 画面の canvas と PNG の中身。
async function readScreen(page) {
  return page.evaluate(async () => {
    const cy = document.getElementById('overviewGraph')._cyreg.cy;
    cy.forceRender();
    await new Promise((resolve) => setTimeout(resolve, 300));
    return Array.from(document.querySelectorAll('#overviewGraph canvas')).map((canvas) => canvas.toDataURL())
      .concat([cy.png({ full: true })]).join('\n');
  });
}

async function run(reportPath, elementId, boxMode, target) {
  // GPU を使うと、PNG は GPU、比較のために描く SVG は CPU で描かれ、縁をなめらかにする処理が変わる。
  // PNG と SVG を同じ方法で描き、縁の処理の違いを比べないように、GPU を使わない。
  // GPU を使うブラウザーで保存した PNG と SVG の縁の差は、このプローブでは確かめない。
  const browser = await resolvePuppeteer().launch({ args: ['--no-sandbox', '--disable-gpu'] });
  const errors = [];
  const result = { pageErrors: errors, states: {} };
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1400, height: 1000 });
    // 結果が OS のテーマに左右されないように、明るいテーマで開く。暗いテーマは、この後の dark で比べる。
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: 'light' }]);
    page.on('pageerror', (e) => errors.push(String(e)));
    await hookDownloads(page);
    await page.goto('file://' + path.resolve(reportPath) +
      '#tab=overview&kinds=function,macro,constant,variable,enum,type,alias&scopes=public,app,module,file&box=' + boxMode, { waitUntil: 'load' });
    await waitForMap(page);
    const api = (name, ...args) => page.evaluate((method, values) => window.depReportOverviewTestApi[method](...values), name, args);
    const compare = async (name) => {
      await waitForMap(page);
      if (target === 'shapes') {
        await page.evaluate(() => document.getElementById('overviewGraph')._cyreg.cy.elements().style('text-opacity', 0));
      }
      result.states[name] = { full: await compareImages(page, 'full'), viewport: await compareImages(page, 'viewport') };
    };

    await compare('none');
    await api('setOverviewDepth', 'user', 'all');
    await api('setOverviewDepth', 'dependency', 'all');
    await api('selectElement', elementId);
    await compare('selected');
    await page.evaluate((id) => {
      const cy = document.getElementById('overviewGraph')._cyreg.cy;
      cy.zoom(3);
      cy.center(cy.getElementById(id));
    }, elementId);
    await compare('zoomed');
    await page.evaluate(() => document.getElementById('overviewGraph')._cyreg.cy.fit());
    await api('applyThemeForTest', 'dark');
    await compare('dark');

    const before = await readSettledScreen(page);
    await api('buildSvg', 'full');
    await api('buildSvg', 'viewport');
    result.isScreenKept = before === await readScreen(page);

    // 描画の処理が、描画先にない操作を呼び出した場合。
    result.unsupported = await page.evaluate(() => {
      const renderer = document.getElementById('overviewGraph')._cyreg.cy.renderer();
      const drawElements = renderer.drawElements;
      const states = {};
      const draws = {
        method: (context) => context.strokeRect(0, 0, 1, 1),
        composite: (context) => {
          context.globalCompositeOperation = 'destination-out';
          context.fillRect(0, 0, 1, 1);
        }
      };
      for (const [name, draw] of Object.entries(draws)) {
        const state = { isThrown: false, wasEnabled: renderer.path2dEnabled() };
        renderer.drawElements = (context) => {
          state.isEnabledWhileDrawing = renderer.path2dEnabled();
          draw(context);
        };
        try {
          window.depReportOverviewTestApi.buildSvg('full');
        } catch (error) {
          state.isThrown = true;
        }
        state.isEnabledAfter = renderer.path2dEnabled();
        states[name] = state;
      }
      renderer.drawElements = drawElements;
      return states;
    });
    return result;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  if (process.argv.length !== 6) {
    console.error('usage: node overview_svg_match_probe.js <index.html path> <element id> <file|group> <all|shapes>');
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
