# 容器网络测速报告（2026-12-02 · 实例 952913）

**测试对象**：OpenI 启智集群 C500 容器（任务 `cybro202611012346831` 重启出的新实例 **952913**，
由 951877 点「再次调试」得到；METAX-GPGPU / 1×C500 64GB / 20 CPU / 50GB 内存）。
**测试时间**：2026-12-02（容器内时间）。
**入口**：内置浏览器 → 任务详情 →「再次调试」→ JupyterLab → kernel WebSocket 通道执行。
**方法**：容器内**没有 curl**（有 wget），全部用 Python 3.12 `urllib`/`socket`/`subprocess` 计时；
脚本已入库 `C500-Comfyui-Package/scripts/net_speedtest.py`（同口径可复跑）。

| 环境项 | 值 |
|--------|-----|
| 系统 | Ubuntu 22.04.3 LTS，kernel 5.15 |
| Python / pip | 3.12.11 / pip 26.2.1（/opt/conda） |
| CPU | 96 vCPU（可见） |
| curl / wget | **无** / 有 |

---

## 一句话结论

1. **国内镜像仍是唯一稳定通道**，但**清华源并不完整**：pin 清单里的
   `comfyui-workflow-templates-media-assets-02==0.1.36` 在清华找不到 → 整批安装直接失败。
   所以默认源**必须留在阿里云**（只有它 29 条 pin 全覆盖），清华/中科大只能做应急。
2. **`gh-proxy.com` 已明显劣化**：昨天实测 clone 19.6 MB/s，今天 75s 只抓到 **5.56 MB（0.07 MB/s）**，
   archive 下载 0.05 MB/s → **不能再当主力**。今天可用的 GitHub 通路是
   **codeload tarball**（整包 12.43 MB，突发 1.44 MB/s，全程 0.16 MB/s）。
3. **官方 PyPI 依旧不可用**：29.6 MB 的包跑了 6 分钟没下完，只能中断。
4. 出站策略有细微变化：`raw.githubusercontent.com` 从「不可达」变成**可建连 49 ms**；
   但 `github.com:443` 从「60 ms 可连」变成**建连超时**，`huggingface.co` / `registry-1.docker.io` 仍不通。

---

## 1. DNS / TCP 443（毫秒，单次）

> 容器 DNS 仍会先试 IPv6（AAAA）等 2s 再回落 IPv4 —— 表里所有 **2009 ms 的 DNS 都是这个假延迟**，
> 不是带宽问题；本表统一只查 `AF_INET`。

| 目标 | IP | DNS | TCP 443 | 判断 |
|------|-----|-----|---------|------|
| openi.pcl.ac.cn（平台） | 223.111.244.6 | 2.7 | **33.8** | 内网级，好 |
| mlunotebook.openi.org.cn | 120.237.18.54 | 152.9 | **1.5** | 容器宿主，极快 |
| mirrors.aliyun.com | 153.35.101.65 | 42.4 | 43.5 | 通 |
| pypi.tuna.tsinghua.edu.cn | 101.6.15.130 | 16.6 | 101.3 | 通 |
| mirrors.ustc.edu.cn | 202.38.95.110 | 10.9 | 42.6 | 通 |
| mirrors.huaweicloud.com | 123.249.118.101 | 41.8 | 48.3 | 通 |
| mirrors.cloud.tencent.com | 218.60.51.57 | 430.7 | 58.3 | 通（DNS 偏慢） |
| pypi.org | 151.101.0.223 | 426.8 | 48.4 | 通但吞吐极差（见 §3） |
| files.pythonhosted.org | 151.101.0.223 | 8.6 | 48.8 | 通 |
| **github.com** | 20.247.166.64 | 42.7 | **超时** | 建连失败 |
| codeload.github.com | 57.155.223.241 | 10.2 | 60.7 | 通（今天的主通路） |
| **raw.githubusercontent.com** | 185.199.108.133 | 144.4 | **49.1** | **状态反转：昨天不可达** |
| objects.githubusercontent.com | 185.199.109.133 | 10.8 | 49.8 | **状态反转：昨天不可达** |
| gh-proxy.com | 172.64.145.202 | 76.8 | 13.1 | 建连很快，**吞吐已崩** |
| **huggingface.co** | 128.121.146.228 | 2009.1 | **超时** | 封锁 |
| hf-mirror.com | 104.250.143.21 | 9.0 | 162.2 | 通 |
| modelscope.cn | 39.99.133.195 | 10.6 | 45.3 | 通 |
| speed.cloudflare.com | 172.66.0.218 | 211.5 | 14.4 | 通 |
| registry.npmjs.org | 104.16.10.34 | 41.6 | 261.6 | 通（偏慢） |
| cdn.jsdelivr.net | 104.16.179.112 | 2009.5 | 184.1 | 通但慢 |
| **registry-1.docker.io** | 157.240.6.35 | 43.8 | **超时** | 封锁 |
| www.baidu.com | 183.2.172.177 | 9.4 | 25.2 | 对照组，正常 |

