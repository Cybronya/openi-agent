# 云端容器全网测速与 GitHub 加速报告（2026-12-01）

> **2026-12-02 全量复测见 `docs/CLOUD_NETWORK_2026-12-02.md`**。本文关于 GitHub / gh-proxy 的结论已被推翻：
> gh-proxy clone 从 19.6 MB/s 掉到 0.07 MB/s，今天拉源码要用 codeload tarball；pip 源可用性以新报告为准
> （清华虽快但缺 `comfyui-workflow-templates-media-assets-02`，默认源仍需留在阿里云）。

测试环境：任务 **951567** 容器（`C2Net / METAX-GPGPU C500`，启智混合智算集群，镜像
`C500-py3.12-torch2.10-git-unzip-proxy-comfyui`），Ubuntu 22.04，K8s Pod，root。
入口：内置浏览器 → OpenI →「调试」→ JupyterLab → kernel（脚本落到 `/tmp/code`）。
镜像里**没有 curl / wget**，全部用 Python `urllib` / `subprocess` 计时。

## 一句话结论

**不是全局限速。** 国内链路和"部分国际线路"都正常（openi 内网 36 ms，清华 pip
1.2 MB/s，Cloudflare 测速 1.83 MB/s ≈ 14.6 Mbps），但 **GitHub 全家族被针对性限速/封锁**
（`github.com` 内容域 0.02–0.03 MB/s，`raw.githubusercontent.com` / `objects.githubusercontent.com`
直接不可达），PyPI 官方源同样残废。
**解决方案不是装代理客户端，而是给 git 加一个国内可达的前缀镜像**：`gh-proxy.com` 实测
`git clone` **60.89 MB / 3.1 s ≈ 19.6 MB/s**，直连 90 秒只拉到 1.56 MB（≈0.017 MB/s）。

## 1. DNS / TCP 建连（毫秒）

| 域名 | DNS | TCP 443 | 判断 |
|------|-----|---------|------|
| openi.pcl.ac.cn（平台） | 1.8 | **36.1** | 内网级，极快 |
| github.com → 20.247.166.64 | 12.3 | 60.1 | 建连快，**吞吐极差** |
| codeload.github.com | 9.7 | 71.6 | 同上 |
| **raw.githubusercontent.com** | 9.5 | **不可达** | 被封锁 |
| **objects.githubusercontent.com** | 10.3 | **不可达** | 被封锁 |
| pypi.org | 13.4 | 246.7 | 可连、吞吐差 |
| files.pythonhosted.org | 12.5 | 200.2 | 同上 |
| **huggingface.co** | 2012.6 | **不可达** | DNS 卡 2 s + 封锁 |
| cdn.jsdelivr.net | 10.6 | 2224.9 | 基本不可用 |
| speed.cloudflare.com | 73.4 | 1180.3 | 建连慢但**吞吐好** |
| mirrors.aliyun.com | 9.1 | 20.3 | 好 |
| mirrors.tuna / ustc / huaweicloud / tencent / gitee | 10–2013 | 2050–2107 | **统一 2.0 s 延迟**，见下 |
| ghfast.top / gh.llkk.cc | 9.6 / 2015 | **不可达** | 这两个加速站被墙 |
| **gh-proxy.com** | 2013.4 | 97.8 | 可用 |
| ghproxy.net | 12.5 | 2240.1 | 可连、不可用 |
| gitclone.com | 2009.4 | 93.8 | 可连，但 clone 无数据 |
| modelscope.cn | 2012.9 | 98.3 | 可用 |
| registry-1.docker.io | 12.3 | **不可达** | Docker Hub 被封锁 |

> ⚠️ **大量"2008–2015 ms"是假延迟**：容器 DNS 先试 IPv6（AAAA），这条路径没有路由，
> 等 2 秒才回落到 IPv4。凡是走这条路的主机，首包都会慢 2 秒。不是带宽问题。

### 出站端口 / 任意 IP 可达性

| 目标 | 结果 |
|------|------|
| 8.8.8.8:53 (TCP) | ✅ 468.9 ms |
| 8.8.8.8:443 | ❌ 不可达 |
| 1.1.1.1:53 | ❌ 不可达 |
| 140.82.113.3:443（GitHub IP 直连） | ✅ 234.3 ms |
| 140.82.113.3:22（GitHub SSH IP 直连） | ✅ 229.7 ms |

→ 出站对**任意 IP:任意端口（443/22/53）基本放行**，只按域名/SNI 做选择性限速与封锁。
（所以"装代理客户端"技术上可行，但见第 4 节，没必要也不推荐。）

