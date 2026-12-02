# 云端 ComfyUI 全流程记录与现行流程

> **用途**：把 2026-11-01 → 2026-12-02 的全部工作整理成一页，并给出**现在该怎么做**。
> 断点续做先看 `TASKS.md`；本文是「过程 + 结论 + 可执行流程」的合并版。
> `docs/CLOUD_DEPLOY_PLAYBOOK.md` 是表单/API 级别的操作细节，本文不重复。
>
> **最后更新**：2026-12-02（云端实例 951877 已 STOPPED，运行 03:09:00）

---

## 0. 一句话结论

**云端 ComfyUI 依赖全部走在线安装（镜像源现场 pip，实测 2.0 MB/s），启动与执行链路（含真实出图）已验证通过。**
2026-12-02 起**只剩在线一条路径**：仓库不存 wheel、没有离线安装脚本，
改依赖只需改 `plans/to-download.txt` 的 pin → 云端 `bash scripts/install_online.sh`。

---

## 1. 时间线（做过什么）

| 日期 | 事件 | 结果 |
|------|------|------|
| 2026-11-01 | 打通「网页操作 → 建任务 → 进容器 → 执行 shell」 | CDP/内核 WebSocket 通道稳定；建任务表单路径全部摸清 |
| 2026-11-01 | 依赖批次 1/2 安装 | 28/28 版本对齐，torch 栈未动 |
| 2026-11-01 晚 | 数据面整体并入 `F:\openi\C500-Comfyui-Package` | 嵌套独立 git，origin 指向 OpenI，云端部署链路不变 |
| 2026-11-02 | 200+ 一次性探针收敛成 `tools/cloud/actions.py` | 单次读页面 50 万 token → 1.5-2k token |
| 2026-11-30 | 全网测速 + 任务生命周期纠正 | GitHub 家族被限速（gh-proxy 前缀 19.6 MB/s）；**容器 1 小时空闲自动关，重开点「再次调试」不新建任务** |
| 2026-11-30 | ComfyUI 源码 0.42.0 → 0.47.0 | `git archive` 覆盖快照，`diff -rq` 与上游零差异 |
| 2026-12-01 | 批次 4：8 个新 wheel + pin 29 条 | `comfy-kitchen 0.2.42` 是 0.47.0 启动必需（旧版缺 `int8_decode`） |
| 2026-12-01 | 实例 951877 里装依赖 + 启动验证 | 9 包装上，`/system_stats` 200，0.47.0 / C500 native |
| 2026-12-02 | 在线安装实测 | 8 包 238MB / 116s ≈ **2.0 MB/s**，RC=0；已满足时 1s 返回 |
| 2026-12-02 | **安装策略收敛为仅在线** | 删除 `packages/` 与全部离线脚本，文档/记忆改口径 |
| 2026-12-02 | 启动 + 执行链路完整复测 | 1099 节点、空图工作流 `success`、PNG 落盘、GUI 经 `/proxy/8199/` 完整渲染 |
| 2026-12-02 04:06 | 实例 951877 空闲自动停止 | 运行 03:09:00；容器 `/tmp/code` 内容**跨实例保留** |
| 2026-12-02 晚 | 安装收敛为仅在线 + 容器复测 + 大模型能力 | 在线装 9 包、`check` 29/29、`cloud_up` 全绿；`llm_smoke.py` 0.49B @ 15.25 tok/s |

---

## 2. 当前云端状态（2026-12-02 核对）

| 项 | 值 |
|----|-----|
| 任务 | `cybro202611012346831`（调试任务，唯一一条） |
| 最近实例 | **951877 — STOPPED**，创建 2026-12-02 00:57:01，结束 04:06:13，时长 **03:09:00** |
| 资源 | METAX-GPGPU / 1×C500(64GB)，CPU 20，内存 50GB，访问 Internet=是 |
| 镜像 | `C500-py3.12-torch2.10-git-unzip-proxy-comfyui` |
| 仓库/分支 | `cybronya/C500-Comfyui-Package` / `master`（任务记录里钉的是建任务时的 commit `110df4e1a3`，容器内实际已更新到上游 2d06125） |
| 计费 | 2 积分/时，仅 RUNNING 时计费；关闭后不再消耗 |
| 容器内数据 | `/tmp/code/C500-Comfyui-Package` 跨实例保留（依赖与源码不用重拉） |

**恢复方式**：打开 <https://openi.pcl.ac.cn/cloudbrains/detail/951877> → 点 **「再次调试」**
（= `POST /api/v1/ai_task/restart?id=<旧id>`，平台会生成新实例 id，**不是新建任务**）。
⚠️ 不要「新建计算任务」：账号同时只允许 1 个等待/运行中的同类任务，新建会挡住再次调试。

