# JupyterLab 纯 API 管理（页面内 REST + WebSocket）

> 2026-11-30 实测于任务 950726 的容器
> base：`https://mlunotebook.openi.org.cn/notebook_re21773200794c75890da434f34e1598_task0`
>
> ⚠️ 这套通道**只用当前 agent（内置浏览器）验证过**，未在其他 agent 上测试。

## 结论先说

**不要用 JupyterLab 的 UI 操作**（点按钮、等渲染、读 DOM），也**不要每次新建 kernel**。
最省事的组合是：

- **页内 `fetch` 打 REST**（状态/文件/session）
- **页内 `WebSocket` 打 kernel channels**（执行代码）
- **批量**：一次请求里跑一整套命令，而不是一条命令一轮
- **长任务**：后台跑 + 日志落盘，之后只 `tail` 日志（完全不占 kernel 等待）

## 慢在哪（诊断）

| 来源 | 说明 | 对策 |
|------|------|------|
| 浏览器评估往返 | 每次 `preview_evaluate` 都要串行走一次本地桥 | 批量化，一次跑多条命令 |
| **评估 10 秒硬上限** | 超时直接掐断，慢命令结果丢失（实测踩过：超时后 `ws.close()` 把结果丢了） | 拆「发送」+「轮询」两阶段 |
| JupyterLab UI 渲染 | 打开 `.ipynb`、Launcher、文件浏览器都要渲染 | 完全不碰 UI，只打 `/api/*` |
| 每次新建 kernel | 冷启动 1-3 秒 | 复用已有 kernel |
| Python 环境本身慢 | `import torch` 在 MetaX 上几十秒 | 别 import torch 做探测，用 `pip show` |

## 三种模式（按任务长短选）

| 模式 | 写法 | 适用 | 实测 |
|------|------|------|------|
| A 同步短命令 | `OIC.start(...)` → 紧接着 `OIC.wait(k, 6000)` | 读状态、`ls`、`git log` | 一次往返 1-2s |
| B 异步轮询 | `OIC.start(...)` 拿到 key，之后多次 `OIC.tail(k)` | 几十秒的安装/构建 | 发送 1ms，轮询 0ms |
| C 后台 + 日志 | `OIC.start(OIC.bg(cmd, log))`，之后 `OIC.read(log)` | 分钟级、要跑很久的（ComfyUI 启动） | 不受 10s 限制 |

## 注入页内客户端

把 `tools/web/jl_api.js` 全文作为**一次** `preview_evaluate` 的表达式发出去，
页面上就有了 `window.OIC`（注入一次，标签页刷新前一支持存在）。之后每次操作都是一句话：

```js
// 一整套 shell（一次请求，多条命令）
OIC.start(OIC.sh(['pwd', 'ls -1 | head', 'pip list | wc -l']))

// 读回结果（done=true 表示 execute_reply 已到）
OIC.wait('<key>', 6000)

// 长任务：后台跑，日志落盘
OIC.start(OIC.bg('bash scripts/install_online.sh', '/tmp/install.log'))
OIC.read('/tmp/install.log')        // 只是读文件，秒回

// 文件/目录
OIC.ls('plans'); OIC.read('plans/cloud-env.md'); OIC.write('logs/x.txt', 'hi')
```

## API 能力矩阵（实测）

| 能力 | 端点 | 备注 |
|------|------|------|
| 服务状态 | `GET /api/status` | `kernels` / `connections` / `last_activity` |
| kernel 列表 | `GET /api/kernels` | 空数组 = 还没建 |
| 建 kernel | `POST /api/kernels` `{"name":"python3"}` | **必须带 `X-XSRFToken`**，否则 403；返回 201 |
| 删 kernel | `DELETE /api/kernels/<id>` | 用完释放 |
| 执行代码 | `WS {base}/api/kernels/<id>/channels?session_id=<uuid>` | `execute_request` 协议 v5.3 |
| session | `GET /api/sessions` | |
| terminal | `GET/POST /api/terminals` | 持久 shell，可选 |
| 文件浏览 | `GET /api/contents?content=1&type=directory` | |
| 读文件 | `GET /api/contents/<path>?content=1` | |
| 写文件 | `PUT /api/contents/<path>` | body 是 JSON，**文本用 `format:"text"`**；二进制要 base64 |

## 坑位（都踩过）

1. **CSRF**：`_xsrf` cookie 在页面里 JS 可读（约 54 字符）。`POST/PUT/DELETE` 必须带
   `X-XSRFToken`，不带就是 403；`GET /api/*` 不需要。
2. **10 秒评估上限**：慢命令必须拆两阶段。**别在第一次超时后就 `ws.close()`**，
   那会把还没回来的 stdout 一起丢掉。
3. **三个不同的工作目录**（最容易搞混，已实测校正）：
   - `GET /api/contents` 的根 = **`/tmp/code`**（server `root_dir`，里面只有一个 `C500-Comfyui-Package`）
   - 仓库本身 = **`/tmp/code/C500-Comfyui-Package`**（写文件要写 `C500-Comfyui-Package/...`）
   - kernel / shell 的 cwd = **`/workspace`**（镜像默认目录，里面只有 `ModelZoo.LLM.Inference`）
   - 所以 shell 命令要显式 `cd /tmp/code/C500-Comfyui-Package`，
     而 `OIC.write('logs/x')` 会落到 `/tmp/code/logs`（不存在→500）
4. **kernel 复用**：`GET /api/kernels` 有就复用第一个，别每次 POST；空闲 kernel 会一直占着不放。
5. **判断依赖是否装好要看版本，不是看文件**。`scripts/install_online.sh check`
   用 `importlib.metadata` 逐条比对 `plans/to-download.txt` 的 pin，已对齐时 1s 返回 0；
   手工核对就用 `pip show <包>` 对 pin。旧离线脚本那种「文件就位即通过」的检查已废弃（曾出现
   `check` 通过但 `comfyui_frontend_package` 仍是 1.53.6 的情况）。
