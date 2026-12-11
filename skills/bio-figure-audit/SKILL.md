---
name: bio-figure-audit
description: >-
  生物医学论文图表投稿前深度自查与数字图像取证：对 Western blot、病理切片（H&E/Masson/IHC）、
  免疫荧光（EdU/DAPI/IF）、划痕实验（Wound Healing）与统计柱状图执行本地像素级取证
  （SIFT+RANSAC 多角度与局部重叠检测、WB 内参跨图查重/拼接缝/过曝/光密度定量核对、
  划痕黑线间距测算、柱状图刻度与显著性核对）及图文/跨图一致性审查，生成红青叠加与差值铁证图，
  并按 P0/P1/P2 分级输出整改清单。Use when asked to 自查论文图/检查生物医学论文图是否有造假嫌疑/
  排查图像重复重叠/查 WB 条带和柱状图是否一致/审查论文 Figure 和 SI 图文逻辑/scientific image integrity audit.
  不适用于联网比对全网已发表文献库（那类需使用 Imagetwin/Proofig/FigCheck）。
metadata:
  version: "0.1"
---

# 生物医学论文图投稿前自查与数字取证（bio-figure-audit）

将「本地像素级图像取证」与「图文/统计/跨图审稿级核查」结合，专门帮作者在投稿前揪出期刊审查软件（ImageTwin / Proofig / FigCheck）及审稿人/PubPeer 高频抓包的问题：跨组重图与局部视野重叠、WB 内参复用或代表图与定量背离、明场 IHC 误标为荧光强度、正文与显著性星号矛盾、单位/分子量跨图打架等。全程在本地运行，**不上传未发表手稿到任何外部服务器**。

---

## 核心纪律（防止漏报与误报）

1. **算法筛查 + 视觉读图双保险，严禁单靠数值下结论。**
   - **WB 防误报**：WB 都是白底上的黑横条，两条独立膜的 NCC 也常达 `0.85–0.94`。必须结合 `wb_forensics.png` 与 `wb_suspect_pairs.png` 的红青叠加图、差值图和放大轮廓肉眼确认，切忌把形态不同的独立条带误判为复制粘贴。
   - **荧光图防误报**：黑底孤立亮点的滑动小块 NCC 容易虚高，以 SIFT+RANSAC 几何一致内点数 + 放大图复核为准。
   - **低对比度划痕图防漏报**：明场灰白划痕图直接跑 SIFT 常提取不到足够特征点，**必须**启用 `--wound-mode`（自动去黑线 + CLAHE 对比度增强 + 2× 上采样），否则极易漏掉同视野重复图。
2. **像素取证只是第一步，必须做五维全链路审查。**
   即使图像零重复，代表图与柱状图反向、明场 IHC 标成 `Average Fluorescence Intensity`、正文称“无显著毒性”而图上标了 `**`、Y 轴写 `(%)` 刻度却是 `0.0–1.5`，都是审稿人一秒毙命的硬伤。逐项对照 [references/checklist.md](references/checklist.md)。
3. **凡是实锤图像重复/局部重叠，必须交付四联取证图。**
   包含两张原图（红框标出共享区域）、对齐红青叠加图（重合区呈纯灰白色）与绝对差值热图，让作者一眼定位具体是哪两个 panel 出错。
4. **多图提交时必须做跨图联查。**
   把正文 Figure 与 SI 的所有 WB 放进同一份 `wb_spec.json` 跨图查内参/条带复用，并跨图核对图号、分子量、SD/SEM 口径与缺失浓度。

---

## 标准五步流程

### 0. 环境准备与依赖安装

`scripts/audit_figures.py` 全部 5 个子命令（`grid`、`panel-overlap`、`wb-audit`、`wound-gap`、`bar-check`）均纯本地 Python 运行，**无需额外系统级二进制工具**，仅依赖 `Python ≥ 3.9` 及 `requirements.txt` 中的 5 个科学计算包（`opencv-python-headless`、`numpy`、`scipy`、`scikit-image`、`matplotlib`）。

#### 首次安装依赖（三选一，若本机已有含上述包的环境可跳过）

```bash
# 方式 1：推荐用独立虚拟环境 + pip（无头服务器优先装 opencv-python-headless，避免缺 libGL.so.1）
python3 -m venv ~/.venvs/bio-figure-audit
~/.venvs/bio-figure-audit/bin/pip install -r ~/.dsh/skills/bio-figure-audit/requirements.txt

# 方式 2：使用 uv（最快）
uv venv ~/.venvs/bio-figure-audit
uv pip install --python ~/.venvs/bio-figure-audit/bin/python -r ~/.dsh/skills/bio-figure-audit/requirements.txt

# 方式 3：使用 conda
conda create -n bio-figure-audit python=3.10 -y
conda run -n bio-figure-audit pip install -r ~/.dsh/skills/bio-figure-audit/requirements.txt
```

安装完成后运行自测验证全部 5 个子命令可用：

```bash
bash ~/.dsh/skills/bio-figure-audit/scripts/selftest.sh
```

#### 运行时自动定位解释器

`selftest.sh --which-python` 会按顺序自动探测 `BIO_AUDIT_PYTHON` → `~/.venvs/bio-figure-audit` → 当前 `python3` → `conda` 各环境，返回第一个依赖齐全的 Python 路径：

```bash
export PATH="$HOME/miniconda3/bin:$PATH"
AUDIT_PY=$(bash ~/.dsh/skills/bio-figure-audit/scripts/selftest.sh --which-python)
SCRIPT=~/.dsh/skills/bio-figure-audit/scripts/audit_figures.py
```