---

## 3. 现行流程（优化后：6 步）

```
① 本机改代码/清单        →  git push OpenI（仓库只存脚本+pin，很小）
② 云端点「再次调试」      →  等 RUNNING，进 JupyterLab
③ 源码                   →  bash scripts/fetch_comfyui.sh   ← 浅拉取，几 MB tarball
④ 依赖+启动              →  bash scripts/cloud_up.sh        ← 一条命令搞定（已含③）
⑤ 访问                   →  <JupyterLab>/proxy/8199/
⑥ 用完                    →  什么都不用做，空闲 1 小时自动关
```

### 步骤 ①：本地提交

```bash
cd "/f/openi/C500-Comfyui-Package"
git add -A && git commit -m "..." && git push origin master
```

### 步骤 ②：重开容器

浏览器打开任务详情 → 「再次调试」→ 打开 JupyterLab（`window.OIC` 注入见 `docs/JUPYTER_API.md`）。

### 步骤 ③：源码（容器内浅拉取，仓库里不再有 comfyui/）

ComfyUI 上游天天更新，源码**不进 git**（`.gitignore` 忽略 `comfyui/`），容器里按需拉：

```bash
bash scripts/fetch_comfyui.sh                 # 没有才拉，默认跟上游 master
FORCE=1 bash scripts/fetch_comfyui.sh         # 更新到最新（保留 models/ custom_nodes/ input/ output/）
COMFY_REF=v0.47.0 bash scripts/fetch_comfyui.sh   # 固定版本
```

拉取顺序：codeload tarball → gh-proxy tarball → gh-proxy/直连 的 `git clone --depth 1`。
2026-12-03 容器实测：codeload 整包 **12.4 MB** 一次成功，解包秒级；tarball 天然不带 `.git`。
注意容器内拉**本仓库**必须用 `http://openi.pcl.ac.cn/...`（https 被 TLS 拒）。

### 步骤 ④：依赖 + 启动（本次新增的一键入口）

```bash
cd /tmp/code/C500-Comfyui-Package
bash scripts/cloud_up.sh          # 拉源码 → 校验 → 缺则装 → 启动 → 自检，一条命令
```

拆开用也可以：

| 命令 | 作用 |
|------|------|
| `bash scripts/install_online.sh check` | **只校验**云端已装版本 vs pin（秒级，不联网） |
| `bash scripts/install_online.sh` | 在线安装 core（阿里 → 清华 → 中科大 自动换源） |
| `bash scripts/install_online.sh all` | 再加批次 2（视觉/评测栈） |
| `python3 scripts/verify_comfy.py` | 健康自检：版本/设备/节点数/端到端出图 |

### 步骤 ⑤：访问 GUI

`<JupyterLab 地址>/proxy/8199/`（服务必须 `--listen 127.0.0.1`，由 Jupyter 代理出去）。

### 步骤 ⑥：收工

不用手动停 —— 1 小时无操作自动 STOPPED。想立刻停：任务详情「停止任务」。

---

## 4. 优化点（2026-12-02 落地）

| 优化 | 之前 | 现在 |
|------|------|------|
| **一键起服务** | 手动 `pkill` + `nohup` + 分别打 5 个 HTTP 接口 | `bash scripts/cloud_up.sh`（复用已有进程，日志固定 `/tmp/comfyui.log`） |
| **依赖幂等** | 每次重建容器都跑 pip 解析 | `install_online.sh` 内置 `check`：按 pin 比对版本，已对齐秒级返回；`cloud_up.sh` 自动先 check |
| **换源自动回退** | 阿里源断流靠 `--retries` 硬扛，整批失败要人改源 | 阿里 → 清华 → 中科大，前一个失败自动换；`PIP_INDEX` 可覆盖 |
| **验证可复现** | 每次手打 urllib 探针，结论靠人读 | `scripts/verify_comfy.py`：RC=0 才算通过，输出证据（版本/设备/节点数/落盘字节数） |
| **文档口径** | 离线/在线两套脚本、`check` 只查文件不查版本 | 2026-12-02 收敛为在线单一路径；`check` 按 pin 比对版本；install_online / cloud_up / playbook / README / AGENTS 一致 |
| **过程存档** | 散在 6 份日记 + 3 份文档里 | 本文一页汇总（时间线 + 状态 + 流程 + 优化记录） |

---

## 5. 验证证据（实例 951877，2026-12-02）