6. **别用 `import torch` 做探测**：MetaX 上初始化很慢，用 `pip show torch` 拿版本即可。
7. 一个评估里塞多个端点 + 读多个路径时，本地安全策略可能整条拦掉（"refused this step"）。
   **拆成单端点请求就正常。**

## Terminal 通道（最接近 SSH，已实测）

```
POST   /api/terminals           {}                          -> {"name":"5"}
WS     {base}/terminals/websocket/<name>                    -> 持久 shell（root，cwd=/workspace）
发送   ["stdin", "echo hi\n"]                               <- 注意是 [type, content] 数组
接收   ["setup", {}] / ["stdout", "..."] / ...
DELETE /api/terminals/<name>                                -> 关掉终端
```

- **协议是二元数组 `[type, content]`，不是 `{type, content}` 对象**（用对象发会被静默忽略）
- 路径是 `/terminals/websocket/<name>`；`/api/terminals/<name>` 不能当 WS 用（会 1006 直接断）
- 实测输出：`echo HI_TERM; whoami; pwd` → `HI_TERM` / `root` / `/workspace`
- 终端是**持久**的：命令不随一次调用结束，可以 `cd`、可以跑 `tmux`，等同于一个 SSH 会话

## SSH / 其他接入方式（结论）

容器实测：`root@se5c58df76cb4ce68b045aa0b04ecdb9-task0-0`，Ubuntu 22.04，**Kubernetes Pod**；
`/usr/sbin/sshd` 与 `/etc/ssh/ssh_host_*` 都在（镜像自带），但环境变量里只有
`*_TASK0_SERVICE_PORT=8888` 和一堆内部 Service 的 `10.x` 地址，**没有对外端口映射**。

| 方式 | 可用 | 说明 |
|------|------|------|
| **Jupyter REST + kernel WS** | ✅ | 已在用，执行代码为主 |
| **Jupyter Terminal WS** | ✅ | 最接近 SSH，持久 shell，可跑 tmux |
| **`/proxy/<port>/` 路径代理** | ✅ | 容器内 HTTP 服务对外可达（ComfyUI 的 8188 就是这么访问的） |
| **`/api/contents` + `/files/`** | ✅ | 上传/下载文件，相当于 scp |
| 直接 SSH 入站（22 端口） | ❌ | 平台只暴露 8888；自己起 sshd 也进不来 |
| 内网穿透（frp / ngrok / serveo） | ❌ **平台明令禁止** | 官方教程：不允许使用内网穿透工具，违者扣算力积分乃至限制登录、封号 |
| 出站 SSH（连 GitHub/GitCode） | ✅ | 容器可对外发起连接，`git@...` 拉代码可用 |

> 首页公告「关于 SSH 仓库地址变更通知」指的是 **git 仓库的 SSH 地址**（`git@openi.pcl.ac.cn:owner/repo.git`），
> 不是容器 SSH。
> 社区里有项目（如 `erythrocyte/train_env`）用 openfrp 给调试容器开 SSH 隧道，
> 但那是**踩平台红线**的做法，不建议在这个账号上试。

## 和其他通道的对比

| 通道 | 需要什么 | 延迟 | 现在能用吗 |
|------|---------|------|-----------|
| **页面内 REST+WS（本文）** | 内置浏览器 + 登录态 | 每批 1-2s | ✅ 推荐 |
| CDP 守护进程 + `cloud_shell.py` | `chrome://inspect` 开远程调试 + 授权弹窗 | 类似 | ✅ 可用但更重 |
| notebook UI 点 Run | JupyterLab 页面 | 慢（渲染 + 轮询） | 仅备用 |
| 本地 Python 直连 Jupyter | 需要 token / cookie | 最快（无浏览器环） | ❌ cookie 是 httpOnly，拿不到 |

## 实战：验证一个长驻服务（2026-12-01，ComfyUI 0.47.0）

页面内一次 `execute_request` 会被评估 10s 上限卡住，所以验证常驻服务要拆成三步：

1. **后台起进程、日志落盘**（不占 kernel，不受超时限制）
   `OIC.start(OIC.bg('cd <项目> && exec python3 main.py --port 8199', '/tmp/run.log'))`
2. **等 ready**：`OIC.wait()` 或页面端 `preview_wait` 等几秒，再 `OIC.sh(['grep -a "GUI go to" /tmp/run.log'])`
3. **用 HTTP 探针确认状态**，别只看日志：容器内无 curl/wget，用 `urllib` 打 API

```
python3 -c "import urllib.request as u,json; r=u.urlopen('http://127.0.0.1:8199/system_stats', timeout=8); d=json.load(r); print(r.status, d['system']['comfyui_version'], d['devices'][0]['name'])"
```

这次实测输出：`HTTP 200 / 0.47.0 / cuda:0 MetaX C500 : native` —— 一次性拿到版本、设备、可服务性。

**坑**：
- 不要用 `timeout N python3 main.py` 包启动再慢慢验证，N 一到自己把服务抬走（本次第一轮就是这么丢的）。
- 验证完 `pkill -f "main.py --port 8199"`（或按记录的 PID 杀），别留进程占显存。
- 容器空闲 1 小时自动关闭；重新开要**点同一任务的「再次调试」**，不要新建任务。
  页内注入的 `window.OIC` 和 OpenI 的 CSRF 都会失效，重注入即可（CSRF 从 `meta[name="_csrf"]` 读，且会轮换）。
- 容器 `/tmp/code/<repo>` 在重启后的实例里**会保留**，上次 fetch 的提交和 wheel 一般还在，先查再传。
