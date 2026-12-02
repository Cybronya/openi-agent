# TASKS.md — 项目总控台

> **这是断点续做的唯一入口。** 任何 agent 接手时先读这里，再读 `memory/MEMORY.md`。

## 项目定位

一个完整闭环：**操作网页 → 云端拉源码 → 镜像源现场安装依赖 → 验证**。
（依赖只走在线安装：仓库只存 pin 清单、不存 wheel；离线链路已于 2026-12-02 删除。）

由两个既有项目整合而成：

| 来源 | 路径 | 角色 | 能力 |
|------|------|------|------|
| 网页操作 | `F:\openi` | **控制面** | CDP 接管浏览器、读取/操作页面、云端容器命令执行、CLI |
| 依赖管理 | `F:\openi\C500-Comfyui-Package`（已并入，嵌套独立 git） | **数据面** | 依赖 pin 清单、镜像源在线安装、多批次、git 分发 |

## 整合后结构

```
F:\openi\
├── TASKS.md                  ← 本文件，断点续做入口
├── README.md                 项目总览
├── cli\
│   └── openi.py              ★ 统一 CLI（doctor/web/cloud/cloud-read/sync/status）
├── tools\
│   ├── web\                  网页操作
│   │   ├── cdp_daemon.py         ★ 常驻守护进程（一次授权，零弹窗）
│   │   ├── cdp_autoconnect.py    autoConnect 直连（会弹窗）
│   │   ├── cdp.py                 独立实例模式
│   │   ├── jlab.py                ★ 从 .js 文件执行 JS（避 shell 引号地狱 + 大 payload 分片）
│   │   ├── nb_exec.py             笔记本代码执行
│   │   ├── watch_status.py        状态轮询
│   │   └── cdp_multitab.py        多标签示例
│   └── cloud\                云端容器
│       ├── actions.py            ★ 平台高层动作库（读表单/弹窗选择/真实点击提交）
│       ├── platform_api.py       平台 API（查/停/建任务）
│       ├── cloud_shell.py        ★ 内核 WebSocket 执行 shell
│       └── cloud_exec.py         笔记本 UI 方式执行（备用）
├── C500-Comfyui-Package\     ★ 数据面（2026-11-01 整体并入，嵌套保留独立 git，
│                               origin 指向 OpenI 远程，云端部署链路不变）
│   ├── plans\                    清单（to-download.txt 版本权威 / cloud-env.md 环境权威）
│   ├── scripts\                  fetch_comfyui.sh / install_online.sh / cloud_up.sh / link_models.py / verify_comfy.py（comfyui/ 不入库，容器内浅拉取）
│   └── logs\                     操作日志
├── docs\
│   ├── INTEGRATION.md         ★ 整合设计文档
│   ├── BROWSER_CDP_GUIDE.md   网页操作完整方法论
│   ├── cloud_project\         云端项目文档存档
│   └── screenshots\
├── memory\                    ★ agent 记忆区（MEMORY.md + 每日日记）
└── skills\                    agent 技能沉淀（browser-cdp）
```

数据面已整体并入本仓库根下（原 `F:\Program Files\Git\C500-Comfyui-Package` 已搬迁），
嵌套保留独立 git 与远程推送通道，主仓库 `.gitignore` 忽略该子目录。

---

## 当前线上状态（2026-12-01 核对，以本节为准）

