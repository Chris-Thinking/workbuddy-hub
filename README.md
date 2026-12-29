# workbuddy-hub

WorkBuddy 个人资源库：集中存放我自建的专家、技能、应用与连接器配置。

## 目录结构

| 目录 | 放什么 | 命名方式 |
|---|---|---|
| `experts/` | 专家包（一个专家一个目录） | 英文小写 + 短横线，如 `policy-keeper` |
| `skills/` | 独立技能（一个技能一个目录） | 同上 |
| `apps/` | 应用 / 页面源码 | 同上 |
| `connectors/` | 连接器配置与脚本（可选） | 同上 |

## 已收录

| 分类 | 项目 | 入口 | 演示 |
|---|---|---|---|
| `experts/` | 家庭保单管理工作台（家庭保险大管家）v1.4.3 | [experts/my-policy-keeper/](./experts/my-policy-keeper/) | [demo.html](./experts/my-policy-keeper/demo.html) |
| `experts/` | 家庭保险大管家 · 展示版 2.1.0（只收 PDF 原件 · 22 列单表严格导入 · 四页签只读工作台） | [experts/my-policy-keeper-v2.1.0/](./experts/my-policy-keeper-v2.1.0/) | [demo.html](./experts/my-policy-keeper-v2.1.0/demo.html) |

- 在线入口（Cloudflare Pages）：https://workbuddy-hub.pages.dev/experts/my-policy-keeper/
- 展示版 2.1.0 入口：https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v2.1.0/（旧目录 `experts/my-policy-keeper-v1.1/` 保留为 2.0.0 → 2.1.0 过程归档）
- 交互演示备用镜像（jsDelivr）：https://cdn.jsdelivr.net/gh/Chris-Thinking/workbuddy-hub@main/experts/my-policy-keeper/demo.html

## 约定

- 目录名一律英文小写、短横线分词；中文名写在各自的 `README.md` 或元数据里。
- 每个子项目录自带一个 `README.md`，说明用途、入口和用法。
- 不提交任何密钥、令牌，以及身份证号、保单等敏感信息。
