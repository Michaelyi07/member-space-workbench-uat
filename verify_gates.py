# -*- coding: utf-8 -*-
"""verify_gates.py — per-gate mechanical verification (run from repo root).
Usage: python verify_gates.py  — exit 0 = all pass.
Gates map to the ticket's acceptance criteria (matrix coverage / honest issue
list / unified severity) plus secret-hygiene and cell-level completeness.
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE  # script lives at repo root
results: list[tuple[str, bool, str]] = []


def gate(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))


PAGE_ORDER = ["登录", "会员列表", "会员 360", "SOP 执行页", "商机看板", "招商漏斗", "报价单",
              "房态", "驾驶舱", "知识问答", "复核队列", "设置", "消息中心", "任务中心", "资源库"]
CHECK_ITEMS = {"布局", "表单输入", "拖拽", "弹窗", "文件上传与下载", "日期选择", "⌘K 命令面板"}
EXPECTED_COLS = ["chrome_157", "chrome_158", "edge_158", "edge_159beta",
                 "firefox_160", "firefox_161", "safari_26", "safari_27"]


def main() -> None:
    import openpyxl

    # G1: 8 non-debug result files
    files = {os.path.basename(f)[:-5]: f for f in glob.glob(os.path.join(ROOT, "results", "*.json"))
             if not os.path.basename(f).startswith("_")}
    gate("G1 结果文件 8 列", set(files) == set(EXPECTED_COLS), f"found={sorted(files)}")

    # G2: each column = 15 pages in canonical order, each page has the 7 check items
    ok = len(files) == 8
    for k, f in files.items():
        d = json.load(open(f, encoding="utf-8"))
        pages = [p["page"] for p in d["pages"]]
        ok = ok and pages == PAGE_ORDER and all(set(p["checks"]) == CHECK_ITEMS for p in d["pages"])
    gate("G2 每列 15 页 × 7 检查项", ok, "page order + check-item sets per column")

    # G3: matrix workbook — 120 non-empty body cells in 兼容性矩阵
    xlsx = os.path.join(ROOT, "docs", "兼容性矩阵与问题清单.xlsx")
    wb = openpyxl.load_workbook(xlsx)
    ws = wb["兼容性矩阵"]
    filled = [ws.cell(row=r, column=c).value for r in range(2, ws.max_row + 1) for c in range(2, ws.max_column + 1)]
    gate("G3 矩阵 120 格全非空", len(filled) == 120 and all(v for v in filled),
         f"cells={len(filled)}, empty={sum(1 for v in filled if not v)}")

    # G4: detail sheet = 840 rows
    ws3 = wb["检查项明细"]
    gate("G4 检查项明细 840 行", ws3.max_row == 841, f"rows={ws3.max_row - 1}")

    # G5: no secret-shaped strings or personal mailbox in tracked content
    import re
    shapes = [
        (re.compile(r"LT_[A-Za-z0-9]{28,}"), "LambdaTest key shape"),
        (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "GitHub token shape"),
        (re.compile(r"sk-[A-Za-z0-9]{20,}"), "API key shape"),
        (re.compile(r"[A-Za-z0-9._%+-]+@foxmail\.com"), "personal mailbox"),
    ]
    tracked = subprocess.run(["git", "ls-files"], capture_output=True, cwd=ROOT).stdout.decode().split()
    bad = []
    for f in tracked:
        p = os.path.join(ROOT, f)
        if not os.path.isfile(p) or os.path.getsize(p) > 2_000_000:
            continue
        try:
            t = open(p, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        for rx, label in shapes:
            for m in rx.finditer(t):
                bad.append((f, label))
    gate("G5 无密钥/个人邮箱形态", not bad, f"hits={bad}")

    # G6: partial cells must name failing items (no bare 状态词)
    partial_ok = True
    for r in range(2, ws.max_row + 1):
        for c in range(2, ws.max_column + 1):
            v = str(ws.cell(row=r, column=c).value or "")
            if v.startswith("部分通过") and "：" not in v:
                partial_ok = False
    gate("G6 partial 格点名失败项", partial_ok, "no bare partial cells")

    print("=" * 60)
    ok_all = True
    for name, ok, detail in results:
        ok_all = ok_all and ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}\n       {detail}")
    print("=" * 60)
    print("VERIFY:", "ALL PASS" if ok_all else f"FAIL {len(results) - sum(1 for _, o, _ in results if o)} gate(s)")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
