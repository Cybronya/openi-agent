# AGENTS.md — C500-Comfyui-Package 项目记忆（存档副本）

> 现行版本在上层 `../../../C500-Comfyui-Package/AGENTS.md`；本副本同步为在线安装口径。

## 项目定位

集中管理 Linux 云 GPU（沐曦 MetaX C500）环境的依赖版本、云端安装与追溯。
当前主线任务：为云端 ComfyUI 补齐 / 升级 pip 依赖。

**安装方式：只有在线一种**（`scripts/install_online.sh`，镜像源现场 pip）。
仓库不存 wheel，没有离线安装脚本（2026-12-02 删除）。

## 目录约定

| 路径 | 说明 |
| --- | --- |
| `comfyui/` | **不进 git**：容器内 `scripts/fetch_comfyui.sh` 浅拉取（2026-12-03 起） |
| `scripts/` | `install_online.sh` / `cloud_up.sh` / `verify_comfy.py` / `net_speedtest.py` |
| `plans/` | 依赖 pin 清单、探测报告（`cloud-env.md` 是环境事实唯一权威） |
| `logs/` | 操作日志，文件名带日期 |

## 硬性规则（务必遵守）

1. **严禁从 PyPI 下载/安装 `torch`、`torchvision`、`numpy`、`scipy`、`pillow`**：
   云端 torch 2.10.0+metax3.8.1.0 来自沐曦 MACA 适配仓库，混入 CUDA 版会破坏 GPU 加速栈；
   权威清单见 `plans/cloud-full-freeze.txt`，安装脚本一律 `--no-deps`。
2. **版本钉死以 `plans/to-download.txt` 为准**；云端环境变化先更新 `plans/cloud-env.md`。
3. **安装动作只通过 `scripts/` 下的脚本执行**，日志归档到 `logs/`。
4. 依赖包不进仓库，只用 pin 描述。
5. 新增依赖时在 `README.md` 登记名称、版本与用途。

## 版本钉定决策（依据云端已装版本）

| 包 | 钉定 | 原因 |
| --- | --- | --- |
| numpy 系关联 | 兼容 numpy 1.26.4 | 云端 numpy=1.26.4，不能被 numpy>=2 的包连带升级 |
| pydantic 系（pydantic-settings） | ~=2.0 | 与云端 pydantic 2.13.4 同代兼容 |
| transformers 系 | 已装 5.12.0 | 不动 |
| torch 系（torchsde/kornia/spandrel） | 最新版即可 | 纯 Python 包，对 torch 2.x 均兼容 |

## 对外分发（OpenI 镜像仓库）

- 仓库: https://openi.pcl.ac.cn/cybronya/C500-Comfyui-Package （公开，云端克隆无需鉴权）
- 云端获取与安装（容器内 https 握手失败，必须 http）:
  ```bash
  git clone http://openi.pcl.ac.cn/cybronya/C500-Comfyui-Package.git
  cd C500-Comfyui-Package
  bash scripts/install_online.sh        # core
  bash scripts/install_online.sh all    # 再加批次2
  ```
- 注意: `.gitattributes` 保证 `.sh` 为 LF 行尾。

## 历史背景

- 2026-10-26: 远程仓库由 c500-linux-deps 迁移至 C500-Comfyui-Package，git 历史重建为 orphan 链。
- 2026-12-01: ComfyUI 快照 v0.42.0 → v0.47.0；依赖升级 8 包，pin 更新到 29 条
  （**comfy-kitchen 0.2.42 是 0.47.0 启动必需**）。
- 2026-12-02: 安装收敛为仅在线，删除 `packages/` 与离线脚本。
- 环境事实（硬件、Python/PyTorch 版本、已装包）详见 `plans/cloud-env.md`。
