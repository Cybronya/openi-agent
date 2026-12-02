# 云端网速慢的整体解决方案（多层组合，2026-12-02 实测）

> 背景：平台对**单连接**限速（阿里源单连接 0.17 MB/s），高峰期还会整段抖动；
> 同时部分源缺包、GitHub 被封、https 到平台自己也被 TLS 拒绝。
> 单一招数都治不好，所以这里给的是**分层组合**，按代价从低到高用，
> 每一层都有实测数据支撑（数据来自实例 952913，同日多轮）。

## 一句话

**默认走「并发分段下载器 fastdl.py + pip --no-index 离线安装」**（`scripts/install_boost.sh`），
单文件从 0.21 → 1.14 MB/s（**5.3×**）、同一文件加连接可到 2.28 MB/s（**13×**）；
网络彻底不可用时退离线 wheel（零网络）。

---

## 0. 六层方案一览

| 层 | 手段 | 适用 | 实测收益 |
|----|------|------|---------|
| **L0 少下** | 先 `check` 再装；`/tmp/wheelcache` 命中直接跳过 | 总是 | 已对齐时 **1s** 返回；重跑只补缺的 |
| **L1 选源** | 阿里（全量）> 清华（快但缺包）> 中科大；官方 PyPI 不用 | 总是 | 官方 PyPI 29.6MB 跑 6 分钟未完成 |
| **L2 多连接** | 同一文件 Range 分段并发（8~16 连接） | **主力** | 0.17 → **2.28 MB/s（13×）** |
| **L3 多源** | 多镜像探测择优；某源缺包自动换下一个 | 清华缺 `media-assets-02` 时 | 免人工挑源；并发多源实测无明显增益（见 §4） |
| **L4 内网通道** | `git clone http://openi.pcl.ac.cn/...`（**必须 http**） | 拉本仓库/大件 | **1.07 MB/s**（https 直接 `gnutls_handshake` 失败） |
| **L5 离线兜底** | `install_offline.sh`（`packages/` 里的 wheel，零网络） | 断网/极端抖动 | 只花解压时间（秒级） |
| **L6 稳定性** | 段文件断点续传 + 重试退避 + 并发封顶 + 大小/sha256 校验 | 抖动链路 | 32 连接会握手超时；2×8 稳定 |

配套脚本：

| 脚本 | 作用 |
|------|------|
| `scripts/install_boost.sh` | **推荐入口**：`fastdl.py` 并发拉 → `pip --no-index` 离线装；失败自动回退 `install_online.sh` |
| `scripts/fastdl.py` | 多源 + 多连接下载器（断点续传、sha256 校验、平台过滤、缺包换源） |
| `scripts/install_online.sh` | 老的在线装（pip 单连接），保留做兜底 |
| `scripts/install_offline.sh` | 离线装（零网络） |
| `scripts/net_speedtest.py` | 测速（判断今天该用哪一层） |

---

## 1. 多连接并发：最有效的一招

同一文件（`mirrors.aliyun.com/ubuntu/ls-lR.gz`），6 秒窗口，只改连接数：

| 连接数 | 抓取量 | 速度 | 相对单连接 |
|--------|--------|------|-----------|
| 1 | 1.06 MB | 0.17 MB/s | 1× |
| 4 | 4.44 MB | 0.72 MB/s | 4.2× |
| 8 | 8.69 MB | 1.38 MB/s | 8.1× |
| **16** | 15.5 MB | **2.28 MB/s** | **13.4×** |

→ **这是单连接限速的直接证据**：连接数几乎线性扩大吞吐。

清华源不同（它单连接本来就快，但很快饱和）：

| 连接数 | 1 | 4 | 8 | 16 |
|--------|---|---|---|----|
| 速度 MB/s | 1.75 | **2.19** | 2.11 | 1.81 |

→ 清华 **4 连接即饱和**，加密无收益甚至回退；阿里需要 16 连接才吃满。

## 2. 真实依赖批次：pip 单连接 vs fastdl 并发

同一批 pin（`plans/to-download.txt`），同一网络时段：

| 文件 | 体积 | pip（单连接） | fastdl（8 连接） | 提升 |
|------|------|--------------|-----------------|------|
| comfyui-frontend-package 1.59.15 | 29.06 MB | **135.45 s / 0.21 MB/s** | **25.41 s / 1.14 MB/s** | **5.3×** |
| polars 1.0.0（样本包） | 29.6 MB | 73 s / 0.41 MB/s | — | — |
| av 18.1.0 | 34.13 MB | — | 36.27 s / 0.94 MB/s | — |
| comfyui-workflow-templates-media-api 0.3.84 | 95.51 MB | — | 89.72 s / 1.06 MB/s | — |
| comfy-angle 0.1.1 | 4.90 MB | — | 5.50 s / 0.89 MB/s | — |
| comfy-aimdo 0.6.0 | 0.42 MB | — | 0.15 s / 2.85 MB/s | — |

### 整批实测（同一套 pin，30 个文件）

| 方式 | 数据量 | 用时 | 速率 |
|------|--------|------|------|
| pip 单连接（按 0.21~0.41 MB/s 推算） | 439 MB | **~18~35 分钟** | — |
| **fastdl（2 文件并行 × 8 连接）** | **438.92 MB / 30 文件** | **233.2 s** | **1.88 MB/s** |