## 2. 吞吐实测（单连接，8 MB 上限 / 8 s 窗口）

| 目标 | 数据 | 速度 |
|------|------|------|
| **GitHub tarball**（codeload, ComfyUI） | 0.25 MB / 9.0 s | **0.03 MB/s** |
| **GitHub Release**（ripgrep 2 MB） | 读超时 | **0** |
| raw.githubusercontent.com | Network unreachable | **0** |
| npm registry | 1.0 MB / 8.7 s | 0.12 MB/s |
| PyPI 官方（numpy 源码包） | 0.38 MB / 9.9 s | 0.04 MB/s |
| jsDelivr | 0.25 MB / 11.5 s | 0.02 MB/s |
| **Cloudflare speedtest（10 MB）** | **8.0 MB / 4.4 s** | **1.83 MB/s ≈ 14.6 Mbps** |
| hf-mirror | — | 0.04 MB/s |
| USTC / 华为云 / 腾讯云 镜像（anaconda） | 0.01–0.5 MB / 8 s | 0.0–0.06 MB/s（2 s 假延迟拖累） |
| gitee 归档 | 0.62 MB / 8.8 s | 0.07 MB/s |

### pip 真实安装速度（`pip download polars==1.0.0`，31 MB）

| 源 | 耗时 | 速度 |
|----|------|------|
| **清华** `-i https://pypi.tuna.tsinghua.edu.cn/simple` | 28.2 s | **1.2 MB/s** |
| 阿里云 `-i https://mirrors.aliyun.com/pypi/simple --trusted-host …` | 81.6 s | 0.37 MB/s |
| **容器默认配置（不带 `-i`）** | 0.4 s 报错 | ❌ 装不上 |

> 默认 pip 配置依旧坏的（今天复测确认）：`pip config list` 里
> `install.trusted-host='mirrors.aliyun.com'` **值里带字面引号**，主机名匹配不上，
> http 源被整体忽略 → 连 `six` 都 `No matching distribution found`。
> 修法：`pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple`。

## 3. GitHub clone 对比（决定性数据）

| 方式 | 结果 |
|------|------|
| `git clone --depth 1 https://github.com/comfyanonymous/ComfyUI` | **90 s 超时，只下 1.56 MB**（≈0.017 MB/s） |
| `git clone --depth 1 https://gh-proxy.com/https://github.com/…` | ✅ **60.89 MB / 3.1 s ≈ 19.6 MB/s**，仓库完好（`3b9177116cf5… background_removal: …`，本地 64 M） |
| `git clone https://gitclone.com/github.com/…` | 90 s 超时，0 MB |
| `git clone https://github.moeyy.xyz/https://github.com/…` | 60 s 超时，0 MB |
| `git clone https://kkgithub.com/…` | 60 s 超时，0 MB |
| `hub.gitmirror.com` / `cf.ghproxy.cc` | DNS 解析失败 |
| `ghfast.top` / `gh.llkk.cc` | TCP 443 不可达（站被墙） |
| `ghproxy.net` | 可连，下载超时 |

gh-proxy 的 **raw 文件可用**（走 `https://gh-proxy.com/https://raw.githubusercontent.com/…`，
200 正常返回），但 **Release 大文件慢**（2 MB / 19.7 s ≈ 0.1 MB/s），大件仍建议走别的通道。

## 4. 要不要装代理？

| 方案 | 结论 |
|------|------|
| **A. 前缀镜像（推荐）** | 什么都不用装。`git config --global url."https://gh-proxy.com/https://github.com/".insteadOf "https://github.com/"`，之后照常 `git clone` 即可。实测 1000 倍提升 |
| B. 国内镜像仓库 | 大仓库/权重仍走 OpenI 内部仓库、ModelScope、hf-mirror；Release 大文件走 OpenI 数据集 |
| C. 装 clash/v2ray 类客户端 | 出站 443/22 全放行，技术上可行；但需付费节点，且平台有《禁止任何形式的穿透行为声明》→ **不推荐**，收益不如 A |
| D. SSH 进容器自建隧道 | 入站无端口、平台禁止穿透 → 不可行（见 `docs/JUPYTER_API.md`） |

> 注意：`insteadOf` 只作用于 HTTPS 形式的 github.com URL；`git push` 到 OpenI 不受影响。

## 5. 实战：gh-proxy 同步 ComfyUI 上游（2026-12-01）

用镜像站把云端 ComfyUI 快照从 **0.42.0 更新到 0.47.0**（upstream commit
`3b9177116cf537d4b31b5d09662743767dc60fa6`，2026-11-30 22:23:26 -0800）：

