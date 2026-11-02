#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""OpenI 平台高层动作库。

把 2026-11-01 会话里 100+ 个一次性探针脚本（js_click_*/js_find_*/select_*.js）
提炼成参数化动作。每个动作只回结构化结果，不回整页 HTML —— 单次约 0.5-2k token。

依赖：tools/web/cdp_daemon.py 已在 8765 端口运行。

用法::

    python tools/cloud/actions.py pages
    python tools/cloud/actions.py tasks
    python tools/cloud/actions.py form
    python tools/cloud/actions.py pick --row 选择模型 --tab 我协作的 --target minimax-h3-toolkit
    python tools/cloud/actions.py image --tab 我的镜像 --target comfyui
    python tools/cloud/actions.py click --text 新建任务
    python tools/cloud/actions.py submit
    python tools/cloud/actions.py debug

设计要点（都是踩过的坑）：
  1. Element UI 的 dialog 会 teleport 到 body，`offsetParent` 判可见性不可靠
     → 用 `style.display !== 'none'` + 文本非空。
  2. 模型/项目选择是 el-tree，**必须勾 checkbox** 才注册选中，只点节点无效。
  3. 确定/提交按钮用 JS `.click()` 不触发 Vue handler
     → 先取 `getBoundingClientRect()` 中心坐标，再用 CDP `clickat` 发真实鼠标事件。
  4. 一次 eval 串全流程会超时 → 拆「setup」和「clickat」两阶段。
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WEB = os.path.join(ROOT, "tools", "web")
if WEB not in sys.path:
    sys.path.insert(0, WEB)

import jlab  # noqa: E402

PAGE = "openi"          # 默认页面匹配串（标签页 URL/title 含此串）
SLEEP_DIALOG = 1800     # dialog 打开/切 tab 的等待毫秒


def js(v):
    """把 Python 值注入 JS 字面量。字符串必须 json.dumps，不能 repr。"""
    return json.dumps(v, ensure_ascii=False)


def run(code, match=PAGE):
    """执行 JS，返回已解析的 dict。"""
    return jlab.run_js(code, match=match)


def click(x, y, match=PAGE):
    """CDP 浏览器级真实鼠标点击（Vue handler 只认这个）。"""
    return jlab.send({"cmd": "clickat", "match": match, "x": int(x), "y": int(y)})


# ---------------------------------------------------------------- 读页面

JS_TASKS = """(() => {
  const links = [...document.querySelectorAll('a[href*="/cloudbrains/detail/"]')];
  const seen = new Set(), out = [];
  for (const a of links) {
    const m = (a.getAttribute('href') || '').match(/(\\d+)/);
    const id = m ? m[1] : null;
    if (!id || seen.has(id)) continue;
    seen.add(id);
    const tr = a.closest('tr');
    const cells = tr ? [...tr.querySelectorAll('td')].map(td => (td.textContent || '').trim()).filter(Boolean) : [];
    out.push({id, name: (a.textContent || '').trim(), cells: cells.slice(0, 6)});
  }
  return JSON.stringify({url: location.href, count: out.length, tasks: out});
})()"""

JS_FORM = """(() => {
  const rows = [...document.querySelectorAll('.form-row')];
  const out = [];
  rows.forEach((r, i) => {
    const t = (r.textContent || '').replace(/\\s+/g, ' ').trim();
    if (!t) return;
    const inp = r.querySelector('input[type=text], input:not([type]), textarea');
    const ck = r.querySelector('input[type=radio]:checked');
    const ckLabel = ck && ck.labels && ck.labels[0] ? ck.labels[0].textContent.trim() : '';
    out.push({
      i,
      text: t.slice(0, 70),
      value: (inp && inp.value ? inp.value : '') || ckLabel
    });
  });
  return JSON.stringify({url: location.href, rows: out});
})()"""


def tasks(match=PAGE):
    """读计算任务列表（id / 任务名 / 状态 / 资源 / 时间）。"""
    return run(JS_TASKS, match)


def form(match=PAGE):
    """读创建任务表单每一行的当前值。"""
    return run(JS_FORM, match)


# ---------------------------------------------------------------- 弹窗选择

