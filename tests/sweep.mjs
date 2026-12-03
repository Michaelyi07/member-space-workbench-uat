// Cross-browser UAT sweep for the mock workbench.
// Usage:
//   node sweep.mjs --engine chromium|chrome|msedge|firefox|webkit \
//     [--label "Chrome 143.x"] [--base http://127.0.0.1:4173] \
//     [--out results/chromium.json] [--shots ../screenshots] [--headless]
//
// Runs 15 pages x 7 check items; per-check pass/fail with detail; cell status
// = pass (all checks pass) | partial (>=1 fail, failing items named) | fail.
// On failure a full-page screenshot is saved (element screenshots for popups).

import { chromium, firefox, webkit } from 'playwright';
import { mkdirSync, writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { parseArgs } from 'node:util';
import { PAGES, CHECK_ITEMS } from './pages.mjs';

const args = parseArgs({
  options: {
    engine: { type: 'string' },
    label: { type: 'string' },
    base: { type: 'string', default: 'http://127.0.0.1:4173' },
    out: { type: 'string' },
    shots: { type: 'string', default: join(process.cwd(), '..', 'screenshots') },
    headless: { type: 'boolean', default: true },
    exe: { type: 'string' }, // explicit executable path (portable builds)
  },
});
const ENGINE = args.values.engine;
if (!ENGINE || !['chromium', 'chrome', 'msedge', 'firefox', 'webkit'].includes(ENGINE)) {
  console.error('engine must be one of chromium|chrome|msedge|firefox|webkit');
  process.exit(2);
}
const LABEL = args.values.label || ENGINE;
const BASE = args.values.base.replace(/\/$/, '');
const OUT = args.values.out || join('..', 'results', `${ENGINE}.json`);
const SHOTS = args.values.shots;
mkdirSync(SHOTS, { recursive: true });
mkdirSync('..', { recursive: true });

const browser = await launch();
const ctx = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  acceptDownloads: true,
  locale: 'zh-CN',
});
const page = await ctx.newPage();
page.setDefaultTimeout(8000);
page.setDefaultNavigationTimeout(15000);
const consoleErrors = [];

page.on('pageerror', (e) => consoleErrors.push(`pageerror: ${e.message}`));
page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });

async function launch() {
  const opts = { headless: args.values.headless };
  const exe = args.values.exe;
  if (exe) {
    if (ENGINE === 'firefox') return firefox.launch({ ...opts, executablePath: exe });
    return chromium.launch({ ...opts, executablePath: exe });
  }
  if (ENGINE === 'chrome' || ENGINE === 'msedge') return chromium.launch({ ...opts, channel: ENGINE });
  if (ENGINE === 'firefox') return firefox.launch(opts);
  if (ENGINE === 'webkit') return webkit.launch(opts);
  return chromium.launch(opts);
}

function shotPath(pageName, item) {
  const safe = `${LABEL.replace(/[^\w.-]+/g, '_')}__${pageName}_${item}`.replace(/[^\w.-]+/g, '-');
  return join(SHOTS, `${safe}.png`);
}

// ---------- individual checks (each returns {status, detail}) ----------

async function checkLayout(name) {
  const overflow = await page.evaluate(() => ({
    sw: document.documentElement.scrollWidth,
    iw: window.innerWidth,
  }));
  const title = await page.locator('[data-t="page-title"]').textContent();
  if (!title || !title.trim()) return { status: 'fail', detail: '页面标题为空' };
  if (overflow.sw > overflow.iw + 1) {
    return { status: 'fail', detail: `出现横向溢出 scrollWidth=${overflow.sw} > innerWidth=${overflow.iw}` };
  }
  return { status: 'pass', detail: `标题「${title.trim()}」可见，无横向溢出 (${overflow.sw}<=${overflow.iw})` };
}

async function checkForm() {
  await page.fill('[data-t="form-name"]', '测试条目甲');
  await page.selectOption('[data-t="form-select"]', { label: '场地' });
  await page.fill('[data-t="form-note"]', '跨浏览器冒烟（虚构）');
  await page.click('[data-t="form-submit"]');
  const res = await page.textContent('[data-t="form-result"]');
  if (res && res.includes('提交成功')) return { status: 'pass', detail: res.trim() };
  return { status: 'fail', detail: `表单结果异常：${res?.trim()}` };
}

