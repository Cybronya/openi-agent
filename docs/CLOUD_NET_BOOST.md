# 云端安装与网速优化（在线安装单一路径，2026-12-02 实测）

> 背景：平台对**单连接**限速（阿里源单连接 0.17 MB/s），高峰期整段抖动；
> 同时部分源缺包、GitHub 被封、https 到平台自己也被 TLS 拒绝。
> 依赖一律**在线安装**（不再存 wheel、不再走离线），所以这里的优化都是围绕
> 「选对源 + 少装 + 断了能续」做的，每条都有实测数据（实例 952913，同日多轮）。

## 一句话

**`bash scripts/install_online.sh`（或 `cloud_up.sh` 一条命令）**：
先 `check` 比对 pin（已对齐 **1s** 返回），缺则从镜像源现场装，
阿里 → 清华 → 中科大自动回退，`--timeout 60 --retries 5` 扛断流。
实测 8 包 / 238MB **116s ≈ 2.0 MB/s**（好时段）；低谷 0.2 MB/s 时靠换源而不是死磕。

> 为什么不做「下载器并发拉 wheel 再离线装」：pip 本身只走单连接，而平台限速是按连接算的
> （同文件 1 连接 0.17 → 16 连接 2.28 MB/s），所以这条路能快，但代价是要维护 wheel 仓库、
> 本机交叉下载、推 250MB 进仓库。2026-12-02 按用户要求**下线**，只保留在线安装。

---

## 0. 五层方案一览

| 层 | 手段 | 适用 | 实测收益 |
|----|------|------|---------|
| **L0 少装** | 先 `install_online.sh check`，对齐就退出 | 总是 | 已对齐时 **1s** 返回；重装只补缺的 |
| **L1 选源** | 阿里（全量）> 清华（快但缺包）> 中科大；官方 PyPI 不用 | 总是 | 阿里 0.2~2.0、清华 1.44、中科大 0.79、官方 6 分钟未完成 |
| **L2 自动换源** | 整批失败即换下一档源；`PIP_INDEX` 可锁定单源 | 阿里断流/整批 RC≠0 | 免人工挑源，高发包失败后自动跳过 |
| **L3 断流重试** | `--timeout 60 --retries 5`，pip 自带续传；失败重跑即可续装 | 抖动链路 | 大 wheel `Connection interrupted` 后自动续上 |
| **L4 大件走内网/镜像** | 本仓库 `git clone http://openi.pcl.ac.cn/...`；源码用 codeload tarball | 拉仓库/源码/模型 | 内网 clone **1.07 MB/s**（https 直接握手失败） |

配套脚本：

| 脚本 | 作用 |
|------|------|
| `scripts/install_online.sh` | **安装入口**：`core` / `all` / `check`，镜像源自动回退 |
| `scripts/cloud_up.sh` | **一键**：校验 → 缺则在线装 → 启动 → 自检 |
| `scripts/verify_comfy.py` | 健康自检（版本/设备/节点数/空图工作流端到端，RC=0 才算通过） |
| `scripts/net_speedtest.py` | 测速（DNS/TCP + HTTP 吞吐 + pip 单包），判断今天哪个源快 |

---

## 1. 选源：同一份 pin，四个源实测（2026-12-02，容器 952913）

固定样本 `polars==1.0.0`（约 29.6 MB，`pip download --no-deps`）：

| 源 | 用时 | 速度 | 备注 |
|----|------|------|------|
| 清华 | 20.54 s | **1.44 MB/s** | 最快，但**缺 `media-assets-02==0.1.36`**，装整批会 RC=1 |
| 中科大 | 37.65 s | 0.79 MB/s | 可用，最后一档回退 |
| 阿里 | 73.02 s | 0.41 MB/s | **29 条 pin 全覆盖** → 默认源 |
| 官方 PyPI | 6 分钟未完成 | — | 不用 |

阿里源真实批次（ComfyUI 0.47.0 的 8 个包，238MB）：

| 时段 | 结果 |
|------|------|
| 早间 | 8 包 238MB / **116s ≈ 2.0 MB/s**，RC=0 |
| 同日低谷 | frontend 29MB 用 **135s（0.21 MB/s）**，整批 12 分钟未完成 → 换源 |
| 已对齐时 | `check` **1s** 返回，不联网 |

→ **默认源必须是阿里**（唯一全量覆盖），清华只作回退；速度随时段波动 10 倍，
所以脚本要能整批换源，而不是在一个源上硬等。

## 2. 幂等：先 check 再装

`install_online.sh check` 用 `importlib.metadata` 逐条比对 pin，不联网、不安装：