| 项 | 值 |
|----|-----|
| 账号 | `cybronya`（id 190540），内置浏览器会话（关标签重开仍登录） |
| 计算任务 | 2 条：旧任务 `cybro202611012346831`（实例 952913 已于 2026-12-02 手动 STOPPED）；新任务 **`cybro20261203024542`**，调试任务，**实例 952999 RUNNING**，建时就勾选了平台模型 `minimax-h3-toolkit`（`pretrain_model_id_str=ec214841-…`）。用完不用手停，空闲 1 小时自动关 |
| 实例沿革 | 951682 →（自动关）951877 →（再次调试）952913 →（停止）→ **新任务 952999**；更早 951567 / 950726 / 950712 / 920100 全部 STOPPED。日常重开仍点同一任务的「再次调试」；**只有要换「引入的模型/镜像/规格」时才新建任务**（建前必须先停旧的，同类任务同时只允许 1 个） |
| 现行流程 | 见 **`docs/CLOUD_WORKFLOW.md`**（一页：时间线 / 云端状态 / 6 步流程 / 优化记录）。容器内一键起服务：`bash scripts/cloud_up.sh`（第一步浅拉取 ComfyUI 源码，仓库不再存源码） |
| 最近复测 | 2026-12-03（平台时间）新实例 **952999** 全新容器跑通：`cloud_up.sh` 在线装 9 包（106s，阿里源）→ `check` 29/29 对齐 → ComfyUI **0.47.0** / torch 2.10.0+metax3.8.1.0 / python 3.12.11，设备 `cuda:0 MetaX C500 : native` 65120 MB，节点 1098，测试工作流 `completed=True`。随后 `link_models.py` 建 16 条软链（159.4 GB），`/models/{diffusion_models,vae,loras,text_encoders}` 枚举 4/3/7/2 |
| 大模型 | 容器可跑文本 LLM：`python3 scripts/llm_smoke.py`（ModelScope 拉权重 + 镜像自带 transformers）；实测 0.49B @ 15.25 tok/s，详见 `docs/LLM_CAPABILITY.md` |
| 平台模型 | 建任务勾选「模型」→ 只读挂载 `/tmp/pretrainmodel/<名称>`（当前 `minimax-h3-toolkit` 160GB）；`scripts/link_models.py` 软链进 ComfyUI，已能在 `/models/*` 列出（952999 复验通过；新容器 `comfyui/models` 可能整个不存在，脚本现已自动 mkdir）。下载不可行（OBS 签名直链需登录态）；纯接口建任务见 `docs/PLATFORM_MODELS.md` §1.1 |
| ComfyUI 版本 | **0.47.0**（upstream commit `3b917711`，2026-11-30），本地仓库与云端容器均已同步，8 个新依赖 wheel 已装、启动验证通过 |
| 排队情况 | 2026-12-01 18:28 提交的 951524 卡了 50 分钟（`[FailedScheduling] all nodes are unavailable: 26 node(s) resource fit failed`），停止后 19:18 重排为 951567，排队第 2 位，约 20:09 转为 RUNNING |
| 网络 | 非全局限速，GitHub 被针对性限速（直连 clone 0.017 MB/s）；**clone 走 `https://gh-proxy.com/https://github.com/…` 实测 19.6 MB/s**，详见 `docs/CLOUD_NETWORK_REPORT.md` |
| 积分 | 余额 1175.80，资源规格 M 2.00 积分/时（约 587 小时） |
| 资源 | 无长期占用的 GPU 实例；任务按需启停 |
| 操作通道 | **内置浏览器接管**（`preview_*`），见 `memory/MEMORY.md`「内置浏览器接管通道」一节 |

> ⚠️ 内置浏览器通道**仅本 agent 验证过**，未在其他 agent 上测试；其他 agent 仍走 `tools/web/cdp_daemon.py`。

---

## 进度总览

**完成度：6 / 6 阶段**（100%）｜主线闭环已端到端跑通并留档

| # | 阶段 | 状态 | 说明 |
|---|------|------|------|
| 0 | 环境准备 | ✅ 完成 | Node v22.14.0 于 `F:\Program Files\Nodejs`；chrome-devtools-mcp v1.12.0；Python + websockets |
| 1 | 网页操作能力 | ✅ 完成 | CDP 守护进程打通，8 项能力全通过，零弹窗 |
| 2 | 云端容器执行 | ✅ 完成 | 内核 WebSocket 通道打通，shell/安装/验证全通 |
| 3 | **整合架构** | ✅ 完成 | 目录分类、CLI（6 子命令）、TASKS.md 断点机制、INTEGRATION.md |
| 4 | **本地↔云端同步** | ✅ 完成 | 8 个新 wheel 已 push 远程；建任务 920100 克隆最新代码 |
| 5 | **校验缺陷修复** | ✅ 完成 | `check` 改为按 pin 比对版本（不再只看文件） |
| 6 | **部署验证** | ✅ 完成 | 任务 920100 RUNNING → 进容器安装 → 28/28 版本对齐，frontend 升到 1.57.1，torch 栈完好 |
| + | **ComfyUI 云端启动** | ✅ 完成 | 0.42.0 @ MetaX C500 native（notebook 后台线程方式，日志流式可见），浏览器经 `/proxy/8188/` 访问 |

