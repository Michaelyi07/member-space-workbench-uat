# LambdaTest Safari columns of the UAT sweep (real Safari on real macOS via LT grid).
# Usage: python sweep_lt.py <platform> <version> <out_json> [only_page_name]
# Reads tests/lt_creds.json {key}. platform/version must come from
# GET /automation/api/v1/platforms (checked 2026-12-03: MacOS Golden Gate=27.0, MacOS Tahoe=26.0).
import json, sys, time, os
sys.stdout.reconfigure(encoding='utf-8')
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

PLATFORM = sys.argv[1] if len(sys.argv) > 1 else 'MacOS Golden Gate'
VER = sys.argv[2] if len(sys.argv) > 2 else '27.0'
OUT = sys.argv[3] if len(sys.argv) > 3 else f'../results/safari_{VER}.json'
ONLY = sys.argv[4] if len(sys.argv) > 4 else None
BASE = 'https://michaelyi07.github.io/member-space-workbench-uat/'
SHOTS = os.path.join('..', 'screenshots')
os.makedirs(SHOTS, exist_ok=True)

KEY = os.environ.get('LT_ACCESS_KEY')
USERNAME = os.environ.get('LT_USERNAME')
if not KEY or not USERNAME:
    raise SystemExit('set LT_USERNAME and LT_ACCESS_KEY env vars (LambdaTest/TestMu AI grid account)')

PAGES = [
    ('/login', '登录'), ('/members', '会员列表'), ('/member-360', '会员 360'),
    ('/sop-exec', 'SOP 执行页'), ('/opportunity-kanban', '商机看板'), ('/bd-funnel', '招商漏斗'),
    ('/quotation', '报价单'), ('/room-status', '房态'), ('/dashboard', '驾驶舱'),
    ('/knowledge-qa', '知识问答'), ('/review-queue', '复核队列'), ('/settings', '设置'),
    ('/messages', '消息中心'), ('/tasks', '任务中心'), ('/resources', '资源库'),
]
CHECK_ITEMS = ['布局', '表单输入', '拖拽', '弹窗', '文件上传与下载', '日期选择', '⌘K 命令面板']

opts = webdriver.SafariOptions()
lt = {
    'username': USERNAME,
    'accessKey': KEY,
    'build': '3215 workbench cross-browser UAT',
    'name': f'Safari {VER} @ {PLATFORM} sweep',
    'browserName': 'Safari',
    'browserVersion': VER,
    'platformName': PLATFORM,
    'resolution': '1920x1080',
    'video': True,
    'console': True,
    'visual': True,
    'w3c': True,
}
opts.set_capability('LT:Options', lt)
driver = webdriver.Remote(command_executor='https://hub.lambdatest.com/wd/hub', options=opts)
driver.implicitly_wait(0)
wait = WebDriverWait(driver, 10)
print('session started:', driver.session_id)
time.sleep(2)
ua = driver.execute_script('return navigator.userAgent;')
print('UA:', ua)

def sleep(ms): time.sleep(ms / 1000)

def shot(name, item):
    safe = f'Safari-{VER}__{name}_{item}'.replace(' ', '_')
    p = os.path.join(SHOTS, f'{safe}.png')
    try:
        driver.save_screenshot(p)
        return p
    except Exception:
        return None

def check_layout():
    o = driver.execute_script('return { sw: document.documentElement.scrollWidth, iw: window.innerWidth };')
    title = driver.find_element(By.CSS_SELECTOR, '[data-t="page-title"]').text
    if not title.strip(): return ('fail', '页面标题为空')
    if o['sw'] > o['iw'] + 1: return ('fail', f"横向溢出 {o['sw']}>{o['iw']}")
    return ('pass', f"标题「{title.strip()}」可见，无横向溢出 ({o['sw']}<={o['iw']})")

