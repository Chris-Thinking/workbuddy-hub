# workbuddy-hub

WorkBuddy 个人资源库：集中存放我自建的专家、技能、应用与连接器配置。

## 目录结构

| 目录 | 放什么 | 命名方式 |
|---|---|---|
| `experts/` | 专家包（一个专家一个目录） | 英文小写 + 短横线，如 `policy-keeper` |
| `skills/` | 独立技能（一个技能一个目录） | 同上 |
| `apps/` | 应用 / 页面源码 | 同上 |
| `connectors/` | 连接器配置与脚本（可选） | 同上 |

## 已收录（当前推荐发布）

| 分类 | 项目 | 入口 | 演示 |
|---|---|---|---|
| `experts/` | 家庭保险大管家 · V2.3.2 Beta 1（首个公开测试版） | [专家入口](./experts/my-policy-keeper/) | [交互演示](./experts/my-policy-keeper-v2.3.2/demo.html) |

- [在线专家入口](https://workbuddy-hub.pages.dev/experts/my-policy-keeper/)
- [公测专家包](./experts/my-policy-keeper-v2.3.2/my-policy-keeper.zip) · [GitHub 公测发布](https://github.com/Chris-Thinking/workbuddy-hub/releases/tag/my-policy-keeper-v2.3.2-beta.1)
- [版本历史](./experts/my-policy-keeper/history.html)：历史代码、演示和安装包归档，不作为推荐入口。

## 版本管理

- 每款专家固定一个公开入口 `experts/<expert-name>/index.html`，只推荐当前发布版。
- 发布时建立独立版本目录 `experts/<expert-name>-v<version>/`，冻结已发布文件并使用带专家名的 Git Tag 与 GitHub Release 保存基线；测试版标为 Pre-release。
- 此次基线：`my-policy-keeper-v2.3.2-beta.1`，源码固定在 `050e493f67ef05acfa456a2dc43d6d97d3834424`；专家包内部版本仍为 `2.3.2`。
- 后续发布新版本仅更新当前入口和目录索引，保留历史版本的源码、包及版本化访问路径。固定入口只存放导航与介绍，不存放历史或重复专家包。不静默覆盖已发布专家包。

## 约定

- 目录名一律英文小写、短横线分词；中文名写在各自的 `README.md` 或元数据里。
- 每个子项目录自带一个 `README.md`，说明用途、入口和用法。
- 不提交任何密钥、令牌，以及身份证号、保单等敏感信息。