**数据面已并入本仓库**（2026-11-01 晚）：`C500-Comfyui-Package/` 嵌套独立 git，
原目录已删除；主仓库已推 https://github.com/Cybronya/openi-agent（c1edd90）。

---

## 工具精炼（2026-11-02）✅

11-01 晚的建任务流程靠 100+ 个一次性探针脚本（`js_click_*` / `select_*` / `do_clickat_*`）
硬试出来，散落根目录 165 个 + `tools/cloud` 42 个。已收敛为：

**`tools/cloud/actions.py`** —— 8 个参数化动作，覆盖原来全部探针能力：

| 动作 | 作用 |
|------|------|
| `tasks` | 读任务列表（id/名称/状态/资源） |
| `form` | 读创建表单每行当前值 |
| `pick --row --tab --target` | el-tree 弹窗选模型/项目/数据集（自动勾 checkbox + 真实点击确定） |
| `image --tab --target` | 选镜像（点「使用」） |
| `click --text` | 按文本点击（真实鼠标事件） |
| `submit` / `debug` | 提交表单 / 点「调试」进容器 |
| `pages` | 列标签页 |

**关键坑位已内化**（不必再试）：
1. el-dialog teleport 到 body → 用 `style.display !== 'none'` 判可见，不用 `offsetParent`
2. el-tree 必须勾 `.el-checkbox__inner` 才注册选中，只点节点无效
3. 确定/提交按钮 JS `.click()` 不触发 Vue → 取 `getBoundingClientRect()` 中心后走 CDP `clickat`
4. 一次 eval 串全流程会超时 → 拆 setup + clickat 两阶段

**清理结果**：根目录 165 个残留 + `tools/cloud` 42 个未跟踪脚本归档到 `.trash/2026-11-02/`；
65 个已跟踪探针 + 2 个未引用 DOM dump 走 `git rm`（历史可恢复）。
保留 5 个有文档引用的：`js_comfy_start` / `js_create_kernel2` / `js_nb_run` / `js_nb_read` / `js_toolbar_probe`。

**token 影响**：单次读页面从「全页 HTML 50 万 token（不可行）」降到「结构化摘要 1.5-2k」，
且不再有试错循环（一次失败重试约 5-10k）。

---

## 阶段 4：依赖升级与安装 ✅ 完成

### 背景
ComfyUI 升级后依赖 pin 也要跟着升，云端实装版本落后于 `requirements.txt`。
做法固定为：改 `plans/to-download.txt` 的 pin → 云端 `bash scripts/install_online.sh`。

### 版本差异（8 个包）
| 包 | 本地/requirements | 云端实装 |
|----|------------------|---------|
| comfyui-frontend-package | 1.57.1 | 1.53.6 |
| comfyui-workflow-templates | 0.11.96 | 0.11.70 |
| comfyui-embedded-docs | 0.5.14 | 0.5.12 |
| comfy-aimdo | 0.6.0 | 0.5.5 |
| comfy-kitchen | 0.2.40 | 0.2.35 |
| comfyui-workflow-templates-core | 0.3.387 | 0.3.361 |
| comfyui-workflow-templates-json | 0.1.122 | 0.1.96 |
| comfyui-workflow-templates-media-assets-02 | 0.1.23 | 0.1.6 |

### 已完成
- [x] 版本差异定位：按 8 个包的 pin 对照云端实装版本
- [x] 建任务 920100，平台自动 clone 仓库到 `/tmp/code/<repo-name>/`
- [x] 云端在线装 core（28 包）→ 安装成功，RC=0（现统一用 `bash scripts/install_online.sh`）
- [x] 版本核对 **28/28 全对齐**；frontend 1.53.6→**1.57.1**；torch 2.10.0+metax3.8.1.0 /
      numpy 1.26.4 / scipy 1.16.0 / pillow 11.2.1 **均未被破坏**

**★ 结论**：依赖在容器内用镜像源现场装即可，**不需要任何自建上传通道**；
仓库落在 `/tmp/code/<repo-name>/`，容器内 `cd /tmp/code/C500-Comfyui-Package` 后跑脚本。