```bash
bash scripts/install_online.sh check        # 已对齐 → 1s 退出 0
bash scripts/install_online.sh check all    # 连批次2 一起校验
```

`cloud_up.sh` 内部先跑 check，对齐就跳过安装 → 容器重建后起服务通常几秒完成。
**不要用文件是否“就位”判断装没装**（老离线脚本的 `check` 只看文件齐全，不看版本，踩过）。

## 3. 换源与重试

```bash
bash scripts/install_online.sh              # 阿里 → 清华 → 中科大 自动回退
PIP_INDEX=https://mirrors.ustc.edu.cn/pypi/web/simple bash scripts/install_online.sh   # 锁定单源
```

- 每个源都带 `--timeout 60 --retries 5`：阿里源大 wheel 偶发 `Connection interrupted`，
  pip 会从断点续传，不需要重下整包。
- 整批失败（如清华缺包 `No matching distribution found`）会直接换下一档，不浪费重试。
- 中途被杀 / 断连：**重跑同一条命令即可**，已装的 `already satisfied` 会瞬间跳过。

## 4. 大件（仓库 / 源码）不要用公网镜像硬拉

| 方式 | 实测 |
|------|------|
| `git clone https://openi.pcl.ac.cn/cybronya/C500-Comfyui-Package.git` | ❌ `gnutls_handshake() failed` |
| **`git clone http://openi.pcl.ac.cn/cybronya/C500-Comfyui-Package.git`** | ✅ **1.07 MB/s**（不受公网限速影响） |
| `gh-proxy.com` clone 上游 ComfyUI | 从 19.6 MB/s 掉到 **0.07 MB/s**（2026-12-02 起） |
| **codeload tarball** `https://codeload.github.com/comfyanonymous/ComfyUI/tar.gz/refs/heads/master` | 12.43 MB / 76 s，`tar xzf` 0.33 s |

→ 容器里拉本仓库**必须用 http**；源码同步用 codeload tarball 整包（`git archive` 展开不带 `.git`）。
模型权重走 OpenI 数据集 / ModelScope / 平台挂载，别用公网镜像拉。

## 5. 决策树

```
要装依赖？
├─ bash scripts/install_online.sh check
│    └─ 已对齐 → 结束（1 秒）
├─ 默认：bash scripts/install_online.sh        ← 阿里 → 清华 → 中科大
│    ├─ 阿里此刻极慢（>10 分钟）→ 直接换源：
│    │    PIP_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple bash scripts/install_online.sh
│    └─ 断了/Ctrl-C → 原命令重跑，续装
└─ 要连服务一起起：bash scripts/cloud_up.sh

要拉 ComfyUI 源码？
├─ 首选 codeload tarball（12.43 MB / 76 s）
└─ 本仓库：git clone http://openi.pcl.ac.cn/...（1.07 MB/s，必须 http）
```

## 6. 坑位速查

| # | 现象 | 根因 | 解法 |
|---|------|------|------|
| 1 | 任何不带 `-i` 的 pip 安装都失败 | 容器 pip 配置坏（`install.trusted-host` 值带字面引号） | 一律用 `install_online.sh`（恒带 `-i`） |
| 2 | 清华整批失败 | 清华**没有** `comfyui-workflow-templates-media-assets-02==0.1.36` | 默认源留阿里，清华只作回退 |
| 3 | `pip install --dry-run` 突然下 2GB | 阿里源无 PEP 658，dry-run 会整包下载 | 不要用它估体量；体量看 pin 对应 wheel 大小 |
| 4 | `Connection interrupted ... Attempting to resume` | 镜像高峰期主动断流 | 正常现象，pip 会续传；脚本已加 `--timeout 60 --retries 5` |
| 5 | DNS 延迟常年 2000ms | 容器先试 IPv6 等 2s 回落 | 别把首包延迟当带宽；测速脚本只查 `AF_INET` |
| 6 | 容器里 `git clone https://openi...` 失败 | 平台 https 被 TLS 拒绝 | 用 `http://` 协议 |
| 7 | `pip show` 版本没变但代码报缺符号 | pin 没更新 / 装的是旧批次 | 先改 `plans/to-download.txt`，再跑 `install_online.sh` |

## 7. 复现

```bash
# 容器内，仓库根目录
python3 scripts/net_speedtest.py --no-pip     # 先看今天网络状况（哪个源通、多快）
bash scripts/install_online.sh check          # 只校验版本（1s）
bash scripts/install_online.sh                # 在线装 core（自动换源）
bash scripts/install_online.sh all            # 再加批次2
bash scripts/cloud_up.sh                      # 校验 + 装 + 启动 + 自检
```
