---
name: technical-roadmap-svg
description: 把研究方案、开题报告、基金申请书或学位论文的技术路线画成中文学术风格的可编辑 SVG 路线图（宋体、黑框黑线、统一字号、虚线分阶段、判定菱形与反馈线），自动布局、实测字宽、箭头贴边、几何与像素审计，并渲染 PNG。Use when asked to 画技术路线图/研究路线图/技术路线/研究流程框图/roadmap figure for 论文、开题、基金申请书、研究计划, or to fix 字溢出、箭头对不上、字太小太挤 in such a figure. 不适用于统计图、软件架构图、时序图。
---

# 技术路线图（中文学术风格 SVG）

输入一份 JSON 内容描述，输出可编辑的 `*.svg`、嵌入用的 `*.png`（默认 3 倍图）和查看用的 `*_preview.png`。
质量不靠肉眼，靠三层检查：字宽实测（框由文字撑出，溢出在数学上不可能）、箭头端点取自图形边界（对不上不可能）、
生成后几何审计 + 渲染后像素审计（任一项失败退出码非 0）。版式约定参考了开源 skill
[Zhangyi20020929/technical-roadmap-skill](https://github.com/Zhangyi20020929/technical-roadmap-skill)
（统一字号、每框一个文字对象、黑色框线与箭头、宋体加 Times New Roman），脚本为本 skill 自写。

## 先读约束

做错这几条就得返工。

1. **印出尺寸优先于画布。** 先确定图在文档里的印出宽度，再定画布宽和字号。有效字号(pt) = 字号px ÷ 画布宽px ×
   印出宽cm ÷ 2.54 × 72，要求 ≥ 9.5。常用组合是画布 940、字号 22，按 14.65 cm 宽印出为 9.7 pt。
   字不够大时先删字，不要缩字。换算与量法见 [references/style.md](references/style.md)。
2. **短节点。** 每框最多 4 行，写“对象加动作”或“标题加一行说明”。默认画布下 3 框一排每行至多 9 个汉字，
   2 框一排 15 个，整宽框 32 个，判定框 13 个。框里不写内部编号（A1、B0 之类）、不写条数、不写整句。
3. **图和正文对得上。** 图里的阶段名、判定语要和正文的阶段划分一致；不一致时提出改哪一边，不要各说各的。
4. **不手填坐标。** 连线全部由环节的进出关系生成，内容描述里没有坐标。要表达引擎不支持的交叉关系时，
   按同样的版式约定手写原生 SVG，再用 `roadmap.py check` 检查。
5. **必须读图。** 审计通过后用读图工具看预览图，整图看一遍，再放大看阶段交界、判定框、反馈线三处。
   模型读不了图就明说，只交付审计结论，不要声称看过。
6. **配色克制。** 黑色框线、箭头、虚线外框；填充只有阶段标签、判定框、产出框三处浅色，黑白打印也要分得清。
   不用圆角、渐变、阴影、图标。

## 流程

**0. 准备。** 弄清图给谁看、放进哪个文档、有没有参考图。印出宽度从目标文档量（docx 解包看 `w:pgMar`、`w:tblW`、
`w:tcW`，单位 twips，1440 twips = 1 英寸）；量不到就按 A4 正文 14.65 cm 并告诉用户。
结构还没定时，先用字符画和用户对齐阶段与流程，定了再出 SVG。

**1. 提炼并写内容描述。** 通读源文本，按“阶段 → 环节”提炼：每个环节一个框，判定写成一句问话，
回退写成 `fail`。把 JSON 写进工作区（例如 `<工作目录>/roadmap/spec.json`），字段见
[references/spec.md](references/spec.md)，可运行的完整例子在 `examples/`。

**2. 生成并审计。**

```bash
SKILL=~/.dsh/skills/technical-roadmap-svg
cd <工作目录>                      # 输出写在工作区，不写进 skill 目录
conda run -n document-skills python $SKILL/scripts/roadmap.py build roadmap/spec.json \
    -o roadmap/out --render 3 --preview 1.8
```

看到 `RESULT OK` 才往下走。每条 `ERROR` 都指明了环节和原因，对照
[references/troubleshooting.md](references/troubleshooting.md) 改内容描述，不要改脚本去迁就一张图。
`NOTE 自动折行` 提示某段文字被机器折行，改成手动 `lines`，否则可能把词拆开。

**3. 读图修正。** 看 `*_preview.png`：箭头是否都落在框边、断行有没有拆词、标签有没有压线、留白是否均匀、
黑白能否分辨。读图工具会把整张大图自动缩小，所以再用 `scripts/crop.py 渲染图.png 裁图.png X0 Y0 X1 Y1 1.5`
把阶段交界、判定框、反馈线处裁出来放大看（坐标是画布 px）。改文字或结构后回到第 2 步。

**4. 交付。** 给出 SVG（可编辑，声明宋体与 Times New Roman）、PNG（≥ 3 倍，印出 ≥ 450 dpi）和预览图，
说明已做的检查与局限（本机用度量兼容的替身字体渲染）。

## 内容描述速查

每个阶段是一个虚线外框加左上角标签，`flow` 里的环节自上而下排列，连线自动生成。

| 环节 | 写法 | 用在 |
|---|---|---|
| `full` | `{"type":"full","lines":["第一行","第二行"]}` | 单个整宽框；`"fill":"out"` 高亮为产出 |
| `row` | `{"type":"row","link":"chain","boxes":[{"lines":[…]}, …]}` | 一排等高框；`chain` 框间带箭头，`none` 并列 |
| `gate` | `{"type":"gate","text":"是否达标？","pass_label":"是","fail":{"label":"否","to":"环节id"}}` | 判定菱形；`fail` 沿左侧虚线回到同阶段更早的环节 |
| 分支判定 | `"branches":[{"label":"不足","lines":[…]},{"label":"足够","lines":[…]}]` | 判定后左右分成两路再汇合 |

`canvas` 里写 `width`、`font_size`、`print_width_cm`（写了才印出换算结果并检查字号）。
阶段以“带箭头的一排框”开头时，进入箭头会自动绕到阶段标签下方。

## 环境

- Python ≥ 3.10 加 Pillow。本机用 `conda run -n document-skills python`（见 `~/AGENTS.md`）；其它机器任意带 Pillow 的 Python。
  `conda run` 不转发标准输入，内容描述和脚本都要写成文件，不要用 heredoc 喂 python。
- 渲染需要 Chrome 或 Chromium（无头模式），找不到时用 `--browser` 指定可执行文件。
- 字体由 fontconfig 解析 `SimSun` 与 `Times New Roman` 的替身，脚本会校验中文替身是全角等宽、拉丁替身与
  Times New Roman 度量兼容，不合格直接报错；需要时用 `fonts.cjk`、`fonts.latin` 指定字体文件。
- DSH 沙箱只能写工作区，`/tmp` 在两次 bash 调用之间不保留，中间产物一律放工作区。
- 安装或改动本 skill 后，如果当前会话的 skill 列表里没有它，新开会话即可；`scripts/selftest.sh` 可验证环境。

示例图都是虚构的通用课题，只演示版式；图里的阶段名、判定语要换成你自己正文里的说法。