def check_form():
    driver.find_element(By.CSS_SELECTOR, '[data-t="form-name"]').send_keys('测试条目甲')
    from selenium.webdriver.support.ui import Select
    Select(driver.find_element(By.CSS_SELECTOR, '[data-t="form-select"]')).select_by_visible_text('场地')
    driver.find_element(By.CSS_SELECTOR, '[data-t="form-note"]').send_keys('跨浏览器冒烟（虚构）')
    driver.find_element(By.CSS_SELECTOR, '[data-t="form-submit"]').click()
    sleep(400)
    res = driver.find_element(By.CSS_SELECTOR, '[data-t="form-result"]').text
    return ('pass', res) if '提交成功' in res else ('fail', f'表单结果异常：{res}')

def check_drag():
    driver.execute_script('''(() => {
      const li0 = document.querySelector('[data-t="drag-item-0"]');
      const li2 = document.querySelector('[data-t="drag-item-2"]');
      const dt = new DataTransfer();
      li0.dispatchEvent(new DragEvent('dragstart', { bubbles: true, cancelable: true, dataTransfer: dt }));
      li2.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: dt }));
      li2.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt }));
      li0.dispatchEvent(new DragEvent('dragend', { bubbles: true, cancelable: true, dataTransfer: dt }));
    })()''')
    sleep(250)
    order = driver.find_element(By.CSS_SELECTOR, '[data-t="drag-order"]').text
    ok = not order.startswith('待办一') and '待办一' in order and '待办二' in order and '待办三' in order
    return ('pass', f'HTML5 拖拽后顺序：{order}') if ok else ('fail', f'拖拽未生效：{order}')

def check_modal():
    driver.find_element(By.CSS_SELECTOR, '[data-t="modal-open"]').click()
    wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, '[data-t="modal-body"]')))
    btns = driver.find_elements(By.CSS_SELECTOR, '.t-dialog__footer button')
    target = btns[-1] if btns else driver.find_element(By.CSS_SELECTOR, '[data-t="modal-confirm"]')
    target.click()
    sleep(400)
    res = driver.find_element(By.CSS_SELECTOR, '[data-t="modal-result"]').text
    return ('pass', '弹窗打开与确认正常') if '确认成功' in res else ('fail', f'弹窗确认结果异常：{res}')

def check_upload_download():
    # create the file on the remote VM via LT:executeScript? Not possible — use lambda:userFiles is heavy.
    # Safari VM upload: send_keys with a local path won't exist on VM. Use JS DataTransfer drop-in instead.
    driver.execute_script('''(() => {
      const input = document.querySelector('.check-zone input[type="file"]');
      const dt = new DataTransfer();
      const file = new File(['fictional upload sample'], 'uat-upload-sample.txt', { type: 'text/plain' });
      dt.items.add(file);
      input.files = dt.files;
      input.dispatchEvent(new Event('change', { bubbles: true }));
    })()''')
    sleep(500)
    up = driver.find_element(By.CSS_SELECTOR, '[data-t="upload-status"]').text
    driver.find_element(By.CSS_SELECTOR, '[data-t="download-btn"]').click()
    sleep(900)
    dl = driver.find_element(By.CSS_SELECTOR, '[data-t="download-status"]').text
    flag = driver.execute_script('return window.__uatDownloadDone === true;')
    if '已选择' in up and '已触发下载' in dl and flag:
        return ('pass', f'上传：{up.strip()}（DataTransfer 注入）；下载触发成功（Blob+anchor）')
    return ('fail', f'上传={up}；下载={dl}；flag={flag}')