def _pick_js(row, tab, target, sleep_ms=SLEEP_DIALOG):
    return """(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const ROW = %s, TAB = %s, TARGET = %s;
  const rows = [...document.querySelectorAll('.form-row')];
  const row = rows.find(r => (r.textContent || '').includes(ROW));
  if (!row) return JSON.stringify({err: 'form-row 未找到', want: ROW});
  const btn = row.querySelector('.btn-select');
  if (!btn) return JSON.stringify({err: '该行没有 .btn-select', text: (row.textContent||'').trim().slice(0, 40)});
  btn.click();
  await sleep(%d);
  const dlgs = [...document.querySelectorAll('.el-dialog__wrapper')]
      .filter(d => d.style.display !== 'none' && (d.textContent || '').trim().length > 0);
  const dlg = dlgs.find(d => (d.textContent || '').includes(ROW)) || dlgs[dlgs.length - 1];
  if (!dlg) return JSON.stringify({err: 'dialog 未打开', visible: dlgs.length});
  if (TAB) {
    const tab = [...dlg.querySelectorAll('.el-tabs__item')].find(t => (t.textContent || '').trim() === TAB);
    if (!tab) return JSON.stringify({err: 'tab 未找到', tabs: [...dlg.querySelectorAll('.el-tabs__item')].map(t => (t.textContent || '').trim())});
    tab.click();
    await sleep(%d);
  }
  const nodes = [...dlg.querySelectorAll('.el-tree-node')];
  const node = nodes.find(n => (n.textContent || '').includes(TARGET));
  if (!node) return JSON.stringify({err: '树节点未找到', want: TARGET, sample: nodes.slice(0, 10).map(n => (n.textContent || '').trim().slice(0, 30))});
  const cb = node.querySelector('.el-checkbox__inner') || node.querySelector('label.el-checkbox');
  if (cb) { cb.click(); await sleep(400); }
  const content = node.querySelector('.el-tree-node__content');
  if (content) { content.click(); await sleep(400); }
  const checked = !!node.querySelector('.el-checkbox__input.is-checked');
  const ok = [...dlg.querySelectorAll('button')].find(b => (b.textContent || '').trim() === '确定');
  const r2 = ok ? ok.getBoundingClientRect() : null;
  return JSON.stringify({
    ok: true, checked,
    confirm: r2 ? {x: Math.round(r2.left + r2.width / 2), y: Math.round(r2.top + r2.height / 2)} : null
  });
})()""" % (js(row), js(tab), js(target), sleep_ms, sleep_ms)


def pick(row, target, tab="", confirm=True, match=PAGE):
    """在 el-tree 弹窗里选中目标。

    参数 row 是表单行文本（如「选择模型」），target 是树节点文本，
    tab 是可选的内层 tab（如「我协作的」）。
    confirm=True 时用真实鼠标事件点「确定」。
    """
    r = run(_pick_js(row, tab, target), match)
    if not isinstance(r, dict) or r.get("err"):
        return r
    if confirm and r.get("confirm"):
        click(r["confirm"]["x"], r["confirm"]["y"], match)
        r["confirmed"] = True
        time.sleep(1.0)
    return r


def image(target="", tab="我的镜像", index=0, match=PAGE):
    """选镜像：dialog → 切 tab → 点「使用」（真实鼠标事件）。"""
    code = """(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const ROW = %s, TAB = %s, TARGET = %s, IDX = %d;
  const row = [...document.querySelectorAll('.form-row')].find(r => (r.textContent || '').includes(ROW));
  if (!row) return JSON.stringify({err: 'form-row 未找到', want: ROW});
  row.querySelector('.btn-select').click();
  await sleep(%d);
  const dlgs = [...document.querySelectorAll('.el-dialog__wrapper')]
      .filter(d => d.style.display !== 'none' && (d.textContent || '').trim().length > 0);
  const dlg = dlgs.find(d => (d.textContent || '').includes(ROW)) || dlgs[dlgs.length - 1];
  if (!dlg) return JSON.stringify({err: 'dialog 未打开', visible: dlgs.length});
  if (TAB) {
    const tab = [...dlg.querySelectorAll('.el-tabs__item')].find(t => (t.textContent || '').trim() === TAB);
    if (!tab) return JSON.stringify({err: 'tab 未找到', tabs: [...dlg.querySelectorAll('.el-tabs__item')].map(t => (t.textContent || '').trim())});
    tab.click();
    await sleep(%d);
  }
  const pickUse = el => [...el.querySelectorAll('*')]
      .filter(x => (x.textContent || '').trim() === '使用' && x.children.length === 0);
  let btn = null;
  if (TARGET) {
    const cards = [...dlg.querySelectorAll('.item, .card, li, tr, div')]
        .filter(el => (el.textContent || '').includes(TARGET));
    for (const c of cards) { const u = pickUse(c); if (u.length) { btn = u[0]; break; } }
  }
  if (!btn) { const all = pickUse(dlg); if (all.length) btn = all[Math.min(IDX, all.length - 1)]; }
  if (!btn) return JSON.stringify({err: '没有「使用」按钮'});
  const r = btn.getBoundingClientRect();
  return JSON.stringify({ok: true, rect: {x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2)}});
})()""" % (js("镜像"), js(tab), js(target), index, SLEEP_DIALOG, SLEEP_DIALOG)
    r = run(code, match)
    if isinstance(r, dict) and r.get("ok") and r.get("rect"):
        click(r["rect"]["x"], r["rect"]["y"], match)
        r["clicked"] = True
        time.sleep(1.2)
    return r