其中首轮有 2 个文件因镜像断流失败，**重跑一遍即补齐**（段文件复用，只补没下完的部分）：
`comfy_kitchen` 73.82 MB / 70.8 s、`media_assets_01` 89.81 MB / 91.6 s、
`media_assets_02` 87.08 MB / 80.0 s、`media_image` 85.26 MB / 76.1 s（均 0.98~1.12 MB/s）。

最终缓存 **28 个 wheel / 647.9 MB**，并且离线安装预演通过：

```bash
pip install --no-index --find-links /tmp/wheelcache --no-deps --dry-run -r plans/to-download.txt
# rc=0，Would install comfy-aimdo / comfy-kitchen / frontend / templates ... 共 9 个
```

## 3. 并发不是越大越好（这是踩到的坑）

- **总连接 32（4 文件 × 8）时开始批量 `TLS handshake timed out`**，整批大面积失败。
- 大文件在高峰期还会出现 `Remote end closed connection without response`、`read timed out`。
- 结论：**默认 2 文件 × 8 连接 = 16 封顶**；链路差时降到 1 × 4。
  `install_boost.sh` 默认就是 `JOBS=2 CONNS=8`，可用环境变量调。

## 4. 多源同时下同一个文件：能跑，但没赚到

3 个镜像（阿里 / 清华 / 华为）各开 4~8 条连接分段拉同一个文件：

| 每源连接数 | 总连接 | 速度 |
|-----------|--------|------|
| 4 | 12 | 0.94 MB/s |
| 8 | 24 | 1.20 MB/s |

对比**只用阿里 16 连接**：2.28 MB/s → **多源不如单源堆连接**。
原因：单连接限速是「每连接」的，多源的收益被分配到每个源的分段预算上，还额外增加了握手成本。
`fastdl.py` 因此把多源的作用定位在**「择优 + 缺包回退」**，不是「同时拉同一文件」。

## 5. 平台内网通道（拉自己的仓库）

| 方式 | 结果 |
|------|------|
| `git clone https://openi.pcl.ac.cn/cybronya/C500-Comfyui-Package.git` | ❌ `gnutls_handshake() failed: Internal error` |
| **`git clone http://openi.pcl.ac.cn/cybronya/C500-Comfyui-Package.git`** | ✅ **42.98 MB / 40 s = 1.07 MB/s**（40s 上限截断，未跑完） |

→ 容器里拉本仓库**必须用 http**，而且这条路不受公网限速影响，
大件（wheel 仓库、模型权重）优先走它，比任何镜像都稳。

## 6. 决策树（今天该用哪一层）

```
要装依赖？
├─ 先 bash scripts/install_online.sh check
│    └─ 已对齐 → 结束（1 秒）
├─ 默认：bash scripts/install_boost.sh        ← 并发拉 + 离线装（推荐）
│    └─ 全部失败 → 自动回退 install_online.sh（pip 单连接，慢但兼容）
└─ 断网 / 极端抖动：bash scripts/install_offline.sh（零网络，解压即装）

要拉 ComfyUI 源码？
├─ gh-proxy clone 已劣化（0.07 MB/s，2026-12-02 起）
├─ 首选 codeload tarball：https://codeload.github.com/comfyanonymous/ComfyUI/tar.gz/refs/heads/master
│    （12.43 MB / 76 s，解包 0.33 s）
└─ 本仓库自己：git clone http://openi.pcl.ac.cn/...（1.07 MB/s）

要装大模型权重？
└─ 走 OpenI 数据集 / ModelScope / 平台挂载，别用公网镜像硬拉
```

## 7. 坑位速查

| # | 现象 | 根因 | 解法 |
|---|------|------|------|
| 1 | 解析到 `*_aarch64.whl` 装不上 | 同版本号多架构，按版本号选会撞 | `fastdl.py` 已加平台过滤（只接 x86_64 / none-any） |
| 2 | 一批 `TLS handshake timed out` | 总连接 32 起，握手风暴 | `JOBS=2 CONNS=8`（16 封顶），链路差降到 1×4 |
| 3 | `Remote end closed connection` / `read timed out` | 镜像高峰期主动断流 | 重跑即可续传（段文件复用），脚本已带重试退避 |
| 4 | 清华源整批失败 | 清华**没有** `comfyui-workflow-templates-media-assets-02==0.1.36` | 默认源留阿里；fastdl 按源顺序自动跳过缺包源 |
| 5 | DNS 延迟常年 2000ms | 容器先试 IPv6 等 2s 回落 | 脚本只查 `AF_INET`；别把首包延迟当带宽 |
| 6 | `pip install --dry-run` 突然下 2GB | 阿里源无 PEP 658，dry-run 会整包下载 | 不要用它估体量，用 `fastdl.py --dry-run`（只解析） |

## 8. 复现

```bash
# 容器内，仓库根目录
python3 scripts/net_speedtest.py --no-pip          # 先看今天网络状况
python3 scripts/fastdl.py --req plans/to-download.txt --dry-run   # 只解析，不下载
bash scripts/install_boost.sh                      # 并发拉 + 离线装（推荐）
bash scripts/install_boost.sh check                # 只校验版本
CONNS=16 JOBS=1 bash scripts/install_boost.sh      # 大文件少时可吃满单文件带宽
```
