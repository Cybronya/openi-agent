# 容器内大模型（LLM）能力

> **一句话**：C500 容器现在能直接跑文本大模型 —— 权重从 **ModelScope** 拉（集群内 HuggingFace 不可达），
> 推理用镜像自带的 `transformers 5.12.0` + `torch 2.10.0+metax3.8.1.0`，
> **不装/不升任何包**，MetaX GPU 栈原样不动。
>
> 最后验证：2026-12-02，实例 952913，脚本 `C500-Comfyui-Package/scripts/llm_smoke.py`，RC=0。

## 1. 怎么用

```bash
cd /tmp/code/C500-Comfyui-Package

python3 scripts/llm_smoke.py                                   # 默认 Qwen/Qwen2.5-0.5B-Instruct
python3 scripts/llm_smoke.py --model Qwen/Qwen2.5-7B-Instruct  # 换更大的（显存够即可）
python3 scripts/llm_smoke.py --prompt "写一个 ComfyUI 节点的大致思路" --max-new-tokens 256
python3 scripts/llm_smoke.py --no-download                     # 只用 /tmp/code/models 里已有的
```

- 权重落 `/tmp/code/models/<模型名>`，容器文件系统**跨实例保留**，重跑不重下。
- 输出：设备名 / 显存 / 参数量 / `tok/s` / 生成文本；RC=0 才算通过。
- 参数：`--local` 指定已有目录，`--no-download` 强制离线，`--max-new-tokens` 控制长度。

## 2. 实测（2026-12-02，实例 952913，MetaX C500 63.6 GB）

| 环节 | 结果 |
|------|------|
| 权重下载（ModelScope） | 953.3 MB / **435 s = 2.19 MB/s** |
| 模型加载（首次，冷） | 37.3 s |
| 模型加载（权重已在页缓存） | **2.6 s**，参数量 0.49 B |
| 生成 | 27 tokens / 1.8 s = **15.25 tok/s** |
| 设备 | `cuda:0 MetaX C500 : native`，torch `2.10.0+metax3.8.1.0` |
| 输出样例 | 「这台机器的GPU是高性能计算加速器，用于处理和执行复杂的数学运算、图像分析和数据科学任务。」 |

下载速度对比同一时段的其他通道：阿里 PyPI 0.2~2.0 MB/s、清华 PyPI 1.44 MB/s，
**ModelScope 稳定在 2.2~2.6 MB/s**，是容器里拉权重的首选。

## 3. 两个真实的坑（脚本已处理）

1. **1-D input_ids**：`apply_chat_template(..., return_dict=True)` 在部分 tokenizer 上返回 1-D ids，
   直接喂模型会让 KV cache 里的 `key_states` 变成 1-D → `IndexError: Dimension out of range ... got 2`。
   脚本强制补 batch 维 + `attention_mask`。
2. **KV cache 在 MACA torch 上不可用**：即使输入是 2-D，`DynamicCache` 的 `self.keys` 仍会被初始化成
   0 维张量，`torch.cat(dim=-2)` 抛同样的 `IndexError`。
   脚本捕获后自动用 `use_cache=False` 重跑（结果一致，速度略降）：
   ```
   [WARN] KV cache 不可用（Dimension out of range ...），改用 use_cache=False 重跑
   [OK] 生成 27 tokens / 1.8s = 15.25 tok/s
   ```

## 4. 能力边界（别误会）

| 项 | 现状 |
|----|------|
| 文本大模型推理 | ✅ 跑通（transformers 直跑） |
| OpenAI 兼容服务（vLLM / SGLang） | ❌ 未装。镜像里没有 MetaX 特供的 vllm/sglang，`pip` 装官方版会拖 CUDA 版 torch → 破坏 GPU 栈，按规矩不动 |
| 镜像自带的 `ModelZoo.LLM.Inference` | 只有 `config.json`（DeepSeek / GLM / Kimi / Mimo / MiniMax / Qwen），**没有权重**，需要自己拉 |
| 更大模型 | 同一个脚本可用，成本全在下载：Qwen2.5-7B ≈ 15 GB ≈ 2 小时（2.2 MB/s）；`/tmp/code` 配额 50 GB，当前用 1.4 GB |
| 图像/视频大模型 | 走 ComfyUI：`bash scripts/cloud_up.sh` → `/proxy/8199/`（模型权重仍需自行准备到 `comfyui/models/`） |

## 5. 与在线安装口径的关系

LLM 依赖用的是**镜像自带**的 `transformers / torch / modelscope`，没有新增 pin，
所以 `bash scripts/install_online.sh check` 仍是 29/29 对齐，`cloud_up.sh` 不受影响。
如果将来要固定版本，按项目规矩加到 `plans/to-download.txt` 并 `install_online.sh` 装，
**不要单独 `pip install`**。
