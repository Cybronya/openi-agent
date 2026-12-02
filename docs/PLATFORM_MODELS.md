# 用平台上的大模型（挂载 vs 下载）

> 目标：把 `https://openi.pcl.ac.cn/models/detail/FoundationModel/minimax-h3-toolkit` 这类
> 平台模型引入到 C500 容器里，最好不用重新建任务。

## 0. 结论先说

**最简办法就是建任务时勾选「模型」——平台会只读挂载，根本不用下载。**

当前容器 952913 里就有：

```
LOCAL_PRETRAIN_MODEL_PATH=/tmp/pretrainmodel
/tmp/pretrainmodel/minimax-h3-toolkit/      160 GB，只读 JuiceFS 挂载
├── diffusion_models/   4 个 safetensors（19.5~31.7 GB）
├── loras/              7 个（300 MB~1.8 GB）
├── text_encoders/      2 个 qwen3vl_32b（14.6 / 25.3 GB）
├── vae/                3 个（577 MB~4.9 GB）
├── README.md · openi_resource.version · .gitattributes
```

平台**不会**把这 160 GB 放进 `/tmp/code`（配额 50 GB），它是独立的只读挂载点，
所以「挂载」是唯一现实做法；「下载到容器」既慢又装不下。

## 1. 怎么挂进来（创建任务时）

1. `计算任务 → 创建计算任务`（或对已有任务点「再次调试」前先改配置）
2. 表单里 **模型** 那一行 →「选择模型」→ 切换 tab（我协作的 / 公开的）→ 勾选 `minimax-h3-toolkit` → 确定
   - 勾选必须点 el-tree 的 checkbox（`.el-checkbox__inner`），只点节点不生效
3. 提交后容器里就有 `/tmp/pretrainmodel/minimax-h3-toolkit/`
4. 目录名 = 模型名；多个模型会有多个子目录

> 已在运行的任务改不了模型列表：要么重建任务（重新勾选），要么用下面的下载方案另想办法。

## 2. 挂载之后：软链进 ComfyUI（不复制）

ComfyUI 只认 `comfyui/models/<类型>/`，所以用软链把挂载的权重接进去：

```bash
cd /tmp/code/C500-Comfyui-Package
python3 scripts/link_models.py --dry-run     # 先看计划
python3 scripts/link_models.py               # 建软链（16 个 / 159.4 GB，秒级）
python3 scripts/link_models.py --unlink      # 撤销
```

它会按 `diffusion_models / unet / loras / text_encoders / clip / vae / checkpoints …` 归位。
容器换实例后软链若丢失，重跑一次即可（权重在挂载点上，不会重新下载）。

**验证（2026-12-02，ComfyUI 0.47.0）**：

```
GET /models/diffusion_models → 4 项  minimax_h3_{fl2va,ref2va}_{,pruned_}int8_convrot.safetensors
GET /models/vae              → 3 项  minimax_h3_{audio_vae_fp32,video_vae_fp16,video_vae_int8_convrot}
GET /models/loras            → 7 项  minimax_h3_*turbo/pdd_acc*
GET /models/text_encoders    → 2 项  qwen3vl_32b_minimax_h3_{int8_convrot,nvfp4_awq}
```

刷新 ComfyUI 页面后，`Load Diffusion Model` / `LoraLoader` / `VAELoader` / `CLIPLoader`
的下拉里就能选到这些文件。

## 3. 平台能不能直接下载？（实测，答案是「不能脚本化」）

| 探测 | 结果 |
|------|------|
| 容器 → `https://openi.pcl.ac.cn` | ❌ `SSL: TLSV1_ALERT_INTERNAL_ERROR`（git/urllib 都一样） |
| 容器 → `http://openi.pcl.ac.cn` | ✅ 可连（401 = 需要登录，不是网络问题） |
| 容器 → `http://openi.pcl.ac.cn/api/v1/aimodel/files?aimodel_id=…` | ✅ **200，匿名可读**（能列出目录 / 文件名 / 大小） |
| 模型文件真实地址 | OBS：`https://obs.cn-south-222.ai.pcl.cn/<bucket>/<uuid>/<path>?…&Expires=…&Signature=…` |
| 容器 → OBS 域名 443 | ✅ TCP 可达（真下起来要看签名链接不失效） |
| 页面 HTML 里有没有签名直链 | ❌ 没有。签名 URL 是点「下载」时**服务端现签**的（有 `Expires`，约 2 小时） |

所以：**元数据可以匿名读，但文件下载链接要靠登录态现签**。
容器里没有 Cookie / Token，脚本拿不到签名 → 直接下载这条路不通（就算通了，160 GB 也塞不进 50 GB 配额）。
如果非要从容器拉，只能由本机浏览器先点「下载」拿到带签名的 OBS 直链，再让容器去 `urllib` 拉，
但链接会过期、且要人工点，和「建任务时勾上」比没有任何优势。

## 4. 选型建议

| 场景 | 做法 |
|------|------|
| 模型已在平台（ModelBase） | **建任务时勾选「模型」**，容器里软链使用（本文 §1–2） |
| 已经跑着的任务、临时要用别的模型 | 重建任务时多勾一个；不要指望在容器里下载 |
| 没有平台模型的通用权重（HF/ModelScope 上的） | `scripts/llm_smoke.py`（LLM）或手工从 ModelScope 拉（实测 2.2~2.6 MB/s） |
| 镜像自带的 `ModelZoo.LLM.Inference` | 只有 `config.json`（DeepSeek/GLM/Kimi/Mimo/MiniMax/Qwen），**没有权重** |
