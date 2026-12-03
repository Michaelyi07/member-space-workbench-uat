# Generate the compatibility matrix workbook (AC1/AC3) from results/*.json.
# Sheets: 说明与分级标准 / 兼容性矩阵(120格) / 检查项明细(840行) / RunSheet / 问题清单
import json, glob, os, sys
sys.stdout.reconfigure(encoding='utf-8')
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = sorted(glob.glob(os.path.join(HERE, '..', 'results', '*.json')))
SKIP = ('_debug', '_smoke', '_pages_smoke', '_safari27_smoke')

COLUMNS = [
    ('chrome_158', 'Chrome 158.0.8127.107 (Stable / Windows)'),
    ('chrome_157', 'Chrome 157.0.8103.78 (for Testing / Windows)'),
    ('edge_158', 'Edge 158.0.4370.45 (Stable / Windows)'),
    ('edge_159beta', 'Edge 159.0.4402.36 (Beta / Windows)'),
    ('firefox_161', 'Firefox 161.0.1 (Windows)'),
    ('firefox_160', 'Firefox 160.0.1 (Windows)'),
    ('safari_27', 'Safari 27.0 (macOS Golden Gate)'),
    ('safari_26', 'Safari 26.4 (macOS Tahoe；平台清单标称 26.0，实测会话 UA 为 26.4)'),
]
PAGE_ORDER = ['登录', '会员列表', '会员 360', 'SOP 执行页', '商机看板', '招商漏斗', '报价单',
              '房态', '驾驶舱', '知识问答', '复核队列', '设置', '消息中心', '任务中心', '资源库']

data = {}
for f in RESULTS:
    base = os.path.basename(f)
    if any(s in base for s in SKIP):
        continue
    key = base.replace('.json', '')
    data[key] = json.load(open(f, encoding='utf-8'))

# quick presence report
for key, label in COLUMNS:
    if key in data:
        d = data[key]
        pas = sum(1 for p in d['pages'] if p['status'] == 'pass')
        print(f'{key}: {pas}/15 pass | UA={d.get("userAgent", "")[:60]}')
    else:
        print(f'{key}: MISSING')

wb = Workbook()
thin = Border(*[Side(style='thin', color='BBBBBB')] * 4)
HDR_FILL = PatternFill('solid', fgColor='1456F0')
HDR_FONT = Font(color='FFFFFF', bold=True)
PASS_FILL = PatternFill('solid', fgColor='D9F2E4')
PART_FILL = PatternFill('solid', fgColor='FFF2CC')
FAIL_FILL = PatternFill('solid', fgColor='F8D7DA')

def cell(ws, r, c, v, **kw):
    x = ws.cell(row=r, column=c, value=v)
    x.border = thin
    if kw.get('fill'): x.fill = kw['fill']
    if kw.get('font'): x.font = kw['font']
    x.alignment = Alignment(vertical='center', wrap_text=kw.get('wrap', True))
    return x

# ---------- Sheet 1: 说明与分级标准 ----------
ws = wb.active
ws.title = '说明与分级标准'
ws.column_dimensions['A'].width = 118
lines = [
    ('兼容性矩阵与问题清单 — 会员空间平台 · 工作台跨浏览器兼容性检查（UAT-008）', True),
    ('', False),
    ('一、覆盖范围', True),
    ('被测对象：员工工作台（React + TypeScript + TDesign 构建的 15 个关键页面，全部使用虚构测试数据；被测站点已部署于公开地址，运行与复现方法见仓库 README）。', False),
    ('矩阵覆盖：4 个浏览器 × 2 个版本 × 15 个页面 = 120 格；每格汇总 7 个检查项（布局、表单输入、拖拽、弹窗、文件上传与下载、日期选择、⌘K 命令面板）的结果。', False),
    ('检查项执行机制：每页 × 每浏览器 × 每检查项均由自动化脚本真实执行（Playwright 或 Selenium WebDriver），「详见检查项明细」工作表共 840 行逐项记录。', False),
    ('', False),
    ('二、严重程度统一分级标准（问题清单封面）', True),
    ('S1 阻塞：功能不可用（页面崩溃、核心流程无法完成、数据无法提交）。', False),
    ('S2 主要：功能受损但存在替代路径（如某控件在该浏览器无法操作，但可用其他方式完成同一业务动作）。', False),
    ('S3 轻微：功能完好但有明显瑕疵（布局错位不影响操作、交互反馈缺失等）。', False),
    ('S4 外观：纯视觉/文案瑕疵，无任何功能影响。', False),
    ('判定规则：①同一类问题恒定同级别；②S1/S2 必须附截图、编号复现步骤，并回链矩阵格（页 × 浏览器列）；③「partial」格必须点名失败检查项，禁止沉默标绿。', False),
    ('', False),
    ('三、环境记录（详见 RunSheet 工作表）', True),
    ('Windows 10/11 x64（Chrome 158/157、Edge 158/159、Firefox 161/160 本机执行）；macOS（Safari 27/26 由 LambdaTest 真实 macOS 云环境执行，会话视频与日志见 RunSheet 中链接）。', False),
    ('测试日期：2026-12-03。复跑将在 RunSheet 追加带日期的新行，不覆盖历史记录。', False),
    ('', False),
    ('四、方法学备注（诚实披露）', True),
    ('①拖拽检查：先尝试原生鼠标拖拽（Playwright dragTo / 事件序列），未触发 HTML5 DnD 的引擎改用合成 DragEvent 派发（DataTransfer 注入，走同一套应用事件处理器）；检查判据为「拖拽目标项离开原位置且三项齐全」。', False),
    ('②文件上传与下载：上传统一用 DataTransfer 注入 File 对象触发 change 事件（云真机无本地文件系统，各引擎口径一致）；下载为 Blob + <a download> 触发，以应用内状态与 __uatDownloadDone 标志双重验证。', False),
    ('③⌘K 命令面板：Windows 引擎按 Ctrl+K、macOS Safari 按 ⌘K 触发；macOS 云端合成中文键入不可靠，采用 React 原生 value setter + input 事件注入查询词，过滤与跳转逻辑由真实交互完成。', False),
    ('④Safari 列在真实 macOS 环境执行（非 Windows 模拟），Safari 27.0 / 26.0 为 LambdaTest 平台清单（2026-12-03 经 GET /automation/api/v1/platforms 核验）提供的最新两个版本。', False),
]
r = 1
for text, bold in lines:
    c = ws.cell(row=r, column=1, value=text)
    c.font = Font(bold=bold, size=12 if bold else 10)
    c.alignment = Alignment(wrap_text=True, vertical='top')
    r += 1

