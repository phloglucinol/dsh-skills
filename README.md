# dsh-skills

我在 DSH（DeepSeek Harness）用户级目录 `~/.dsh` 里自己写的通用科研 skill（论文制图 + 生物医学论文图投稿前自查取证）。制图类输入 JSON 内容描述，输出可编辑的 `*.svg` 和 `*.png`，质量靠自动审计保证；取证类完全在本地离线运行，自动输出红青叠加/差值铁证图与分级整改清单。

| skill | 用途 | 样例 / 自测 |
|---|---|---|
| [`nn-block-svg`](skills/nn-block-svg) | 深度学习架构块图（论文风格）：堆叠块、N× 容器、残差旁路、⊕、扇入/扇出母线、维度标注 | `minimal_transformer`、`encoder_decoder`、`multi_task_heads`、`tensor_anatomy`、`multicolumn_overview` |
| [`technical-roadmap-svg`](skills/technical-roadmap-svg) | 研究技术路线图（中文学术风格）：虚线分阶段、判定菱形、反馈线 | `topology_rows`、`topology_gates`、`topology_fit_branches`、`urban_traffic_roadmap` |
| [`bio-figure-audit`](skills/bio-figure-audit) | 生物医学论文图投稿前自查与本地数字取证：切片/荧光/划痕重复与局部重叠检测、WB 内参跨图查重/拼接/过曝/光密度核对、划痕间距测算、图文/跨图一致性审稿清单 | 6 项合成正反自测（`scripts/selftest.sh`，零私密数据） |

用法见各 skill 的 `SKILL.md`。样例与自测均为虚构/程序合成数据，不含未公开研究内容。

## 安装

把 `skills/<名字>` 放进 DSH 的用户级 skill 目录（`~/.dsh/skills/`）或某个 agent 的 skill 目录即可：
- 制图类（`nn-block-svg`、`technical-roadmap-svg`）：需要 Python ≥ 3.10 + Pillow，渲染 PNG 需要 Chrome / Chromium 和 Noto CJK 字体。
- 取证类（`bio-figure-audit`）：需要 Python ≥ 3.9 + `requirements.txt` 中的 5 个包（`opencv-python-headless`、`numpy`、`scipy`、`scikit-image`、`matplotlib`），无额外系统二进制依赖。

装完跑一遍对应 `scripts/selftest.sh` 确认环境。

```bash
git clone https://github.com/phloglucinol/dsh-skills.git
cp -r dsh-skills/skills/* ~/.dsh/skills/

# bio-figure-audit 首次安装 Python 依赖（若已有含 cv2+skimage 的环境可跳过）
python3 -m venv ~/.venvs/bio-figure-audit
~/.venvs/bio-figure-audit/bin/pip install -r ~/.dsh/skills/bio-figure-audit/requirements.txt

bash ~/.dsh/skills/nn-block-svg/scripts/selftest.sh
bash ~/.dsh/skills/bio-figure-audit/scripts/selftest.sh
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
