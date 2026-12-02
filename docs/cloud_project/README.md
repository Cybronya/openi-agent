# C500-Comfyui-Package

本仓库用于集中管理 Linux 云 GPU（沐曦 MetaX C500）ComfyUI 部署所需的**依赖 pin 清单**与源码快照，
经 git 分发到云端，容器内用镜像源现场在线安装。

> **本目录即项目根目录**：项目记忆与工作约定见 [AGENTS.md](AGENTS.md)，
> 上层目录（Git Bash 宿主环境）不参与项目管理，请勿在外层做任何修改。

## 用途

- 记录云端需要哪些 Python 依赖、钉死在哪个版本（`plans/`）
- 用脚本在云端镜像源现场安装，保证可追溯、可复现
- 存放 ComfyUI 源码快照，云端 clone 即可拿到代码

## 目录约定

| 路径 | 说明 |
| --- | --- |
| `comfyui/` | **不进 git**：容器内 `scripts/fetch_comfyui.sh` 浅拉取（2026-12-03 起） |
| `plans/` | 依赖 pin 清单与环境档案（`to-download.txt` 是版本唯一权威） |
| `scripts/` | 在线安装 / 校验 / 测速脚本 |
| `logs/` | 安装过程的日志输出 |

## 管理规则

1. 依赖只登记 pin，**不把 wheel 放进仓库**；新增依赖在 `plans/to-download.txt` 加一行并在此登记。
2. 安装动作一律通过 `scripts/` 下的脚本执行，避免手工零散操作。
3. 安装完成后将日志归档到 `logs/`，文件名带日期，例如 `install-2026-12-02.log`。
4. 云端装依赖用 `scripts/install_online.sh`（默认阿里云，失败自动 清华 → 中科大）。

## 已登记的依赖批次

| 批次 | 清单 | 内容 |
| --- | --- | --- |
| 1 ComfyUI | `plans/to-download.txt` | 29 条 pin（ComfyUI v0.47.0 对应版本） |
| 2 视觉/评测栈 | `plans/to-download-batch2.txt` | 31 包（根需求见 `plans/install-reqs-batch2.txt`） |

第二批关键钉定：opencv 4.11.0.86（5.x 需 numpy>=2）、mediapipe 1.0.1（0.10.x 需 protobuf<5 与云端 7.35.1 冲突）、contourpy 1.3.3、tifffile 2025.5.10 —— 全部为保云端 numpy 1.26.4 不被升级。

## ComfyUI 源码快照（comfyui/）

- 版本: **v0.47.0**，upstream commit `2d06125c9fa2706ce468ec85c30485fec8b9a691`（2026-12-01）
- 来源: 浅克隆 `--depth 1` 后移除内嵌 `.git`（集群内 GitHub 直连被封，源码建议用 codeload tarball）
- 用途: 云端克隆本仓库即同时获得 ComfyUI 代码与依赖 pin 清单；
  装依赖跑 `bash scripts/install_online.sh`，装完进入 `comfyui/` 用 `python main.py` 启动
