// OpenI 云端 JupyterLab 页内 API 客户端（注入到内置浏览器页面里用）
// 用法：把本文件全文作为一次 preview_evaluate 的表达式发出去 → 页面上出现 window.OIC
// 之后每次操作只需一句短表达式：OIC.start(OIC.sh([...])) / OIC.wait(key) / OIC.ls('')
//
// 设计要点（对应 docs/JUPYTER_API.md 的三种模式）：
//   1. start() 只负责把 execute_request 发出去，立刻返回 key —— 不等待，绕开评估 10s 上限
//   2. tail()/wait() 轮询本地缓存，单次评估 <100ms
//   3. kernel 复用（已有就用第一个，没有才 POST 建），避免每次重新起 kernel
//   4. 全程零反斜杠转义，方便当作 JSON 字符串粘贴
window.OIC = (function () {
  var NL = String.fromCharCode(10);

  // notebook server base，例如 /notebook_re2177..._task0
  // /lab 与 /doc 两种入口都要剥掉后缀，否则 API 路径会拼错
  function B() {
    return location.pathname.split('/lab')[0].split('/doc')[0];
  }

  // Jupyter 的 XSRF：POST/PUT/DELETE 必须带，否则 403
  function X() {
    var m = document.cookie.match(/_xsrf=([^;]+)/);
    return decodeURIComponent(m ? m[1] : '');
  }

  async function api(path, opt) {
    opt = opt || {};
    var headers = Object.assign({ 'X-XSRFToken': X() }, opt.headers || {});
    if (opt.body && typeof opt.body !== 'string') {
      headers['Content-Type'] = 'application/json';
      opt = Object.assign({}, opt, { body: JSON.stringify(opt.body) });
    }
    var r = await fetch(B() + path, Object.assign({ credentials: 'include', headers: headers }, opt));
    var t = await r.text();
    var d = t;
    try { d = JSON.parse(t); } catch (e) { /* 非 JSON 原样返回 */ }
    if (!r.ok) throw new Error(r.status + ' ' + t.slice(0, 200));
    return d;
  }

  // 复用一个 kernel，别每轮新建
  async function kernel() {
    if (kernel._id) return kernel._id;
    var ks = await api('/api/kernels');
    kernel._id = ks.length ? ks[0].id : (await api('/api/kernels', { method: 'POST', body: { name: 'python3' } })).id;
    return kernel._id;
  }

  var J = {}; // key -> { out, done, ws }

  // 发一条 execute_request，立刻返回 key
  function start(code, key) {
    var k = key || 'j' + Date.now().toString(36);
    J[k] = { out: '', done: false };
    kernel().then(function (id) {
      var sid = crypto.randomUUID();
      var ws = new WebSocket(location.origin.replace(/^http/, 'ws') + B() + '/api/kernels/' + id + '/channels?session_id=' + sid);
      J[k].ws = ws;
      ws.onmessage = function (ev) {
        var m = JSON.parse(ev.data);
        if (m.msg_type === 'stream') J[k].out += m.content.text;
        else if (m.msg_type === 'execute_result' || m.msg_type === 'display_data') J[k].out += (m.content.data['text/plain'] || '');
        else if (m.msg_type === 'error') J[k].out += m.content.ename + ': ' + m.content.evalue + NL;
        else if (m.msg_type === 'execute_reply') J[k].done = true;
      };
      ws.onopen = function () {
        ws.send(JSON.stringify({
          header: { msg_id: crypto.randomUUID(), username: '', session: sid, msg_type: 'execute_request', version: '5.3' },
          parent_header: {}, metadata: {},
          content: { code: code, silent: false, store_history: false, user_expressions: {}, allow_stdin: false, stop_on_error: true }
        }));
      };
    });
    return k;
  }

  function tail(k) {
    var j = J[k] || {};
    return { done: !!j.done, out: j.out || '' };
  }

  function stop(k) {
    if (J[k] && J[k].ws) { try { J[k].ws.close(); } catch (e) {} }
  }

  // 页内等待（单次评估务必控制在 8s 内，超了会被平台掐）
  async function wait(k, ms) {
    var t0 = Date.now();
    while (!(J[k] || {}).done && Date.now() - t0 < (ms || 6000)) {
      await new Promise(function (r) { setTimeout(r, 250); });
    }
    return tail(k);
  }

  // 把若干条 shell 命令包成一段 python（subprocess，避开 ! 转义）
  function sh(cmds) {
    var L = [
      'import subprocess',
      'def sh(c):',
      '    r=subprocess.run(c,shell=True,capture_output=True,text=True)',
      '    print("$ "+c)',
      '    print((r.stdout or r.stderr).strip()[:2000])'
    ];
    cmds.forEach(function (c) { L.push('sh(' + JSON.stringify(c) + ')'); });
    return L.join(NL);
  }

  // 长任务：后台跑，日志落盘，之后 tail 日志文件即可（不占 kernel、不受超时限制）
  function bg(cmd, log) {
    var py = [
      'import subprocess',
      'f=open(' + JSON.stringify(log) + ',"w")',
      'p=subprocess.Popen(' + JSON.stringify(cmd) + ',shell=True,stdout=f,stderr=subprocess.STDOUT)',
      'print("pid",p.pid)'
    ].join(NL);
    return py;
  }

  function ls(p) {
    return api('/api/contents/' + (p || '').replace(/^\//, '') + '?content=1&type=directory');
  }

  function read(p) {
    return api('/api/contents/' + p.replace(/^\//, '') + '?content=1');
  }

  function write(p, txt) {
    return api('/api/contents/' + p.replace(/^\//, ''), { method: 'PUT', body: { type: 'file', format: 'text', content: txt } });
  }

  return { api: api, kernel: kernel, start: start, tail: tail, stop: stop, wait: wait, sh: sh, bg: bg, ls: ls, read: read, write: write };
})();
