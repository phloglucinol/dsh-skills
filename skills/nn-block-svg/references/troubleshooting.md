# 排错：审计编号 → 原因 → 改法

| 报错 | 通常原因 | 改法 |
|---|---|---|
| C26 text … overlaps rect / touched by a line | 标注或标签挤进了块、线、别的字 | 把数字挪进 `dims` 字段（生成器留间隙）；删字；并列块用 `close`；连线 `labels` 太长就缩短或去掉 |
| C27 text … does not fit inside its block | 渲染字宽超过实测 | 极少；缩短该行或把 `canvas.font` 调小一档（同时核 C30） |
| C12 residual … has no head-free shaft to tap | `into` 指向的块是列底第一个元素（它前面没有轴） | `into` 改为真正被引出轴段的块（进入它的那根轴来自上一个元素） |
| C14 … within 1.5 Lh of a foreign arrow tip / two arrow heads land… | 两条线落在同一点，或引出点离箭头根太近 | 不手画；检查是否两条 links 指向同一边、残差 `into` 是否选错 |
| C15 a link crosses block interior | 拓扑让连线不得不穿块（两列共用母线、目标在列中部而源在左侧） | 一列一条汇入母线；必要时调整列顺序或把中间块做成收集块 |
| C30 label cap … < 6 / stroke < 0.5 | 画布相对印出宽度太宽 | 删字、缩 `col_gap`、减少列、加大 `print_width_cm`（A4 横排 ≤ 28 cm），或拆成两张图 |
| C31 merge join … off-centre | 只有边中点接收外来箭头的源才允许偏移 | 一般不会出现；出现说明同一块边承担两种角色（见 C33） |
| C32 a merge join has no arrowhead / buses ≠ bus arrows | 生成器内部不一致 | 跑 `scripts/selftest.sh`；若自测红，按 lessons.md 修 |
| C33 box … edge … both receives an arrow and hosts a merge join | 一块左边既要接单线又要作汇入源 | 生成器已自动改道；仍报错说明目标不是列底块且对侧也被占——调整拓扑 |
| C34 block … is isolated | 并列块没有任何汇入或连线 | 为该组补一条 `merge`（`from` 列出所有并列块） |
| C35 a bus overhangs | 母线端点没有落在任何附着点 | 一般不会出现；跑自测 |
| C36 a container is painted after a block it contains | 生成器内部顺序错误 | 跑自测 |
| C37 … unknown block key | 键名拼错或前缀不对 | 键是「列.容器.块」；容器内块的键带容器前缀 |
| C38 two independent … runs lie N px apart (< lane_sep) while overlapping | 不同的连线 / 母线 / 出侧竖线在同一个间隙（或顶部）里并行贴着走；报错末尾给出两条线的名字 | 给前一个列加 `gap_after`（每加 14 = 一条车道）；输出汇入改 `"side": "right"`；源块改 `"exit": "side"`；减少这个间隙里的线 |
| C38 two independent … runs coincide | 两条独立的线叠成了一根 | 同上；同一源块去多个目标要写成一条 `to` 列表的扇出；上下两个源块一个往下走一个往上走必然交叉——调换块序（FIG-25） |
| C40 the lanes of … do not fit in the gap | 这个间隙装不下它的车道（汇入母线 + 连线 + 出侧竖线） | 给前一个列加 `gap_after`（每加 14 = 一条车道）；或减少该间隙里的线（改汇入侧、改 `exit`、合并目标） |
| C39 corner radius … is not the figure's radius / exceeds a quarter … | 生成器内部不一致：圆角是全图唯一的 token | 跑 `scripts/selftest.sh`；不要在规格里找圆角字段（没有） |
| C41 dims on … can never be drawn | `dims` 挂在列 / 容器的第一个块或 `connect: none/close` 的块上，没有进入它的轴 | 挪到有轴的块上，或写进块文字，或删掉 |
| C1–C30 的其他条目（C11 残差偏移不一致、C13 带引出点的轴段、C16/C17 容器与 N× 标签、C19–C27 ⊕ 与标注样式） | 这些是生成器自己算的版式参数，报错说明生成器内部不一致或规格里有它无法满足的组合 | 先跑 `scripts/selftest.sh`；自测红按 lessons.md 修，自测绿则对照 `references/constraints.md` 的对应条目看是哪条规则
| WARN C4 arrow gaps vary … | 设计内（间隙为容纳引出点/标注放大） | 不用处理 |
| Chrome 截图被裁 / 窗口尺寸怪 | 画布尺寸为小数 | 已修（取整）；若复现，查 `--scale` 是否为整数 |
| `conda run` 里用 heredoc 传 Python 没反应 | `conda run` 不转发 stdin | 把脚本写成文件再运行 |
| `exec: conda: 未找到` | 非交互 agent shell 的 PATH 里没有 conda | `export PATH="$HOME/miniconda3/bin:$PATH"`（`scripts/selftest.sh` 已自带这一行） |
| 预览里图底部被截 | 查看器截断长图 | 以文件为准：PIL 读最后一行像素，白色即完整 |

新踩的坑：先在 `scripts/selftest.py` 加红例（规格级或内存几何变异），再把规则写进 `check_lessons()`，
最后在 `references/lessons.md` 加一行（ID 不复用）。