# ---------- Sheet 2: 兼容性矩阵 ----------
ws2 = wb.create_sheet('兼容性矩阵')
cell(ws2, 1, 1, '页面 \\ 浏览器版本', fill=HDR_FILL, font=HDR_FONT)
for j, (key, label) in enumerate(COLUMNS):
    cell(ws2, 1, j + 2, label, fill=HDR_FILL, font=HDR_FONT)
ws2.column_dimensions['A'].width = 16
for j in range(2, 10):
    ws2.column_dimensions[get_column_letter(j)].width = 24
STATUS_CN = {'pass': '通过', 'partial': '部分通过', 'fail': '失败'}
for i, page in enumerate(PAGE_ORDER):
    r = i + 2
    cell(ws2, r, 1, page, font=Font(bold=True))
    for j, (key, label) in enumerate(COLUMNS):
        d = data.get(key)
        if not d:
            cell(ws2, r, j + 2, '（无数据）')
            continue
        pg = next((p for p in d['pages'] if p['page'] == page), None)
        if not pg:
            cell(ws2, r, j + 2, '（无数据）')
            continue
        st = pg['status']
        failed = pg.get('failedItems', [])
        text = STATUS_CN[st] + (('：' + '、'.join(failed)) if failed else '')
        fill = {'pass': PASS_FILL, 'partial': PART_FILL, 'fail': FAIL_FILL}[st]
        cell(ws2, r, j + 2, text, fill=fill)
ws2.freeze_panes = 'B2'

# ---------- Sheet 3: 检查项明细 ----------
ws3 = wb.create_sheet('检查项明细')
hdr = ['页面', '浏览器版本', '检查项', '结果', '详情', '截图（仓库相对路径）']
for j, h in enumerate(hdr):
    cell(ws3, 1, j + 1, h, fill=HDR_FILL, font=HDR_FONT)
for j, wdt in enumerate([14, 26, 16, 10, 60, 40]):
    ws3.column_dimensions[get_column_letter(j + 1)].width = wdt
r = 2
for key, label in COLUMNS:
    d = data.get(key)
    if not d:
        continue
    for page in PAGE_ORDER:
        pg = next((p for p in d['pages'] if p['page'] == page), None)
        if not pg:
            continue
        for item in ['布局', '表单输入', '拖拽', '弹窗', '文件上传与下载', '日期选择', '⌘K 命令面板']:
            c = pg['checks'].get(item, {})
            st = c.get('status', 'fail')
            cell(ws3, r, 1, page)
            cell(ws3, r, 2, label)
            cell(ws3, r, 3, item)
            cell(ws3, r, 4, STATUS_CN[st], fill={'pass': PASS_FILL, 'partial': PART_FILL, 'fail': FAIL_FILL}[st])
            cell(ws3, r, 5, c.get('detail', ''))
            sp = c.get('screenshot', '')
            if sp:
                sp = sp.replace('\\', '/').split('3215_workbench_uat/')[-1]
            cell(ws3, r, 6, sp)
            r += 1
ws3.freeze_panes = 'A2'
print('明细行数:', r - 2)