**下一步（剩余待办）**：
1. ~~装 batch2~~ ✅ **已完成（2026-11-01 晚）**：
   31 包全部安装成功，import 验证 **15/15 OK**；torch `2.10.0+metax3.8.1.0` / numpy 1.26.4 /
   scipy 1.16.0 / pillow 11.2.1 **均未被破坏**
2. 云端任务 920100 持续 RUNNING 的计费问题待确认
3. 装 `libportaudio2` 解决 sounddevice 导入失败

### ★ 容器内 git 更新链路（2026-11-01 晚验证）

- **容器访问 `openi.pcl.ac.cn` 的 https 在服务端被 TLS 拒绝**（gnutls/OpenSSL 均报
  `TLSV1_ALERT_INTERNAL_ERROR`；`mlunotebook.openi.org.cn` 不受影响）
- **绕过方法：git remote 改用 `http://` 协议**，pull 正常（实测 `Already up to date.`）
- 云端 `/tmp/code/C500-Comfyui-Package` 当前 commit = `110df4e` = 远程最新
- **notebook UI 执行链路已打通**（`tools/cloud/js_nb_*.js`）：
  建 notebook（Launcher 卡片 fallback）→ CodeMirror.setValue 写入 →
  工具栏 Run 按钮**真实点击**（`[title="Run..."]` 是 **title 而非 aria-label**！
  坐标 (502,73)，完整 pointer/mouse 事件序列）→ 轮询 `.jp-OutputArea-output`。
  与内核 WebSocket 通道（`cloud_shell.py`）结果一致，互为备份
- 守护进程沙箱兼容：`active_endpoint()` 现支持 `OPENI_CHROME_USER_DATA` 环境变量
  覆盖 + 真实用户目录兜底（沙箱会重定向 LOCALAPPDATA）

> 完整操作手册见 **`docs/CLOUD_DEPLOY_PLAYBOOK.md`**（含表单真实路径、全部 API、16 条坑位速查）。

### 上传通道的技术要点（踩了 6 个坑）
1. **Windows 命令行 32KB 限制** → 大 payload 走 stdin
2. **asyncio readline 64KB 限制** → 守护进程协议改为 8 字节长度前缀 + 二进制
3. **Runtime.evaluate 大字符串卡死** → `jlab.run_js` 分片累积到 `window.__jsBuf` 再执行
4. **REST PUT 不接受二进制 blob** → 报 400 Invalid JSON，必须用 base64 JSON body；本项目改走内核通道
5. **Python 字符串字面量缺引号** → 内核侧代码要用 `repr()` 生成，不是 `json.dumps()`
6. **stream 消息晚于 execute_reply** → 收到 reply 后延迟 800ms 再收尾

---

## 阶段 5：校验缺陷修复 ✅ 完成

老脚本的 `check` 只看「文件是否就位」不看版本（曾出现 `check` 通过但 frontend 仍是旧版），
已改为 `install_online.sh check`：用 `importlib.metadata` 逐条比对 `plans/to-download.txt` 的 pin，
不联网、不安装，全部对齐返回 0。

### 附带修复
- 安装前清单清洗去注释/空行，改用临时文件（避开 `sh` 不支持 `<()` 进程替换）
- `all` 模式 case 分支格式修正

### 验证
```
$ bash scripts/install_online.sh check
[CHECK] ComfyUI 依赖（v0.47.0 对应版本）: 清单 29 个包，已对齐 29 个
[OK] 版本全部对齐（无需安装）
[DONE] 全部校验通过（未安装）
```

---

## 待办补充区

> 新发现的待办写在这里，按优先级排列。

### P1 — 重要
- [ ] **容器默认 pip 配置坏了**（2026-11-30 测出）：`install.trusted-host` 值里带字面引号，
      导致唯一索引 `http://mirrors.aliyun.com/pypi/simple` 被 pip 忽略 —— **任何不带 `-i` 的安装都失败**。
      修：`pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple`。
      另：容器内**没有 curl/wget**，脚本用 python `urllib`。
      完整网速数据见 `docs/CLOUD_NETWORK_REPORT.md`（GitHub 0.67 Mbps / PyPI 0.35 / 清华 34.5 / 阿里 8.4）。