---

## 2. HTTP 单连接吞吐（8s 窗口 / 8MB 上限）

| 目标 | 抓取量 | 用时 | 速度 |
|------|--------|------|------|
| **清华 ubuntu 索引** | 8.0 MB | 1.29 s | **6.18 MB/s** |
| 华为云 ubuntu 索引 | 8.0 MB | 6.48 s | 1.24 MB/s |
| 阿里云 ubuntu 索引 | 8.0 MB | 6.77 s | 1.18 MB/s |
| Cloudflare 10MB | 8.0 MB | 6.96 s | 1.15 MB/s |
| codeload ComfyUI tarball | 8.0 MB | 5.55 s | 1.44 MB/s（**突发**，见下） |
| gh-proxy ComfyUI tarball | 0.44 MB | 8.98 s | **0.05 MB/s** |
| 中科大 ubuntu 索引 | 0 | 0.1 s | `HTTP 403`（该站禁目录列表） |
| modelscope.cn 首页 | ~0（HTML） | 0.48 s | 不适用（页面小） |

> **⚠ 突发 ≠ 持续**：codeload tarball 前 8 秒有 1.44 MB/s，但把 12.43 MB 整包下完用了 **75.86 s →
> 全程 0.16 MB/s**（GB 级大件不要按突发值估算）。

---

## 3. pip 实测（单包 29.6 MB，`polars==1.0.0`，`--no-deps --no-cache-dir`）

| 源 | RC | 体积 | 用时 | 速度 |
|----|----|------|------|------|
| **清华** | 0 | 29.6 MB | 20.54 s | **1.44 MB/s** |
| 中科大 | 0 | 29.6 MB | 37.65 s | 0.79 MB/s |
| 阿里云 | 0 | 29.6 MB | 73.02 s | 0.41 MB/s |
| 官方 PyPI | 中断 | ~? | > 360 s | **不可用** |

单包速度排序：清华 ≈ 3.5 × 阿里，但**清华装不全我们的 pin 清单**（见 §5）。

---

## 4. GitHub 拉代码：三种方式对比（75 秒上限）

| 方式 | 结果 |
|------|------|
| `git clone --depth 1 https://gh-proxy.com/https://github.com/comfyanonymous/ComfyUI.git` | **75 s 超时，只 5.56 MB（0.07 MB/s）** |
| `git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git` | **75 s 超时，只 1.05 MB（0.01 MB/s）** |
| **`codeload.github.com/.../tar.gz`** 整包下载 | **12.43 MB / 75.86 s（0.16 MB/s），`tar xzf` 解包 0.33 s，RC=0** |

对比昨天（2026-12-01）：gh-proxy clone **19.6 MB/s** → 今天 **0.07 MB/s**，**降了约 280 倍**。
结论：**今天拉 ComfyUI 源码要用 codeload tarball，不要用 gh-proxy clone**；
`scripts/` 里的源码同步命令若仍写 gh-proxy，需要按日期核对（见 §6 建议）。

---

## 5. 真实依赖批次的可用性（比速度更要紧）

用 `plans/to-download.txt` 里 8 个大包（frontend / templates 系列 / embedded-docs / kitchen，
共约 238 MB）做 `pip download`：

| 源 | 结果 |
|----|------|
| **清华** | **RC=1**：`No matching distribution found for comfyui-workflow-templates-media-assets-02==0.1.36`（23 s 白跑） |
| **阿里云** | 见下节「补测」 |

> 这是**硬约束**：换源回退到清华时，只要清单里有这个包，整批必然失败。
> 所以 `install_online.sh` 的镜像顺序**保持阿里云第一**（唯一 29 条 pin 全覆盖），
> 清华/中科大只在阿里整批失败时作应急，并预期到它们可能因缺包而失败。