# ---------------------------------------------------------------- 点击

JS_RECT = """(() => {
  const TEXT = %s;
  const els = [...document.querySelectorAll('a, button, span, div')]
      .filter(el => (el.textContent || '').trim() === TEXT && el.children.length === 0);
  if (!els.length) {
    const all = [...document.querySelectorAll('button, a')]
        .map(el => (el.textContent || '').trim()).filter(t => t && t.length < 12);
    return JSON.stringify({err: '未找到可点击元素', want: TEXT, sample: [...new Set(all)].slice(0, 20)});
  }
  const el = els[0];
  const r = el.getBoundingClientRect();
  return JSON.stringify({ok: true, tag: el.tagName, count: els.length,
    rect: {x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2)}});
})()"""


def click_text(text, wait=2.0, match=PAGE):
    """按可见文本点击元素，走 CDP 真实鼠标事件。"""
    r = run(JS_RECT % js(text), match)
    if not isinstance(r, dict) or not r.get("ok"):
        return r
    click(r["rect"]["x"], r["rect"]["y"], match)
    r["clicked"] = True
    if wait:
        time.sleep(wait)
    return r


def submit(text="新建任务", wait=5.0, match=PAGE):
    """提交表单（JS click 不触发 Vue，必须真实鼠标）。"""
    r = click_text(text, wait=wait, match=match)
    if isinstance(r, dict) and r.get("clicked"):
        pages = jlab.send({"cmd": "pages", "match": ""})
        r["pages"] = pages.get("pages", [])[:6]
    return r


def debug(match=PAGE, wait=6.0):
    """点任务列表的「调试」，返回跳转后的页面（JupyterLab 地址）。"""
    r = click_text("调试", wait=wait, match=match)
    if isinstance(r, dict) and r.get("clicked"):
        pages = jlab.send({"cmd": "pages", "match": ""})
        r["pages"] = pages.get("pages", [])[:8]
    return r


def pages():
    """列出所有标签页。"""
    return jlab.send({"cmd": "pages", "match": ""})


# ---------------------------------------------------------------- CLI

def main():
    ap = argparse.ArgumentParser(description="OpenI 平台高层动作库")
    ap.add_argument("--match", default=PAGE, help="页面匹配串，默认 openi")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("pages", help="列出标签页")
    sub.add_parser("tasks", help="读计算任务列表")
    sub.add_parser("form", help="读创建任务表单状态")

    p = sub.add_parser("pick", help="el-tree 弹窗选择（模型/项目/数据集）")
    p.add_argument("--row", required=True, help="表单行文本，如 选择模型")
    p.add_argument("--target", required=True, help="树节点文本")
    p.add_argument("--tab", default="", help="内层 tab，如 我协作的")
    p.add_argument("--no-confirm", action="store_true", help="不点确定")

    p = sub.add_parser("image", help="选镜像")
    p.add_argument("--target", default="", help="镜像名关键字")
    p.add_argument("--tab", default="我的镜像")
    p.add_argument("--index", type=int, default=0)

    p = sub.add_parser("click", help="按文本点击")
    p.add_argument("--text", required=True)
    p.add_argument("--wait", type=float, default=2.0)

    p = sub.add_parser("submit", help="提交表单")
    p.add_argument("--text", default="新建任务")

    sub.add_parser("debug", help="点「调试」进容器")

    a = ap.parse_args()
    m = a.match

    if a.cmd == "pages":
        out = pages()
    elif a.cmd == "tasks":
        out = tasks(m)
    elif a.cmd == "form":
        out = form(m)
    elif a.cmd == "pick":
        out = pick(a.row, a.target, tab=a.tab, confirm=not a.no_confirm, match=m)
    elif a.cmd == "image":
        out = image(a.target, tab=a.tab, index=a.index, match=m)
    elif a.cmd == "click":
        out = click_text(a.text, wait=a.wait, match=m)
    elif a.cmd == "submit":
        out = submit(a.text, match=m)
    elif a.cmd == "debug":
        out = debug(m)
    else:
        ap.error("未知命令")

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
