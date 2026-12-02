# 整合设计：网页操作 + 依赖管理

> 两个既有项目如何合成一条完整闭环。

## 一、为什么要整合

现状是两个割裂的项目：

| 项目 | 能做 | 不能做 |
|------|------|--------|
| `F:\openi`（网页操作） | 接管浏览器、读页面、云端执行 shell | 不知道依赖怎么管、装哪去 |
| C500-Comfyui-Package（依赖管理） | 依赖 pin 清单、镜像源安装、多批次 | 没法操作网页、没法在云端执行验证 |

真实工作流是交叉的：

```
看云端任务状态(网页) → 发现缺包 → 本地改 pin 清单(依赖) → git push
→ 云端安装(网页+shell，镜像源现场 pip) → 验证(网页读页面 / shell 跑 python)
```

整合后由 `cli/openi.py` 一条命令串起来。

## 二、整合方式：物理并入，嵌套保留独立 git（2026-11-01 定稿）

**演进过程**：最初方案是「双项目分离、原地引用」（见下文历史理由）；
2026-11-01 最终把数据面整体并入 `F:\openi\C500-Comfyui-Package\`，统一管理：

```
F:\openi\                                  ← 唯一项目根（控制面 + 数据面）
├── cli/openi.py                           统一入口
├── tools/web/                             网页操作能力
├── tools/cloud/                           云端操作能力
├── docs/
└── C500-Comfyui-Package\                  ← 数据面（嵌套仓库，自带独立 git）
    ├── plans/                             依赖 pin 清单与档案（不存 wheel）
    ├── scripts/                           安装/校验/测速脚本
    ├── logs/                              操作日志
    ├── AGENTS.md                          硬性规则（torch 禁令等）
    └── .git/                              独立历史 + origin 指向 OpenI 远程
```

**为什么嵌套保留独立 git**（而非 subtree 合并进主仓库）：
1. 数据面的 `origin` 指向 `openi.pcl.ac.cn/cybronya/C500-Comfyui-Package`，
   是云端平台部署链路的一环（平台建任务会 clone 它）——独立仓库可直接 `git push`，
   链路不变
2. 主仓库保持轻量（.git 不膨胀），将来主仓库若要推远程更轻松
3. `backup-full` 分支（旧完整历史）原样保留，可随时回溯
4. 主仓库 `.gitignore` 已忽略 `/C500-Comfyui-Package/`

历史理由存档（原「不搬动」方案）：git 历史 + `.freebuff/` 与 git 深度耦合 +
packages 982MB 不宜复制——最终以「整目录 robocopy 复制（含 .git）→ 验证 →
删原目录」的方式搬动，三个顾虑全部化解（复制保历史、.freebuff 随目录走、同盘复制快）。

`cli/openi.py` 的 `DEP_PROJECT` 指向项目根相对路径 `C500-Comfyui-Package`，
形成「控制面操作数据面」的关系（`sync` 子命令与 `tools/cloud/sync_wheels.py` 已随离线链路删除）。

## 三、能力矩阵

| 需求 | 命令 | 底层 | 状态 |
|------|------|------|------|
| 环境自检 | `openi doctor` | 检查 8 项 | ✅ |
| 看项目状态 | `openi status` | git log + 页面列表 + 任务进度 | ✅ |
| 读网页 | `openi web read openi` | CDP daemon → Runtime.evaluate | ✅ |
| 点按钮 | `openi web click` | CDP → 合成事件 | ✅ |
| 截图 | `openi web shot out.png` | CDP → captureScreenshot | ✅ |
| 云端执行 | `openi cloud "cmd"` | 内核 WebSocket | ✅ |
| 读云端文件 | `openi cloud-read <path>` | JupyterLab REST API | ✅ |
| **依赖安装（云端）** | `bash scripts/install_online.sh` | 镜像源现场 pip + 换源回退 | ✅ |
| 依赖对账 | `bash scripts/install_online.sh check` | `importlib.metadata` 对 pin | ✅ |

## 四、关键设计决策

### 4.1 统一用「内核 WebSocket」而非 UI 自动化
云端执行曾尝试 5 种方式（见下），只有 WebSocket 稳定：

| 方式 | 结果 |
|------|------|
| `POST /api/kernels/<id>/execute` | ❌ 404，端点被禁用 |
| UI 点 Run 按钮 | ❌ 跑的是另一个 cell |
| 合成 `KeyboardEvent` | ❌ CodeMirror 6 不响应 |
| `Input.dispatchKeyEvent` rawKeyDown | ❌ cell 被清空 |
| Run 菜单 | ❌ 虚拟渲染，DOM 找不到 |
| **内核 WebSocket** | ✅ |

### 4.2 守护进程模式消灭弹窗
Chrome autoConnect 端点**每次建连接都弹窗授权**。守护进程只连一次并保持，
后续命令走本地 TCP 8765 → **零弹窗**。

### 4.3 断点续做靠 TASKS.md
单文件、可勾选、含"下一步"指引。任何 agent 打开即知进度。

## 五、已实现的整合功能

### 5.1 依赖对账（`install_online.sh check`）
`check` 用 `importlib.metadata` 逐条比对 `plans/to-download.txt` 的 pin，
不联网、不安装；全部对齐返回 0（实测 **1s**）。

```
[CHECK] ComfyUI 依赖（v0.47.0 对应版本）: 清单 29 个包，已对齐 29 个
[OK] 版本全部对齐（无需安装）
```

这个能力直接解决了实际问题：容器重建后不必每次等 pip 解析，对齐就秒退。

### 5.2 安装（镜像源现场装）
`bash scripts/install_online.sh` 从阿里云源装 pin（失败自动换 清华 → 中科大），
`--no-deps` 保证不连带升级云端已有包。238MB 实测 116s。

### 5.3 装完即验
`bash scripts/cloud_up.sh` 装完自动启动 + 跑 `scripts/verify_comfy.py`（版本/设备/节点数/端到端），
RC=0 才算通过。

## 六、遗留问题与处理

| 问题 | 影响 | 处理 |
|------|------|------|
| 依赖版本不齐导致启动崩 | `comfy_kitchen.int8_decode` 缺失 | `install_online.sh` + `check` 按 pin 对齐 |
| 云端 PortAudio 缺失 | sounddevice 无法 import | P1 待办 |
| 依赖升级靠人工記 pin | 容易漏包 | 清单唯一权威 + `check` 对账 |
| `i_like_openi` 会话轮换 | 登录态失效 | 用 autoConnect 绕开 |

## 七、下一步路线

```
阶段 3 整合架构   ✅ 目录/CLI/文档/断点机制
阶段 4 依赖升级   ✅ 改为在线安装（镜像源现场 pip），不再存 wheel
阶段 5 校验修复   ✅ check 改为按 pin 比对版本
P1   云端补依赖   ⬜ libportaudio2
```

详见 `TASKS.md`。
