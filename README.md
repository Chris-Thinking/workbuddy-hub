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
| `experts/` | 家庭保险大管家 · V2.3.10 Beta 1（工作台更新测试候选） | [专家入口](./experts/my-policy-keeper/) | [交互演示](./experts/my-policy-keeper/versions/v2.3.10/demo.html) |

- [在线专家入口](https://workbuddy-hub.pages.dev/experts/my-policy-keeper/)
- [候选专家包](./experts/my-policy-keeper/versions/v2.3.10/my-policy-keeper.zip) · [GitHub 测试发布](https://github.com/Chris-Thinking/workbuddy-hub/releases/tag/my-policy-keeper-v2.3.10-beta.1)
- [版本历史](./experts/my-policy-keeper/history.html)：历史代码、演示和安装包归档，不作为推荐入口。

## 版本管理

- 每款专家固定一个公开入口 `experts/<expert-name>/index.html`，只推荐当前发布版。
- 发布时建立独立版本目录 `experts/<expert-name>/versions/v<version>/`，冻结已发布文件并使用带专家名的 Git Tag 与 GitHub Release 保存基线；测试版标为 Pre-release。
- 当前开发者测试基线：`my-policy-keeper-v2.3.10-beta.1`，模板 `2027-01-01.2`；旧公测基线 V2.3.2 保持独立归档。本次不代表市场审核通过。
- 后续发布新版本仅更新当前入口和目录索引，保留历史版本的源码、包及版本化访问路径。固定入口只存放导航与介绍，不存放历史或重复专家包。不静默覆盖已发布专家包。

## 约定

- 目录名一律英文小写、短横线分词；中文名写在各自的 `README.md` 或元数据里。
- 每个子项目录自带一个 `README.md`，说明用途、入口和用法。
- 不提交任何密钥、令牌，以及身份证号、保单等敏感信息。

## 专家开发与兼容目录
- 每个专家的开发源码、测试、项目设计规范都在同一个 `experts/<expert-name>/`；正式/保留测试版本在 `versions/`。日常开发使用Git分支和提交，不再新增顶层版本目录。
- 旧 `experts/my-policy-keeper-vX.Y.Z/` 真实目录为历史外链兼容层，必须保持内容哈希，禁止开发和直接覆盖。旧固定发布清单 `experts/my-policy-keeper-workbench-release.json` 继续服务已安装专家，禁止HTTP跳转。
- 公共仓库不上传私有保单、运营审核记录、密钥和未确认素材。
- V2.3.8 是后台提交审核基线；V2.3.10 是公开工作台更新测试候选。