| 检查 | 结果 |
|------|------|
| 启动日志 | `To see the GUI go to: http://127.0.0.1:8199`；唯一 ERROR 是 aimdo 的 `failed to find an already-loaded module` → 自动降级为 legacy ModelPatcher（无害） |
| 版本行 | 0.47.0 / aimdo 0.6.0 / kitchen 0.2.42 / frontend 1.59.15 / templates 0.11.123 / embedded-docs 0.5.18 |
| 注意力后端 | `Using xformers attention` |
| `/system_stats` | 200，`cuda:0 MetaX C500 : native`，65120 MB |
| `/object_info` | 200，**1099 节点** |
| `/` `/queue` `/history` `/extensions` | 全 200 |
| GPU 计算 | torch `2.10.0+metax3.8.1.0`，512×512 matmul + `synchronize()` 正常，非 NaN |
| 端到端 | `EmptyImage → SaveImage` 提交 → `/history` `success` / `completed=True` → `output/startup_test_00001_.png` 落盘 |
| GUI | `/proxy/8199/` 完整渲染；console 仅 `cloud.comfy.org/api/features` CORS 与个别模板缩略图 404/429（非致命） |
| **未验证** | 真实模型出图：`comfyui/models/` 仅 133K 占位，MiniMax 5 个 safetensors 未上传 |

---

## 6. 关键约束（别踩）

1. **严禁**在容器装/升 `torch` `torchvision` `numpy` `scipy` `pillow` —— MetaX MACA 栈会坏。清单里没有它们，脚本一律 `--no-deps`。
2. 容器内 **没有 curl/wget**，只有 python3；探测用 `urllib`。
3. 容器 pip 默认配置坏（`install.trusted-host` 值里带字面引号）→ **任何不带 `-i` 的安装都会失败**，脚本都带 `-i`。
4. 不要用 `pip install --dry-run --ignore-installed` 估体积：阿里源无 PEP 658，会整包下载（甚至拉起 torch）。
5. `pkill -f` 会匹配执行通道自身 → 模式加字符类：`pkill -f 'mai[n].py --port 8199'`。
6. `torch.cuda.get_device_name(0)` 会初始化 CUDA context，MetaX 上很慢 → 自检只用 HTTP 接口。
7. 不要 `timeout 180 python3 main.py` 做启动验证 —— 验证期间会被自己掐死。
8. 页面内 `preview_evaluate` 单次 10s 上限 → 长任务用 `OIC.start(OIC.bg(cmd,log))` + 轮询；`import torch` 要分两阶段读。

---

## 7. 文件索引

| 文件 | 内容 |
|------|------|
| `TASKS.md` | 断点续做唯一入口（阶段进度、待办） |
| `docs/CLOUD_DEPLOY_PLAYBOOK.md` | 建任务表单 / 平台 API / 16 条坑位速查 |
| `docs/CLOUD_NETWORK_REPORT.md` | 2026-12-01 三轮全网测速原始数据（GitHub 结论已过时） |
| `docs/CLOUD_NETWORK_2026-12-02.md` | **2026-12-02 全量复测**（22 个目标 DNS/TCP、HTTP 吞吐、pip 四源、clone 对比、依赖批次可用性） |
| `C500-Comfyui-Package/scripts/net_speedtest.py` | 容器内测速脚本（同口径可复跑） |
| `docs/JUPYTER_API.md` | 页内 `window.OIC` REST/WS 用法 |
| `C500-Comfyui-Package/AGENTS.md` | 依赖项目硬性规则 |
| `docs/CLOUD_NET_BOOST.md` | **在线安装与网速优化**（选源实测 + 幂等 check + 换源 + 决策树 + 坑位） |
| `C500-Comfyui-Package/scripts/cloud_up.sh` | **一键：校验 → 安装 → 启动 → 自检** |
| `C500-Comfyui-Package/scripts/install_online.sh` | **唯一安装入口**（`check`/换源回退） |
| `C500-Comfyui-Package/scripts/verify_comfy.py` | 健康自检（RC=0 才算通过） |
| `C500-Comfyui-Package/scripts/llm_smoke.py` | **大模型能力**：ModelScope 拉权重 + transformers 推理 |
| `docs/LLM_CAPABILITY.md` | 大模型能力说明与实测（含 KV cache 坑位） |
| `docs/PLATFORM_MODELS.md` | **用平台模型**：建任务勾选 → 只读挂载；下载为何不可行（OBS 签名直链） |
| `C500-Comfyui-Package/scripts/link_models.py` | 把挂载的权重软链进 `comfyui/models/`（不复制） |
| `C500-Comfyui-Package/plans/to-download.txt` | 版本钉死唯一权威（29 条） |
| `memory/MEMORY.md` · `memory/YYYY-MM-DD.md` | 长期记忆 + 每日过程 |