```bash
# 容器内：镜像站浅克隆（约 64MB / 60s）
git clone --depth 1 https://gh-proxy.com/https://github.com/comfyanonymous/ComfyUI.git /tmp/ComfyUI.new

# 只导工作树、不带内嵌 .git（符合项目「快照已去 .git」约定）
git -C /tmp/ComfyUI.new archive HEAD | tar -x -C /tmp/code/C500-Comfyui-Package/comfyui
```

| 步骤 | 结果 |
|------|------|
| `comfyui_version.py` | `0.42.0` → **`0.47.0`** |
| `diff -rq --exclude=.git` 新树 vs 克隆 | 零差异 |
| `python3 main.py --help` | EXIT=0 |
| torch / numpy | `2.10.0+metax3.8.1.0` / `1.26.4` **未被改动** |

> 换装后 `git status --short comfyui` 显示 254 条变更（修改+新增）——这是**云端工作副本**的状态，
> 不会自动回传 OpenI 仓库；仓库侧 `C500-Comfyui-Package/comfyui/` 仍是 0.42.0。

### 同步后的依赖缺口（与 0.47.0 `requirements.txt` 逐条比对）

| 包 | 0.47.0 要求 | 云端实装 | 仓库 `packages/` |
|----|------------|---------|---------------|
| comfyui-frontend-package | 1.59.15 | 1.53.6 | 1.57.1 |
| comfyui-workflow-templates | 0.11.123 | 0.11.70 | 0.11.96 |
| comfyui-embedded-docs | 0.5.18 | 0.5.12 | 0.5.14 |
| comfy-aimdo | 0.6.0 | 0.5.5 | 0.6.0 ✅ |
| comfy-kitchen | 0.2.42 | 0.2.35 | 0.2.40 |

`comfy-kitchen` 缺 9 个新符号（`window_attention`、`int8_decode`、`gated_delta_*`、
`flash_attention_decode_gqa` 等），0.47.0 源码已直接引用 → 需补 wheel（仓库规矩：
版本钉在 `plans/to-download.txt`，安装只走 `scripts/install_offline.sh`，不原地 pip 装）。

## 6. 对项目的直接影响

1. **拉 GitHub 仓库一律加 `gh-proxy.com` 前缀**，不要再直连；直连等于 90 秒 1.5 MB。
2. **pip 联网装包显式 `-i` 清华源**（默认配置坏的，见第 2 节）。
3. 容器 DNS 的 2 秒 AAAA 回落是常态，脚本里别把首个请求的延迟当带宽指标。
4. 大文件（wheel 仓库、模型权重、Release）继续走 OpenI 仓库 / 数据集 / ModelScope，
   网络镜像不解决大件。

## 7. 阿里源 vs 离线 wheel：安装耗时实测（2026-12-02，容器 951877）

场景：ComfyUI 0.47.0 的 8 个专属依赖（frontend、templates 系列、embedded-docs、kitchen，
共 238MB），镜像站走 `https://mirrors.aliyun.com/pypi/simple/`。

| 测法 | 结果 |
| --- | --- |
| `pip download --no-deps`（纯下载） | 238 MB / **118 s** ≈ 2.0 MB/s |
| `pip install --force-reinstall --no-cache-dir`（下载+解压安装） | RC=0 / **116 s** ≈ 2.0 MB/s |
| `bash scripts/install_online.sh`（已满足时） | **1 s** 返回，全部 `already satisfied` |

结论：
- 耗时几乎全在下载，解压安装可忽略（下载 118s vs 安装 116s）。
- 阿里源对大 wheel 偶发断流（日志出现 `Connection interrupted ... Attempting to resume`），
  pip 会自动续传，脚本加 `--timeout 60 --retries 5` 即可。
- **`pip install --dry-run --ignore-installed` 不能用来估体量**：阿里源无 PEP 658 元数据，
  dry-run 会整包下载（实测把 ~2GB 的 torch 也拉起来，只能强杀）。
- 与离线对比：离线只需容器内解压 `packages/` 的 9 个 wheel（不占带宽），
  在线版省掉“把 wheel 推进仓库”的 250MB push；两者装的是同一份 pin 清单。

**结论（2026-12-02 定型）**：默认改走**在线安装**（`scripts/install_online.sh`），离线 wheel 降为兜底。
理由：离线链路长（本机交叉下载 → push 250MB → 云端 clone → 解压装），每步都可能卡住且难排查；
而在线 2 分钟就能装完，平台近期链路已明显好转。保留离线的场景只有两个：云端网络不可用、
或需要完全复现某次安装。