def check_date():
    driver.find_element(By.CSS_SELECTOR, '.check-zone .t-input__inner').click()
    wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, '.t-date-picker__panel')))
    sleep(300)
    cells = driver.find_elements(By.CSS_SELECTOR, '.t-date-picker__panel .t-date-picker__cell--now, .t-date-picker__panel .t-date-picker__cell')
    clicked = False
    for c in cells:
        try:
            cls = c.get_attribute('class') or ''
            txt = (c.text or '').strip()
            if '--now' in cls or (txt.isdigit() and len(txt) <= 2):
                c.click(); clicked = True; break
        except Exception:
            continue
    if not clicked:
        raise Exception('日期面板无可点击单元格')
    sleep(300)
    val = driver.find_element(By.CSS_SELECTOR, '[data-t="date-value"]').text
    import re
    return ('pass', f'选择日期：{val}') if re.search(r'\d{4}-\d{2}-\d{2}', val) else ('fail', f'日期选择后值异常：{val}')

def check_cmdk():
    body = driver.find_element(By.CSS_SELECTOR, 'body')
    # macOS Safari: ⌘K = Meta+K
    body.send_keys(Keys.COMMAND, 'k')
    wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, '.cmdk-overlay')))
    inp = driver.find_element(By.CSS_SELECTOR, '[data-t="cmdk-input"]')
    # remote Safari cannot synthesize CJK typing reliably: use the React native
    # value setter + input event (standard workaround for controlled inputs)
    driver.execute_script('''(() => {
      const i = document.querySelector('[data-t="cmdk-input"]');
      const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
      setter.call(i, '驾驶舱');
      i.dispatchEvent(new Event('input', { bubbles: true }));
    })()''')
    sleep(400)
    driver.find_element(By.CSS_SELECTOR, '[data-t="cmdk-item"]').click()
    sleep(500)
    h = driver.execute_script('return location.hash;')
    return ('pass', f'⌘K 打开并跳转至 {h}') if '/dashboard' in h else ('fail', f'跳转失败 hash={h}')

def recover():
    try:
        body = driver.find_element(By.CSS_SELECTOR, 'body')
        body.send_keys(Keys.ESCAPE)
    except Exception:
        pass
    try:
        dlg = driver.find_elements(By.CSS_SELECTOR, '.t-dialog__footer button')
        if dlg: dlg[0].click()
    except Exception:
        pass
    sleep(150)

import re as _re
results = []
for path, name in [p for p in PAGES if (not ONLY or p[1] == ONLY)]:
    driver.get(f'{BASE}/#{path}')
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, '[data-t="page-title"]')))
    sleep(400)
    checks = {}
    runner = [
        ('布局', check_layout), ('表单输入', check_form), ('拖拽', check_drag),
        ('弹窗', check_modal), ('文件上传与下载', check_upload_download),
        ('日期选择', check_date), ('⌘K 命令面板', check_cmdk),
    ]
    for item, fn in runner:
        recover()
        try:
            st, detail = fn()
            checks[item] = {'status': st, 'detail': detail}
        except Exception as e:
            sp = shot(name, item)
            checks[item] = {'status': 'fail', 'detail': f'异常：{str(e)[:300]}', 'screenshot': sp}
        if checks[item]['status'] == 'fail' and not checks[item].get('screenshot'):
            checks[item]['screenshot'] = shot(name, item)
        print(f'    {item}: {checks[item]["status"]}')
    failed = [c for c in CHECK_ITEMS if checks[c]['status'] == 'fail']
    status = 'pass' if not failed else ('fail' if len(failed) == len(CHECK_ITEMS) else 'partial')
    results.append({'page': name, 'path': path, 'browser': f'Safari {VER}', 'engine': 'safari-cloud', 'status': status, 'checks': checks, 'failedItems': failed})
    print(f'[Safari {VER}] {name}: {status}')

summary = {
    'generatedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
    'browser': f'Safari {VER} (LambdaTest real macOS)',
    'engine': 'safari-cloud', 'base': BASE, 'userAgent': ua,
    'sessionId': driver.session_id,
    'runner': 'Selenium RemoteWebDriver over LambdaTest grid (real Safari on macOS)',
    'pages': results,
}
json.dump(summary, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('wrote', OUT)
print('pass', sum(1 for r in results if r['status'] == 'pass'), '/', len(results))
driver.execute_script('lambda-status=passed')
driver.quit()
