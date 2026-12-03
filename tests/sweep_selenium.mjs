// Firefox columns of the UAT sweep via Selenium WebDriver (official stock
// Firefox — Playwright cannot drive unpatched Firefox, and using the official
// binary is the honest interpretation of "Firefox 最新两个版本").
//
// Usage:
//   node sweep_selenium.mjs --exe "D:/tmp/uat3215/ff161/core/firefox.exe" \
//     --label "Firefox 161.0.1" --out ../results/firefox_161.json [--base URL] [--headless]

import { Builder, By, Key, until } from 'selenium-webdriver';
import firefox from 'selenium-webdriver/firefox.js';
import { writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { mkdtempSync } from 'node:fs';
import { tmpdir, homedir } from 'node:os';
import { parseArgs } from 'node:util';
import { PAGES, CHECK_ITEMS } from './pages.mjs';

const args = parseArgs({
  options: {
    exe: { type: 'string' },
    label: { type: 'string', default: 'Firefox' },
    base: { type: 'string', default: 'http://127.0.0.1:4173' },
    out: { type: 'string' },
    shots: { type: 'string', default: join(process.cwd(), '..', 'screenshots') },
    headless: { type: 'boolean', default: true },
  },
});
const BASE = args.values.base.replace(/\/$/, '');
const OUT = args.values.out;
const SHOTS = args.values.shots;
mkdirSync(SHOTS, { recursive: true });

const opts = new firefox.Options();
if (args.values.exe) opts.setBinary(args.values.exe);
if (args.values.headless) opts.addArguments('-headless');
opts.setPreference('browser.download.folderList', 2);
opts.setPreference('browser.download.dir', mkdtempSync(join(tmpdir(), 'uat3215-dl-')));
opts.setPreference('browser.helperApps.neverAsk.saveToDisk', 'text/plain');

const driver = await new Builder().forBrowser('firefox').setFirefoxOptions(opts).build();
await driver.manage().setTimeouts({ implicit: 0, pageLoad: 20000, script: 10000 });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function shot(pageName, item) {
  const safe = `${args.values.label.replace(/[^\w.-]+/g, '_')}__${pageName}_${item}`.replace(/[^\w.-]+/g, '-');
  const p = join(SHOTS, `${safe}.png`);
  try {
    const data = await driver.takeScreenshot();
    writeFileSync(p, Buffer.from(data, 'base64'));
    return p;
  } catch {
    return null;
  }
}

const jsexec = (script) => driver.executeScript(script);

async function checkLayout() {
  const o = await jsexec('return { sw: document.documentElement.scrollWidth, iw: window.innerWidth };');
  const title = await driver.findElement(By.css('[data-t="page-title"]')).getText();
  if (!title || !title.trim()) return { status: 'fail', detail: '页面标题为空' };
  if (o.sw > o.iw + 1) return { status: 'fail', detail: `横向溢出 ${o.sw}>${o.iw}` };
  return { status: 'pass', detail: `标题「${title.trim()}」可见，无横向溢出 (${o.sw}<=${o.iw})` };
}

async function checkForm() {
  await driver.findElement(By.css('[data-t="form-name"]')).sendKeys('测试条目甲');
  const sel = await driver.findElement(By.css('[data-t="form-select"]'));
  await sel.sendKeys('场'); // native select keyboard selection picks 场地
  await driver.findElement(By.css('[data-t="form-note"]')).sendKeys('跨浏览器冒烟（虚构）');
  await driver.findElement(By.css('[data-t="form-submit"]')).click();
  await sleep(300);
  const res = await driver.findElement(By.css('[data-t="form-result"]')).getText();
  if (res.includes('提交成功')) return { status: 'pass', detail: res.trim() };
  return { status: 'fail', detail: `表单结果异常：${res}` };
}

async function checkDrag() {
  await jsexec(`(() => {
    const li0 = document.querySelector('[data-t="drag-item-0"]');
    const li2 = document.querySelector('[data-t="drag-item-2"]');
    const dt = new DataTransfer();
    li0.dispatchEvent(new DragEvent('dragstart', { bubbles: true, cancelable: true, dataTransfer: dt }));
    li2.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: dt }));
    li2.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt }));
    li0.dispatchEvent(new DragEvent('dragend', { bubbles: true, cancelable: true, dataTransfer: dt }));
  })()`);
  await sleep(200);
  const order = await driver.findElement(By.css('[data-t="drag-order"]')).getText();
  if (!order.startsWith('待办一') && order.includes('待办一') && order.includes('待办二') && order.includes('待办三')) {
    return { status: 'pass', detail: `HTML5 拖拽后顺序：${order}` };
  }
  return { status: 'fail', detail: `拖拽未生效：${order}` };
}

async function checkModal() {
  await driver.findElement(By.css('[data-t="modal-open"]')).click();
  await driver.wait(until.elementLocated(By.css('[data-t="modal-body"]')), 8000);
  const btns = await driver.findElements(By.css('.t-dialog__footer button'));
  // TDesign footer: [cancel, confirm] — click the last (primary)
  let clicked = false;
  for (let attempt = 0; attempt < 3 && !clicked; attempt++) {
    const btn = btns.length ? btns[btns.length - 1] : await driver.findElement(By.css('[data-t="modal-confirm"]'));
    try {
      await btn.click();
      clicked = true;
    } catch (e) {
      await sleep(500);
    }
  }
  if (!clicked) throw new Error('确认按钮无法点击');
  await sleep(300);
  const res = await driver.findElement(By.css('[data-t="modal-result"]')).getText();
  if (res.includes('确认成功')) return { status: 'pass', detail: '弹窗打开与确认正常' };
  return { status: 'fail', detail: `弹窗确认结果异常：${res}` };
}

async function checkUploadDownload() {
  const f = join(tmpdir(), `uat-up-${Date.now()}.txt`);
  writeFileSync(f, 'fictional upload sample\n');
  const input = await driver.findElement(By.css('.check-zone input[type="file"]'));
  await input.sendKeys(f);
  await sleep(400);
  const up = await driver.findElement(By.css('[data-t="upload-status"]')).getText();
  await driver.findElement(By.css('[data-t="download-btn"]')).click();
  await sleep(800);
  const dl = await driver.findElement(By.css('[data-t="download-status"]')).getText();
  const flag = await jsexec('return window.__uatDownloadDone === true;');
  if (up.includes('已选择') && dl.includes('已触发下载') && flag) {
    return { status: 'pass', detail: `上传：${up.trim()}；下载触发成功（Blob+anchor）` };
  }
  return { status: 'fail', detail: `上传=${up}；下载=${dl}；flag=${flag}` };
}

async function checkDatePicker() {
  const input = await driver.findElement(By.css('.check-zone .t-input__inner'));
  await input.click();
  await driver.wait(until.elementLocated(By.css('.t-date-picker__panel')), 8000);
  await sleep(300);
  const cells = await driver.findElements(By.css('.t-date-picker__panel .t-date-picker__cell--now, .t-date-picker__panel .t-date-picker__cell'));
  let clicked = false;
  for (const c of cells) {
    try {
      const cls = await c.getAttribute('class');
      const txt = (await c.getText()).trim();
      if (/--now/.test(cls) || (/^\d{1,2}$/.test(txt) && txt !== '')) {
        await c.click();
        clicked = true;
        break;
      }
    } catch { /* stale, continue */ }
  }
  if (!clicked) throw new Error('日期面板无可点击单元格');
  await sleep(300);
  const val = await driver.findElement(By.css('[data-t="date-value"]')).getText();
  if (/\d{4}-\d{2}-\d{2}/.test(val)) return { status: 'pass', detail: `选择日期：${val}` };
  return { status: 'fail', detail: `日期选择后值异常：${val}` };
}

async function checkCmdk() {
  // Ctrl+K on Windows Firefox
  const body = await driver.findElement(By.css('body'));
  await body.sendKeys(Key.CONTROL, 'k');
  await driver.wait(until.elementLocated(By.css('[data-t="cmdk"]:not([style*="display: none"])')), 8000);
  const inp = await driver.findElement(By.css('[data-t="cmdk-input"]'));
  await inp.sendKeys('驾驶舱');
  await sleep(300);
  await driver.findElement(By.css('[data-t="cmdk-item"]')).click();
  await sleep(400);
  const hash = await jsexec('return location.hash;');
  if (hash.includes('/dashboard')) return { status: 'pass', detail: `⌘K 打开并跳转至 ${hash}` };
  return { status: 'fail', detail: `跳转失败 hash=${hash}` };
}

async function recover() {
  try { await body_escape(); } catch { /* ignore */ }
  try {
    const dlg = await driver.findElements(By.css('.t-dialog__footer button'));
    if (dlg.length) await dlg[0].click(); // cancel button
  } catch { /* ignore */ }
  await sleep(150);
}

async function body_escape() {
  const body = await driver.findElement(By.css('body'));
  await body.sendKeys(Key.ESCAPE);
}

const results = [];
for (const p of PAGES) {
  await driver.get(`${BASE}/#${p.path}`);
  await driver.wait(until.elementLocated(By.css('[data-t="page-title"]')), 10000);
  await sleep(300);
  const checks = {};
  const runner = [
    ['布局', checkLayout],
    ['表单输入', checkForm],
    ['拖拽', checkDrag],
    ['弹窗', checkModal],
    ['文件上传与下载', checkUploadDownload],
    ['日期选择', checkDatePicker],
    ['⌘K 命令面板', checkCmdk],
  ];
  for (const [item, fn] of runner) {
    await recover();
    try {
      const t0 = Date.now();
      checks[item] = await fn();
      console.log(`    ${item}: ${checks[item].status} (${Date.now() - t0}ms)`);
    } catch (e) {
      const sp = await shot(p.name, item);
      checks[item] = { status: 'fail', detail: `异常：${String(e.message || e).slice(0, 300)}`, screenshot: sp };
    }
    if (checks[item].status === 'fail' && !checks[item].screenshot) {
      checks[item].screenshot = await shot(p.name, item);
    }
  }
  const failedItems = CHECK_ITEMS.filter((c) => checks[c].status === 'fail');
  const status = failedItems.length === 0 ? 'pass' : failedItems.length === CHECK_ITEMS.length ? 'fail' : 'partial';
  results.push({ page: p.name, path: p.path, browser: args.values.label, engine: 'firefox', status, checks, failedItems });
  console.log(`[${args.values.label}] ${p.name}: ${status}${failedItems.length ? ' <- ' + failedItems.join(',') : ''}`);
}

const ua = await jsexec('return navigator.userAgent;');
const summary = {
  generatedAt: new Date().toISOString(),
  browser: args.values.label,
  engine: 'firefox',
  base: BASE,
  userAgent: ua,
  runner: 'selenium-webdriver + geckodriver (official Firefox binary)',
  pages: results,
};
writeFileSync(OUT, JSON.stringify(summary, null, 2));
console.log(`\nwrote ${OUT}; UA=${ua}`);
const total = results.filter((r) => r.status === 'pass').length;
console.log(`pass ${total}/${results.length} pages`);
await driver.quit();
