# my-policy-keeper-v1.1 · 展示版 2.0.0

家庭保险大管家（家庭保单管理工作台）首版展示方案优化版。模板 `2026-12-29.3`，契约 `policy-display/v2`（23 列单表），只读展示 + 确认后才增删展示行。四个页签：保单台账、缴费计划、结构分析、保单重要日期。

| 文件 | 说明 |
|---|---|
| `index.html` | 本目录入口页（全部相对链接） |
| `demo.html` | 公开演示页 / 包内兜底模板（与 zip 内 `assets/demo-index.html` 字节一致，sha256 `f63d97a6…`，205,998 B） |
| `my-policy-keeper.zip` | 专家包 v2.0.0（模板 2026-12-29.3，462,773 B，sha256 `de46a0db…`），含 `MANIFEST.json`、`prepare.py`、全部 references |
| `README.md` | 本说明 |
| `专家包安装与试用说明.md` | 安装、试用与地址 |
| `补充说明-加回缴费计划与结构分析-20261229.md` | 模板 2026-12-29.3 加回两个页签的改动、口径与哈希 |
| `verify.py` | 自检脚本（Python 3 + 无头 Chrome，共 44 项） |
| `验证结果-20261229.txt` | `verify.py` 44 项 PASS 的原始输出（模板 2026-12-29.3） |
| `补丁说明-评审整改-20261229.md` | 12-29 评审意见逐条对照（P0/P1/P2，当轮记录） |
| `部署与使用验证-20261229.md` | 验证范围、未做项与第二轮追加记录 |

## 线上地址

- 入口：https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v1.1/
- 演示：https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v1.1/demo.html
- 镜像：https://cdn.jsdelivr.net/gh/Chris-Thinking/workbuddy-hub@main/experts/my-policy-keeper-v1.1/demo.html
- 专家包：https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v1.1/my-policy-keeper.zip

## 与 1.x 的关系

- 同一内部标识 `my-policy-keeper`、专家名「家庭保险大管家」、profession「家庭保单台账管理师」，版本由 1.1.0 升至 **2.0.0**（高于线上 1.4.3），契约改为 `policy-display/v2`。属于替代旧版（1.x 为 20 列台账，字段不兼容）。
- 旧数据保护：遇到旧版 20 列清单或旧契约页面时不写入、不迁移、不覆盖、不改名，按包内 `onboarding.md` 第 2 条说明并等待用户选择。
- 验证：`verify.py` 44 项 PASS（脚本层 + 浏览器层模拟）；未做真实账号实机验证，见资料库《部署与使用验证-20261229》。
- 模板 2026-12-29.3 加回「缴费计划」「结构分析」两个页签（口径、验证与哈希见《补充说明-加回缴费计划与结构分析-20261229》）。