- 如需强制指定解释器，先设置 `export BIO_AUDIT_PYTHON=/path/to/python`。
- 若遇到 `ImportError: libGL.so.1`，卸载 `opencv-python` 并安装 `opencv-python-headless` 即可。

### 1. 打网格定位坐标（复合图必做）

对每张待查复合图先生成带 50 px 坐标网格的参考图，用读图工具打开确认各子图像素边界（`[x1, y1, x2, y2]`），避免切偏或漏切：

```bash
"$AUDIT_PY" "$SCRIPT" grid fig.png --out scratch/fig_grid.png --step 50
```

### 2. 执行像素级取证脚本

按图像包含的实验类型调用对应子命令（可一次传入单图或多张图做跨图联查）：

- **病理切片（H&E / Masson / IHC）、免疫荧光（EdU / IF）、划痕实验（Wound Healing）查重与局部重叠检测：**
  ```bash
  # spec JSON 格式见 references/checklist.md（或直接用 --images 传入已裁切的子图列表）
  "$AUDIT_PY" "$SCRIPT" panel-overlap --spec scratch/panels_spec.json --out scratch/panels_out
  # 划痕图额外加 --wound-mode（去黑线 + CLAHE + 2x 上采样）
  "$AUDIT_PY" "$SCRIPT" panel-overlap --spec scratch/wound_spec.json --wound-mode --out scratch/wound_out
  ```
- **Western Blot 深度取证（跨条带/跨图复用 + 单泳道克隆 + 拼接缝/过曝 + 扣背景光密度定量）：**
  ```bash
  "$AUDIT_PY" "$SCRIPT" wb-audit --spec scratch/wb_spec.json --out scratch/wb_out
  ```
- **划痕黑线间距与愈合率测算（核对代表图与 Healing Rate 柱状图趋势）：**
  ```bash
  "$AUDIT_PY" "$SCRIPT" wound-gap --spec scratch/wound_spec.json --out scratch/wound_gap.json
  ```
- **柱状图数值与误差棒测算（辅助核对正文/星号与显著性自洽性）：**
  ```bash
  "$AUDIT_PY" "$SCRIPT" bar-check fig.png --box x1,y1,x2,y2 --ymax 1.5 --labels "0,3.125,6.25,12.5,25,50,100,200" --n 3
  ```

### 3. 读图复核（不可省略）

脚本跑完后，**必须**用读图工具打开以下产物逐一复核：
- `wb_forensics.png` 与 `wb_suspect_pairs.png`：检查背景拉伸和 CLAHE 下是否有垂直拼接缝、涂抹块、过曝纯黑（pixel=0）或真实复用；对比光密度比值与右侧柱状图趋势。
- `evidence_*.png`（凡 SIFT 内点 ≥ 8 或滑动块高相似对自动生成）：肉眼核验重叠区血管/肺泡/细胞纹理是否逐像素一致，排除标尺或偶然空泡误报。
- `panels_zoom.png`：对全部显微子图扫一遍，检查 IF 红框放大对应关系、染色对比度、标尺与文字颜色。

### 4. 五维图文与跨图核对

结合用户提供的正文与图注，按 [references/checklist.md](references/checklist.md) 逐项核对：
- 概念与方法一致性（IHC vs IF、细胞 `pmol/mg protein` vs 组织 `pmol/g`、肺重 vs 肺体比、评分量纲合理性）；
- 正文陈述 vs 图表结果（无毒上限 vs 显著性星号、“剂量依赖” vs 实际柱高是否平坦、图注与子图顺序）；
- 统计与标注规范（Y 轴 `%` 与刻度量纲、阳性对照浓度与 `(μM)`/`(mg/kg)`、`Con` 归一化口径、SD/SEM 统一、`n` 与检验方法、多余/遗漏的 `#`/`*`、`kDa` 规范）；
- 跨图一致性（SI 图号重复、同蛋白跨图分子量一致、模板复制遗留标签）。

### 5. 分级汇报交付

按 **四个固定区块** 输出清晰可执行的审稿级报告（多图时另附汇总对比表与 P0/P1/P2 整改清单）：
- **🔴 一、高危问题（P0，必须修改）**：实锤图像重复/局部重叠（**嵌入四联取证图**）、重大方法/概念错误、正文与星号直接矛盾、图注写反或图号重复。
- **🟠 二、中危问题（P1，强烈建议修改）**：WB/划痕代表图与柱状图明显背离或反向、正文夸大（如“剂量依赖”）、缺失阳性对照浓度、统计口径不统一。
- **🟡 三、低危细节（P2，顺手优化）**：漏标单位/`n`/检验方法/标尺说明、多余或遗漏星号图例、大小写与 `kDa` 规范、分辨率与排版对齐。
- **🟢 四、已核查未发现造假/重复异常的部分**：明确列出已验证独立真实的 WB 膜、内参、切片或荧光组，并附上增强复核图路径，避免给作者制造不必要的恐慌。

---

## 自测

修改 `scripts/audit_figures.py` 后必须运行：

```bash
bash ~/.dsh/skills/bio-figure-audit/scripts/selftest.sh
```

自测全部使用**程序化合成测试图**（不含任何真实论文数据），验证 6 项核心能力：独立图报绿、全图重复（含亮度偏移+黑线）报红、局部 45% 平移重叠报红、镜像翻转重复报红、WB 内参复用与定量反向背离检出、划痕黑线间距与愈合率精准测算。任一断言失败退出码非 0。