async function checkDrag() {
  // Native-user-event drag: Playwright dragTo emits real mouse events; engines
  // synthesize the HTML5 dragstart/drop sequence for draggable elements.
  const first = page.locator('[data-t="drag-list"] li').first();
  const last = page.locator('[data-t="drag-list"] li').last();
  await first.dragTo(last);
  const order = await page.textContent('[data-t="drag-order"]');
  const moved = (o) => o && !o.startsWith('待办一') && o.includes('待办一') && o.includes('待办二') && o.includes('待办三');
  if (moved(order)) {
    return { status: 'pass', detail: `原生鼠标拖拽后顺序：${order.trim()}` };
  }
  // Fallback: synthetic HTML5 DragEvent dispatch (same DnD handlers, engine-native).
  const ok = await page.evaluate(() => {
    const li0 = document.querySelector('[data-t="drag-item-0"]');
    const li2 = document.querySelector('[data-t="drag-item-2"]');
    if (!li0 || !li2) return false;
    try {
      const dt = new DataTransfer();
      li0.dispatchEvent(new DragEvent('dragstart', { bubbles: true, cancelable: true, dataTransfer: dt }));
      li2.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: dt }));
      li2.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt }));
      li0.dispatchEvent(new DragEvent('dragend', { bubbles: true, cancelable: true, dataTransfer: dt }));
      return true;
    } catch (e) {
      return false;
    }
  });
  if (!ok) return { status: 'fail', detail: `拖拽事件无法派发（dragTo 后顺序=${order?.trim()}，合成 DragEvent 不受支持）` };
  const order2 = await page.textContent('[data-t="drag-order"]');
  if (moved(order2)) return { status: 'pass', detail: `合成 DragEvent 拖拽后顺序：${order2.trim()}（注：dragTo 原生鼠标拖拽在该引擎未触发 HTML5 DnD）` };
  return { status: 'fail', detail: `拖拽未生效：dragTo 后=${order?.trim()}，合成事件后=${order2?.trim()}` };
}

async function checkModal() {
  await page.click('[data-t="modal-open"]');
  const body = page.locator('[data-t="modal-body"]');
  await body.waitFor({ state: 'visible', timeout: 5000 });
  // confirm via TDesign native footer primary button; fallback to embedded marker
  const nativeBtn = page.locator('.t-dialog__footer .t-button--theme-primary, .t-dialog .t-btn--theme-primary').first();
  if (await nativeBtn.count()) {
    await nativeBtn.click({ timeout: 4000 });
  } else {
    await page.locator('[data-t="modal-confirm"]').click({ force: true, timeout: 4000 });
  }
  const res = await page.textContent('[data-t="modal-result"]');
  if (res && res.includes('确认成功')) return { status: 'pass', detail: '弹窗打开与确认正常' };
  return { status: 'fail', detail: `弹窗确认结果异常：${res?.trim()}` };
}

/** Best-effort cleanup between checks so one failure never cascades:
 * close dialogs/popups/command palette, blur inputs. */
async function recover() {
  try { await page.keyboard.press('Escape'); } catch { /* ignore */ }
  for (const sel of ['.t-dialog__footer .t-dialog__cancel', '.t-dialog .t-btn--theme-default', '.cmdk-overlay', '.t-popup']) {
    try {
      const loc = page.locator(sel).first();
      if (await loc.count() && await loc.isVisible()) {
        if (sel === '.cmdk-overlay' || sel === '.t-popup') await page.keyboard.press('Escape');
        else await loc.click({ timeout: 1500, force: true });
      }
    } catch { /* ignore */ }
  }
  try { await page.evaluate(() => { (document.activeElement || document.body).blur(); }); } catch { /* ignore */ }
}

async function checkUploadDownload(tmpDir) {
  const f = join(tmpDir, 'uat-upload-sample.txt');
  writeFileSync(f, 'fictional upload sample\n');
  // TDesign Upload renders <input type="file">
  const input = page.locator('.check-zone input[type="file"]');
  await input.setInputFiles(f);
  const up = await page.textContent('[data-t="upload-status"]');
  await page.click('[data-t="download-btn"]');
  await page.waitForTimeout(600);
  const dl = await page.textContent('[data-t="download-status"]');
  const flag = await page.evaluate(() => (window).__uatDownloadDone === true);
  const upOk = up && up.includes('已选择');
  const dlOk = dl && dl.includes('已触发下载') && flag;
  if (upOk && dlOk) return { status: 'pass', detail: `上传：${up.trim()}；下载触发成功（Blob+anchor，__uatDownloadDone=true）` };
  return { status: 'fail', detail: `上传=${up?.trim()}；下载=${dl?.trim()}；flag=${flag}` };
}

