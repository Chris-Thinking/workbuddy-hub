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
| `experts/` | 家庭保险大管家 · 2.3.2 正式发布候选（安妈的小记录 · 26 列，初始化链接交付，头像与页面 logo 更新） | [experts/my-policy-keeper-v2.3.2/](./experts/my-policy-keeper-v2.3.2/) | [demo.html](./experts/my-policy-keeper-v2.3.2/demo.html) |
| `experts/` | 家庭保险大管家 · 2.3.1 正式发布候选（安妈的小记录 · 26 列，选定的新头像） | [experts/my-policy-keeper-v2.3.1/](./experts/my-policy-keeper-v2.3.1/) | [demo.html](./experts/my-policy-keeper-v2.3.1/demo.html) |
| `experts/` | 家庭保险大管家 · 2.3.0 正式发布候选（安妈的小记录 · 26 列，品牌与反馈文案） | [experts/my-policy-keeper-v2.3.0/](./experts/my-policy-keeper-v2.3.0/) | [demo.html](./experts/my-policy-keeper-v2.3.0/demo.html) |
| `experts/` | 家庭保险大管家 · 2.2.1 预览版（26 列 · 合格保单直接导入 · 移除摘要 · 工作台兼容更新 · 手机适配） | [experts/my-policy-keeper-v2.2.1/](./experts/my-policy-keeper-v2.2.1/) | [demo.html](./experts/my-policy-keeper-v2.2.1/demo.html) |
| `experts/` | 家庭保险大管家 · 2.2.0 预览版（保留为上一预览：26 列 · PDF 严格导入 · 手机适配） | [experts/my-policy-keeper-v2.2.0/](./experts/my-policy-keeper-v2.2.0/) | [demo.html](./experts/my-policy-keeper-v2.2.0/demo.html) |
| `experts/` | 家庭保单管理工作台（家庭保险大管家）v1.4.3 | [experts/my-policy-keeper/](./experts/my-policy-keeper/) | [demo.html](./experts/my-policy-keeper/demo.html) |
| `experts/` | 家庭保险大管家 · 展示版 2.1.0（只收 PDF 原件 · 22 列单表严格导入 · 四页签只读工作台） | [experts/my-policy-keeper-v2.1.0/](./experts/my-policy-keeper-v2.1.0/) | [demo.html](./experts/my-policy-keeper-v2.1.0/demo.html) |

- 2.2.1 预览入口（Cloudflare Pages 同步后）：https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v2.2.1/
- 2.2.1 专家包：[my-policy-keeper.zip](./experts/my-policy-keeper-v2.2.1/my-policy-keeper.zip)，正式安装前请验证旧台账保护及手机原件访问；不要直接覆盖旧版。
- 2.2.0 预览入口（上一预览）：https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v2.2.0/
- 在线入口（Cloudflare Pages）：https://workbuddy-hub.pages.dev/experts/my-policy-keeper/
- 展示版 2.1.0 入口：https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v2.1.0/（旧目录 `experts/my-policy-keeper-v1.1/` 保留原始 1.1.0 及后续版本演进记录）
- 交互演示备用镜像（jsDelivr）：https://cdn.jsdelivr.net/gh/Chris-Thinking/workbuddy-hub@main/experts/my-policy-keeper/demo.html

## 约定

- 目录名一律英文小写、短横线分词；中文名写在各自的 `README.md` 或元数据里。
- 每个子项目录自带一个 `README.md`，说明用途、入口和用法。
- 不提交任何密钥、令牌，以及身份证号、保单等敏感信息。
