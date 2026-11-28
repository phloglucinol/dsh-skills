# dsh-skills

我在 DSH（DeepSeek Harness）用户级目录 `~/.dsh` 里自己写的两个通用制图 skill。输入 JSON 内容描述，
输出可编辑的 `*.svg` 和 `*.png`；质量靠自动审计保证（实测字宽、线不穿块、字不压线、印出字号），任一项不过退出码非 0。

| skill | 用途 | 样例 |
|---|---|---|
| [`nn-block-svg`](skills/nn-block-svg) | 深度学习架构块图（论文风格）：堆叠块、N× 容器、残差旁路、⊕、扇入/扇出母线、维度标注 | `minimal_transformer`、`encoder_decoder`、`multi_task_heads`、`tensor_anatomy`、`multicolumn_overview` |
| [`technical-roadmap-svg`](skills/technical-roadmap-svg) | 研究技术路线图（中文学术风格）：虚线分阶段、判定菱形、反馈线 | `topology_rows`、`topology_gates`、`topology_fit_branches`、`urban_traffic_roadmap` |

用法见各 skill 的 `SKILL.md`，规格语言见 `references/spec.md`。样例都是虚构的通用课题，只演示图语法。

## 安装

把 `skills/<名字>` 放进 DSH 的用户级 skill 目录（`~/.dsh/skills/`）或某个 agent 的 skill 目录即可；运行环境需要
Python ≥ 3.10 + Pillow，渲染 PNG 需要 Chrome / Chromium 和 Noto CJK 字体。装完跑一遍 `scripts/selftest.sh` 确认环境。

```bash
git clone https://github.com/phloglucinol/dsh-skills.git
cp -r dsh-skills/skills/* ~/.dsh/skills/
bash ~/.dsh/skills/nn-block-svg/scripts/selftest.sh
```

## 这个仓库收什么、不收什么

`~/.dsh` 下其余内容是运行时状态和本机配置，一律不纳入（`.gitignore` 默认全部忽略、显式放行）。
第三方安装的 skill 各有上游仓库，不在这里再发布。

## 同步

```bash
git -C ~/.dsh status
git -C ~/.dsh add -A && git -C ~/.dsh commit -m "..."
git -C ~/.dsh push
```

## 许可

MIT，见 [LICENSE](LICENSE)。
