# my-policy-keeper-v2.1.0 · 展示版 2.1.0

家庭保险大管家（家庭保单管理工作台）展示版优化方案。模板 `2026-12-29.4`，契约 `policy-display/v3`（22 列单表，无「标记」列），只读展示 + 确认后才增删展示行。四个页签：保单台账、缴费计划、结构分析、保单重要日期。

> **目录说明**：本目录是 2.1.0 的现行发布目录（2026-12-29 自 `experts/my-policy-keeper-v1.1/` 复制而来，旧目录保留为 2.0.0 → 2.1.0 的过程归档，不再更新）。其中 `demo.html`、`my-policy-keeper.zip`、`verify.py`、`验证结果-20261229.txt` 与旧目录逐字节一致；README、安装说明与入口链接改为本目录路径，过程记录文首加了归档注记。

**2.1.0 业务规则**：只收录电子保单原版 PDF 或纸质保单的 PDF 扫描件/拍照转存件；不提供手工录入，不设「待核对 / 待补」。资料不全或数据不符合导入规则的保单不写入清单、工作台不显示，管家只在回复中逐条说明原因与处理办法。

| 文件 | 说明 |
|---|---|
| `index.html` | 本目录入口页（全部相对链接） |
| `demo.html` | 公开演示页 / 包内兜底模板（与 zip 内 `assets/demo-index.html` 字节一致，sha256 `d3a6bb85…`，205,156 B） |
| `my-policy-keeper.zip` | 专家包 v2.1.0（模板 2026-12-29.4，468,481 B，sha256 `895153ea…`），含 `MANIFEST.json`、`prepare.py`、`validate_import.py`、全部 references |
| `README.md` | 本说明 |
| `专家包安装与试用说明.md` | 安装、试用与地址 |
| `补充说明-取消手工录入与待核对-20261229.md` | 2.1.0：只收 PDF 原件、取消手工录入与待核对、导入校验不通过不写入 |
| `补充说明-加回缴费计划与结构分析-20261229.md` | 模板 2026-12-29.3 加回首版演示删掉的两个页签（当轮记录） |
| `verify.py` | 自检脚本（Python 3 + 无头 Chrome，共 69 项） |
| `验证结果-20261229.txt` | `verify.py` 69 项 PASS 的原始输出（模板 2026-12-29.4） |
| `补丁说明-评审整改-20261229.md` | 12-29 评审意见逐条对照（P0/P1/P2，当轮记录） |
| `部署与使用验证-20261229.md` | 验证范围、未做项与后续追加记录 |

## 线上地址

- 入口：https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v2.1.0/
- 演示：https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v2.1.0/demo.html
- 镜像：https://cdn.jsdelivr.net/gh/Chris-Thinking/workbuddy-hub@main/experts/my-policy-keeper-v2.1.0/demo.html
- 专家包：https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v2.1.0/my-policy-keeper.zip

## 与 1.x 的关系

- 同一内部标识 `my-policy-keeper`、专家名「家庭保险大管家」、profession「家庭保单台账管理师」，版本由 1.1.0 升至 **2.1.0**（高于线上 1.4.3），契约 `policy-display/v3`（22 列）。属于替代旧版（1.x 为 20 列台账，字段不兼容）。
- 旧数据保护：遇到旧版 20 列清单、23 列草稿（含「标记」列的 `policy-display/v2`）或旧契约页面时不写入、不迁移、不覆盖、不改名，按包内 `onboarding.md` 第 2 条说明并等待用户选择。
- 验证：`verify.py` 69 项 PASS（脚本层 + 浏览器层模拟）；未做真实账号实机验证，见《部署与使用验证-20261229》。