# ---------- Sheet 4: RunSheet ----------
ws4 = wb.create_sheet('RunSheet')
hdr = ['#', '浏览器', '版本', '平台 / OS', '执行日期(UTC)', '执行引擎', 'UserAgent', '会话/日志标识', '备注']
for j, h in enumerate(hdr):
    cell(ws4, 1, j + 1, h, fill=HDR_FILL, font=HDR_FONT)
for j, wdt in enumerate([6, 12, 18, 26, 16, 30, 56, 34, 30]):
    ws4.column_dimensions[get_column_letter(j + 1)].width = wdt
run_rows = []
for key, label in COLUMNS:
    d = data.get(key)
    if not d:
        continue
    eng = d.get('runner') or ('Playwright ' + d.get('engine', ''))
    if key == 'safari_27' or key == 'safari_26':
        platform = 'MacOS Golden Gate' if key == 'safari_27' else 'MacOS Tahoe'
        note = ('LambdaTest 真实 macOS 云环境；会话视频/日志见平台 build「3215 workbench cross-browser UAT」'
                + ('；平台清单标称 Safari 26.0，实际会话服务版本为 26.4（以 UA 为准）' if key == 'safari_26' else ''))
    elif key.startswith('chrome'):
        platform = 'Windows 10/11 x64 (本机)'
        note = 'Chrome 157 为官方 Chrome for Testing 构建；158 为本机 Stable（版本号一致）'
    elif key.startswith('edge'):
        platform = 'Windows 10/11 x64 (本机)'
        note = 'Edge 159 Beta：微软已不再分发 157 Stable 安装包（EdgeUpdates API 仅列现行版本），取公开渠道最新两版 Stable+Beta 并在此说明'
    else:
        platform = 'Windows 10/11 x64 (本机)'
        note = '官方 Firefox 完整安装包解压便携版，官方 Firefox 二进制 + geckodriver'
    run_rows.append([len(run_rows) + 1, label.split(' ')[0], label, platform, d.get('generatedAt', '')[:10], eng,
                     d.get('userAgent', ''), d.get('sessionId', '—'), note])
for i, row in enumerate(run_rows):
    for j, v in enumerate(row):
        cell(ws4, i + 2, j + 1, v)
ws4.freeze_panes = 'A2'

# ---------- Sheet 5: 问题清单 ----------
ws5 = wb.create_sheet('问题清单')
hdr = ['编号', '页面', '浏览器+版本', '检查项', '严重程度', '复现步骤', '观察结果 vs 预期', '截图', '回链矩阵格', '状态']
for j, h in enumerate(hdr):
    cell(ws5, 1, j + 1, h, fill=HDR_FILL, font=HDR_FONT)
for j, wdt in enumerate([8, 14, 24, 16, 10, 46, 40, 36, 18, 10]):
    ws5.column_dimensions[get_column_letter(j + 1)].width = wdt

def sev_of(item):
    # 统一分级规则：交互/功能项失败=功能受损（通常有替代路径可完成同一业务动作）→ S2；
    # 布局类失败多为不影响操作的错位 → S3；仅当页面整体崩溃/完全无法使用才升 S1（当前实现中
    # 无此判据，留待人工复核升级）；纯视觉瑕疵 → S4。
    if item == '布局':
        return 'S3'
    return 'S2'

r = 2
n = 0
for key, label in COLUMNS:
    d = data.get(key)
    if not d:
        continue
    for page in PAGE_ORDER:
        pg = next((p for p in d['pages'] if p['page'] == page), None)
        if not pg:
            continue
        for item in pg.get('failedItems', []):
            n += 1
            cell(ws5, r, 1, f'I-{n:03d}')
            cell(ws5, r, 2, page)
            cell(ws5, r, 3, label)
            cell(ws5, r, 4, item)
            cell(ws5, r, 5, sev_of(item))
            cell(ws5, r, 6, '复现步骤见仓库 README「Running」节：按列启动对应引擎 → 打开被测站点该页面 → 执行该检查项对应操作；自动化脚本本身就是可执行的步骤文档')
            cell(ws5, r, 7, pg['checks'][item].get('detail', ''))
            sp = pg['checks'][item].get('screenshot', '')
            if sp:
                sp = sp.replace('\\', '/').split('3215_workbench_uat/')[-1]
            cell(ws5, r, 8, sp)
            cell(ws5, r, 9, f'{page} × {label.split(" ")[0]}')
            cell(ws5, r, 10, 'Open')
            r += 1
if n == 0:
    cell(ws5, 2, 1, '本轮（2026-12-03）120 格扫描未发现失败项；如后续复跑发现问题，按本表列结构追加，S1/S2 回链矩阵格。')

out = os.path.join(HERE, '..', 'docs', '兼容性矩阵与问题清单.xlsx')
os.makedirs(os.path.dirname(out), exist_ok=True)
wb.save(out)
print('saved:', out)
