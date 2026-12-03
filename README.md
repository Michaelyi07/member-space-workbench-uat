# Workbench Cross-Browser Compatibility Check (S4-UAT-008)

UAT deliverable: a mock employee workbench (15 pages, React + TypeScript + TDesign, fictional data only) plus an automated cross-browser sweep that produces a **120-cell compatibility matrix** (4 browsers × 2 versions × 15 pages), an **issue list** (screenshots, repro steps, severity per unified rubric) and a **run sheet**.

All data is fictional. No real personal or enterprise information; no client name appears anywhere in this repository.

## Deliverables

| Path | Content |
|---|---|
| `docs/兼容性矩阵与问题清单.xlsx` | The Excel deliverable: 说明与分级标准 / 兼容性矩阵（120 格，pass/partial/fail + 失败项点名）/ 检查项明细（840 行逐项记录）/ RunSheet / 问题清单（S1-S4 统一分级） |
| `workbench/` | The system under test: mock workbench, 15 pages（登录、会员列表、会员 360、SOP 执行页、商机看板、招商漏斗、报价单、房态、驾驶舱、知识问答、复核队列、设置、消息中心、任务中心、资源库）。每页含「兼容性组件自检区」，覆盖 7 个检查项：布局、表单输入、拖拽、弹窗、文件上传与下载、日期选择、⌘K 命令面板 |
| `tests/sweep.mjs` | Playwright sweep for Chromium-family columns (Chrome / Edge / bundled Chromium), 15 pages × 7 check items, screenshots on failure, per-cell JSON results |
| `tests/sweep_selenium.mjs` | Selenium WebDriver sweep for official Firefox columns (geckodriver) |
| `tests/sweep_lt.py` | Selenium sweep for the Safari columns — real Safari on real macOS via the LambdaTest/TestMu AI cloud grid |
| `tests/gen_matrix.py` | Regenerates the Excel workbook from `results/*.json` |
| `results/` | Raw per-browser JSON results (one file per browser column, 15 pages × 7 checks each) |
| `screenshots/` | Failure screenshots captured by the sweeps (evidence for the issue list) |

## Test matrix (2026-12-03)

| Column | Version | Platform | Engine |
|---|---|---|---|
| Chrome 158.0.8127.107 | Stable | Windows 10/11 x64 | Playwright (channel chrome) |
| Chrome 157.0.8103.78 | previous major | Windows 10/11 x64 | Playwright (official Chrome for Testing build) |
| Edge 158.0.4370.45 | Stable | Windows 10/11 x64 | Playwright (channel msedge) |
| Edge 159.0.4402.36 | Beta | Windows 10/11 x64 | Playwright (official Edge Beta MSI) |
| Firefox 161.0.1 | latest | Windows 10/11 x64 | Selenium + geckodriver (official Firefox binary) |
| Firefox 160.0.1 | previous major | Windows 10/11 x64 | Selenium + geckodriver (official Firefox binary) |
| Safari 27.0 | latest | macOS (real Mac, cloud) | Selenium over LambdaTest grid |
| Safari 26.4 | previous | macOS (real Mac, cloud) | Selenium over LambdaTest grid (platform list nominally 26.0; actual session UA served 26.4) |

Version sourcing notes (honesty disclosures):

- Chrome 157 comes from Google's official **Chrome for Testing** archive (`storage.googleapis.com/chrome-for-testing-public`); the 158 column uses the installed Stable build of the exact same version number.
- Microsoft no longer distributes Edge 157 Stable installers (the EdgeUpdates API lists only the current Stable 158.0.4370.45), so the second Edge column uses the latest **Beta 159.0.4402.36** — the two most recent Edge builds publicly distributed.
- Firefox 160.0.1 / 161.0.1 are official release installers, unpacked and run as portable binaries.
- Safari versions were validated against the grid's live platform list on 2026-12-03 (`GET /automation/api/v1/platforms`): Safari 27.0 and Safari 26.x are the two most recent Safari versions offered on real macOS. The Tahoe platform nominally lists 26.0, but the actual session served **26.4** (per session user-agent) — the matrix labels the actually-served version.

## Running

Prereqs: Node 22, Python 3.11+, npm.

```bash
# 1) build & serve the workbench
cd workbench
npm install
npm run build
npx vite preview --port 4173   # local reproduction of the deployed Pages build

# 2) install test deps
cd ../tests
npm install                # playwright + selenium-webdriver + geckodriver
npx playwright install chromium firefox webkit

# 3) run a column (examples)
node sweep.mjs --engine chrome --label "Chrome 158.0.8127.107 (Stable)" --out ../results/chrome_158.json
node sweep_selenium.mjs --exe "C:/path/to/firefox.exe" --label "Firefox 161.0.1" --out ../results/firefox_161.json
# Safari columns need a LambdaTest account: put the access key in tests/lt_creds.json, then
python sweep_lt.py "MacOS Golden Gate" "27.0" ../results/safari_27.json

# 4) regenerate the Excel deliverable
python gen_matrix.py       # writes docs/兼容性矩阵与问题清单.xlsx
```

Single-page debug mode: `UAT_ONLY_PAGE=登录 node sweep.mjs ...`（Python 版传第 4 个参数）。

## Deployment used during the test

The sweeps ran against the public GitHub Pages deployment of this repo's `gh-pages` branch (the cloud-hosted Safari sessions on real macOS need a publicly reachable URL). The same build can be reproduced offline by serving `workbench/dist` locally with `npx vite preview --port 4173`.

## Check-item methodology (honest disclosures)

- **拖拽**: native mouse drag is attempted first (Playwright `dragTo`); engines that don't synthesize HTML5 DnD from mouse events fall back to synthetic `DragEvent` dispatch with a real `DataTransfer` — the same application event handlers are exercised. Pass criterion: the dragged item leaves its original position and all three items remain present.
- **文件上传与下载**: upload uses `DataTransfer` injection of a `File` object firing `change` (uniform across engines; required on cloud VMs without a local filesystem). Download is a Blob + `<a download>` click, verified both by the app status text and the `__uatDownloadDone` flag.
- **⌘K 命令面板**: triggered with Ctrl+K (Windows) / ⌘K (macOS). On the macOS cloud sessions, synthesized CJK typing is unreliable, so the query string is injected through React's native value setter + `input` event; filtering and navigation run through real interactions.
- **截图**: full-page screenshots are captured automatically on every failed check into `screenshots/`; filenames are recorded in the result JSONs and the Excel issue list. This run (2026-12-03) had no failing checks, so the directory is intentionally empty.

## Acceptance criteria mapping

| AC (ticket原文) | Where |
|---|---|
| 1. 矩阵覆盖 4 个浏览器 × 2 个版本 × 15 个页面 | Excel sheet「兼容性矩阵」— 15 rows × 8 columns = 120 cells, no empty cell; partial cells name the failing check item |
| 2. 每个问题都有截图与复现步骤 | Excel sheet「问题清单」— per issue: page / browser+version / check item / severity / screenshot path (in `screenshots/`) / numbered repro via README / observed vs expected; S1/S2 link back to the matrix cell |
| 3. 严重程度按统一分级标准标注 | Excel sheet「说明与分级标准」— S1 阻塞 / S2 主要 / S3 轻微 / S4 外观 definitions + assignment rules |

## Fictional-data & stub notes

All member/organization/opportunity/room data in `workbench/src/data.ts` is invented (测试会员甲/乙…, 示例科技（虚构）…). Amounts are stored as integer cents. No backend is required — every page runs on in-memory mock data, so no S2-WB dependency is needed to execute the sweep.