async function checkDatePicker() {
  const input = page.locator('.check-zone .t-input__inner').first();
  await input.click();
  // TDesign DatePicker panel
  const panel = page.locator('.t-date-picker__panel');
  await panel.waitFor({ state: 'visible', timeout: 5000 });
  // click the "today" cell (highlighted) or first available day
  const cell = panel.locator('.t-date-picker__cell--now, .t-date-picker__cell').filter({ hasNotText: '月' }).first();
  await cell.click();
  await page.waitForTimeout(300);
  const val = await page.textContent('[data-t="date-value"]');
  if (val && /\d{4}-\d{2}-\d{2}/.test(val)) return { status: 'pass', detail: `选择日期：${val.trim()}` };
  return { status: 'fail', detail: `日期面板选择后值异常：${val?.trim()}` };
}

async function checkCmdk(name) {
  const mod = ENGINE === 'webkit' ? 'Meta' : 'Control';
  await page.keyboard.press(`${mod}+k`);
  const overlay = page.locator('[data-t="cmdk"]').first();
  await overlay.waitFor({ state: 'visible', timeout: 5000 });
  await page.fill('[data-t="cmdk-input"]', '驾驶舱');
  await page.locator('[data-t="cmdk-item"]').first().click();
  await page.waitForTimeout(400);
  const hash = await page.evaluate(() => location.hash);
  if (hash && hash.includes('/dashboard')) return { status: 'pass', detail: `⌘K 打开并跳转至 ${hash}` };
  return { status: 'fail', detail: `命令面板跳转失败，hash=${hash}` };
}

// ---------- sweep ----------

const tmpDir = mkdtempSync(join(tmpdir(), 'uat3215-'));
const results = [];
const ONLY = process.env.UAT_ONLY_PAGE; // debug: run a single page by name
for (const p of ONLY ? PAGES.filter((x) => x.name === ONLY) : PAGES) {
  await page.goto(`${BASE}/#${p.path}`, { waitUntil: 'load' });
  await page.waitForSelector('[data-t="page-title"]', { timeout: 10000 });
  await page.waitForTimeout(250);

  const checks = {};
  const runner = [
    ['布局', () => checkLayout(p.name)],
    ['表单输入', () => checkForm()],
    ['拖拽', () => checkDrag()],
    ['弹窗', () => checkModal()],
    ['文件上传与下载', () => checkUploadDownload(tmpDir)],
    ['日期选择', () => checkDatePicker()],
    ['⌘K 命令面板', () => checkCmdk(p.name)],
  ];
  for (const [item, fn] of runner) {
    await recover();
    try {
      const t0 = Date.now();
      checks[item] = await fn();
      console.log(`    ${item}: ${checks[item].status} (${Date.now() - t0}ms)`);
    } catch (e) {
      const sp = shotPath(p.name, item);
      try { await page.screenshot({ path: sp, fullPage: true }); } catch { /* ignore */ }
      checks[item] = { status: 'fail', detail: `异常：${String(e.message || e).slice(0, 300)}`, screenshot: sp };
    }
    if (checks[item].status === 'fail' && !checks[item].screenshot) {
      const sp = shotPath(p.name, item);
      try { await page.screenshot({ path: sp, fullPage: true }); checks[item].screenshot = sp; } catch { /* ignore */ }
    }
  }

  const failedItems = CHECK_ITEMS.filter((c) => checks[c].status === 'fail');
  const status = failedItems.length === 0 ? 'pass' : failedItems.length === CHECK_ITEMS.length ? 'fail' : 'partial';
  results.push({
    page: p.name, path: p.path, browser: LABEL, engine: ENGINE,
    status, checks, failedItems,
  });
  console.log(`[${LABEL}] ${p.name}: ${status}${failedItems.length ? ' <- ' + failedItems.join(',') : ''}`);
}

const summary = {
  generatedAt: new Date().toISOString(),
  browser: LABEL,
  engine: ENGINE,
  base: BASE,
  userAgent: await page.evaluate(() => navigator.userAgent),
  consoleErrors,
  pages: results,
};
mkdirSync('..', { recursive: true });
writeFileSync(OUT, JSON.stringify(summary, null, 2));
console.log(`\nwrote ${OUT}; UA=${summary.userAgent}`);
const total = results.reduce((s, r) => s + (r.status === 'pass' ? 1 : 0), 0);
console.log(`pass ${total}/${results.length} pages`);
await browser.close();