- [x] ~~**ComfyUI 0.47.0 的 5 个依赖缺口**~~ **已完成（2026-12-01）**：pin 更新至 29 条、
      云端在线装好 9 包（含 comfy-aimdo 0.6.0），0.47.0 启动 HTTP 200 验证通过。
      当时实测对比（供回溯）：
      | 包 | 0.47.0 要求 | 云端实装（装前） | 仓库旧 pin |
      |---|---|---|---|
      | comfyui-frontend-package | 1.59.15 | 1.53.6 | 1.57.1 |
      | comfyui-workflow-templates | 0.11.123 | 0.11.70 | 0.11.96 |
      | comfyui-embedded-docs | 0.5.18 | 0.5.12 | 0.5.14 |
      | comfy-aimdo | 0.6.0 | 0.5.5 | 0.6.0 ✅ |
      | comfy-kitchen | 0.2.42 | 0.2.35 | 0.2.40 |
      `comfy-kitchen` 缺 9 个新符号（`window_attention` / `int8_decode` / `gated_delta_*` /
      `flash_attention_decode_gqa` 等），0.47.0 源码已直接引用 → 需升级依赖。
      补齐流程：更新 `plans/to-download.txt` 钉定 → README 登记 → 云端跑 `scripts/install_online.sh`。
- [x] ~~**本地仓库 ComfyUI 快照滞后**~~ **已完成**：本地 `C500-Comfyui-Package/comfyui/` 已换成 0.47.0
      （`diff -rq` 与上游零差异），分 5 个 commit 推到 OpenI 远程（`f382658`）。
- [x] ~~**容器内引入大模型能力**~~ **已完成（2026-12-02）**：`scripts/llm_smoke.py`，ModelScope 拉权重，
      0.49B 模型在 C500 上 15.25 tok/s；KV cache 在 MACA torch 上不可用 → 已回退 `use_cache=False`。
- [ ] **ComfyUI 工作流缺模型文件**：历史工作流 `video_minimax_h3_t2v`（MiniMax H3 文生视频）
      提示 5 个问题，safetensors（unet/clip/vae/audio_vae）未上传容器。
      ComfyUI 本体已跑通，补齐模型即可出片（体积大，走 git 仓库或分块上传待定）。
- [ ] **云端 PortAudio 缺失**：`sounddevice` 已装但 import 失败（`OSError: PortAudio library not found`）。
      需在云端容器装 `libportaudio2`（apt），非 Python 包问题。
- [x] ~~**云端任务计费**~~（2026-11-30 核对：列表已无长跑实例，旧任务 950712 为 STOPPED；
      现在按「用时才 RUNNING」方式启停，不再有长期占用）
- [ ] **云端旧依赖清理**：云端 python3 -m pip 里可能残留旧版依赖，`check` 会指出未对齐项，
      按提示重装即可（不需要手工删文件）。

### P2 — 改进
- [ ] `install_online.sh check` 结果与云端 freeze 自动对账（`plans/cloud-full-freeze.txt`）
- [ ] 安装进度可视化（`scripts/progress.py`）
- [ ] 镜像源测速结果缓存（避免每次现测）

### P3 — 增强
- [ ] `openi doctor` 增加云端内核状态检查
- [ ] 云端状态快照存档（便于回溯）
- [ ] 文档站化（docs → 索引页）

---

## 断点续做指引

**接手时按这个顺序**：
1. 读本文件 → 知道做到哪了
2. 读 `memory/MEMORY.md` → 知道技术决策与踩过的坑
3. 读 `memory/2026-11-01.md` → 知道详细过程
4. 按上面「下一步」继续

**每次做完一件事**：
1. 更新本文件对应阶段的 checkbox
2. 追加 `memory/YYYY-MM-DD.md`
3. 若是技术决策，写进 `memory/MEMORY.md`

**注意事项**：
- `tools/web/cdp_daemon.py` 若未运行，先起它：
  ```bash
  python -u tools/web/cdp_daemon.py --serve
  ```
  端口 8765。Git Bash 下 `kill` 不掉旧进程，用 PowerShell
  `Stop-Process -Id <pid> -Force`（`netstat -ano | grep 8765` 查 PID）。
- 云端容器需 JupyterLab 页面已打开且 `chrome://inspect/#remote-debugging` 已开启。
- 上传大文件后守护进程可能短暂卡顿（Runtime.evaluate 大字符串），
  必要时重启守护进程。