补测（阿里云，同一批 8 包）：

逐包计时（阿里云，同一批 8 个 pin；大包先后顺序实测）：

| 包 | 体积 | 用时 | 速度 |
|----|------|------|------|
| comfyui-frontend-package 1.59.15 | 29.06 MB | 135.45 s | **0.21 MB/s** |
| comfyui-workflow-templates-json 0.1.148 | 4.80 MB | 24.11 s | 0.20 MB/s |
| comfyui-workflow-templates-core 0.3.413 | 0.09 MB | 0.93 s | — |
| comfyui-workflow-templates 0.11.123 | 0.01 MB | 1.28 s | — |
| media-assets-02 / media-assets-03 / embedded-docs / kitchen | 大包 | — | **整批跑 12 分钟未完成，已中断** |

结论：**阿里云今天稳定在 0.2 MB/s 量级**（早间那次 2.0 MB/s 是时段差异）。
238 MB 按 0.2 MB/s 推算需要 **~20 分钟**，所以在低谷时段要**换源**而不是等：
清华单包 1.44 MB/s，整批快约 5 倍（代价是缺 `media-assets-02`，只能按单包/小批用）。
`install_online.sh` 的 阿里 → 清华 → 中科大 回退就是为了这个。

---

## 6. 与 2026-12-01 的逐项对比

| 项目 | 2026-12-01 | 2026-12-02 | 变化 |
|------|-----------|-----------|------|
| gh-proxy clone | 19.6 MB/s | 0.07 MB/s | ⬇ 崩了 |
| GitHub 直连 clone | 0.017 MB/s | 0.01 MB/s | ≈ 一直废 |
| codeload tarball | 0.03 MB/s | 0.16 MB/s（突发 1.44） | ⬆ 可用 |
| Cloudflare | 1.83 MB/s | 1.15 MB/s | ⬇ |
| 清华 pip（31 MB） | 1.2 MB/s | 1.44 MB/s | ≈ 最好 |
| 阿里 pip（31 MB） | 0.37 MB/s | 0.41 MB/s | ≈ 稳定偏慢 |
| 阿里 8 包 238 MB（install_online 实测） | — | 116 s（2.0 MB/s，12-02 早间） | 时段差异大 |
| raw.githubusercontent | 不可达 | 可建连 49 ms | ⬆ |
| github.com:443 | 60 ms 可连 | 超时 | ⬇ |
| huggingface.co | 不可达 | 不可达 | — |
| registry-1.docker.io | 不可达 | 不可达 | — |

**要点**：网络状况**按天/按时段波动很大**，昨天的结论（gh-proxy 是银弹、阿里 2.0 MB/s）
今天都不成立。所以脚本必须**多源回退 + 可观测**，文档不能写死单一"最优源"。

---

## 7. 对现行流程的建议

| # | 建议 | 状态 |
|---|------|------|
| 1 | `install_online.sh` 镜像顺序保持 **阿里云 → 清华 → 中科大**（阿里是唯一全量源） | 已如此实现 |
| 2 | 文档把「gh-proxy 19.6 MB/s」标注为** 12-01 快照值**，并给出 tarball 备选通路 | 见本次更新 |
| 3 | 拉源码优先用 `codeload` tarball（12.4 MB / 76 s），gh-proxy clone 仅在其可用时使用 | 待写入 playbook |
| 4 | 官方 PyPI 不要作为任何脚本的默认源 | 已如此（脚本默认阿里） |
| 5 | 大件（模型权重）继续走 OpenI 仓库 / ModelScope，别指望公网镜像 | 不变 |
| 6 | 装依赖前先 `install_online.sh check`，已对齐就不碰网络 | 已实现（`cloud_up.sh` 自动调用） |

---

## 8. 复现方法

```bash
# 容器内（仓库根目录）
python3 scripts/net_speedtest.py                 # DNS/TCP + HTTP 吞吐 + pip 单包
python3 scripts/net_speedtest.py --no-pip        # 跳过 pip（更快）
python3 scripts/net_speedtest.py --json /tmp/net.json
```

单次全套约 4–8 分钟（含 4 次 pip 单包下载）；`--no-pip` 约 1.5 分钟。
